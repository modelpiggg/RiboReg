"""Single local worker entry point backed by the SQLite task queue."""

import os
import socket
import threading
import time
import hashlib
import multiprocessing
import sys
import traceback
from pathlib import Path
from alembic import command
from alembic.config import Config

from riboreg_platform_core.domain.task_state import TaskStatus
from riboreg_platform_core.application.analysis_service import run_analysis
from riboreg_platform_core.infrastructure.database import database_path, make_engine, session_factory, transaction
from riboreg_platform_core.infrastructure.models import LocalFilesystemStorage
from riboreg_platform_core.infrastructure.task_queue import Lease, SQLiteTaskQueue
from riboreg_worker.task_subprocess import run_callable


def run_task(payload: dict[str, object]) -> dict[str, object]:
    if payload.get("kind") == "rbp_evidence_import":
        key = str(payload.get("storage_key", ""))
        content = LocalFilesystemStorage().get(key)
        import json
        from datetime import datetime
        manifest = json.loads(LocalFilesystemStorage().get(str(payload.get("manifest_key", ""))).decode("utf-8"))
        if (manifest.get("accession") != payload.get("source_accession")
                or hashlib.sha256(content).hexdigest() != manifest.get("sha256")):
            raise ValueError("公开数据文件与本地下载清单不匹配。")
        downloaded_at = datetime.fromisoformat(str(manifest["downloaded_at"]))
        from riboreg_platform_core.application.rbp_evidence_service import import_encode_narrowpeak
        with transaction(session_factory(make_engine())) as session:
            return import_encode_narrowpeak(session, content, downloaded_at=downloaded_at, storage_key=key)
    if payload.get("kind") == "structure_mapping":
        meta = payload.get("_structure_meta")
        if not isinstance(meta, dict) or not meta.get("storage_key"):
            raise ValueError("结构映射任务缺少文件存储元数据。")
        content = LocalFilesystemStorage().get(str(meta["storage_key"]))
        if hashlib.sha256(content).hexdigest() != meta.get("sha256"):
            raise ValueError("结构文件 SHA-256 校验失败。")
        enriched = dict(payload)
        enriched["_structure"] = {**meta, "content": content}
        return run_analysis(enriched)
    return run_analysis(payload)


def heartbeat_loop(queue: SQLiteTaskQueue, lease: Lease, stop: threading.Event) -> None:
    while not stop.wait(10):
        if not queue.heartbeat(lease, lease_seconds=30):
            return


class TaskTimeoutError(TimeoutError):
    """A task was stopped by the Worker wall-clock deadline."""

    def __init__(self, message: str, *, task_elapsed_seconds: float | None = None,
                 termination_seconds: float | None = None):
        super().__init__(message)
        self.task_elapsed_seconds = task_elapsed_seconds
        self.termination_seconds = termination_seconds


class TaskCancelledError(RuntimeError):
    """A running task was stopped after its owner requested cancellation."""


class RemoteTaskError(RuntimeError):
    """An exception reported by the isolated task process."""

    def __init__(self, error_type: str, message: str, remote_traceback: str = ""):
        super().__init__(message)
        self.error_type = error_type
        self.remote_traceback = remote_traceback


def _stop_child(process: multiprocessing.Process) -> None:
    if not process.is_alive():
        process.join(timeout=0)
        return
    process.terminate()
    process.join(timeout=5)
    if process.is_alive() and hasattr(process, "kill"):
        process.kill()
        process.join(timeout=5)
    if process.is_alive():
        raise RuntimeError("Worker could not terminate the isolated analysis process.")


def run_isolated_task(payload: object, timeout_seconds: int, *,
                      runner=run_task, cancellation_requested=None,
                      poll_interval: float = 0.2,
                      startup_timeout_seconds: int = 120):
    """Run one task in a killable process so the deadline also works on Windows.

    The child computes and returns a value only. The parent remains the sole owner
    of queue/result transitions, preserving the existing fenced SQLite transaction.
    """
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")
    if startup_timeout_seconds <= 0:
        raise ValueError("startup_timeout_seconds must be positive")
    runner_module = getattr(runner, "__module__", None)
    runner_qualname = getattr(runner, "__qualname__", None)
    if not runner_module or not runner_qualname or "<locals>" in runner_qualname:
        raise TypeError("Isolated task runner must be an importable module-level callable.")
    context = multiprocessing.get_context("spawn")
    parent, child = context.Pipe(duplex=False)
    process = context.Process(target=run_callable,
                              args=(child, runner_module, runner_qualname, payload),
                              name="riboreg-analysis-task")
    startup_started = time.monotonic()
    startup_deadline = startup_started + startup_timeout_seconds
    process.start()
    child.close()
    try:
        startup_stage = "spawn_bootstrap"
        while True:
            if cancellation_requested and cancellation_requested():
                _stop_child(process)
                raise TaskCancelledError("Task cancelled by workspace owner.")
            startup_remaining = startup_deadline - time.monotonic()
            if startup_remaining <= 0:
                pid = process.pid
                exit_code = process.exitcode if not process.is_alive() else None
                _stop_child(process)
                raise TaskTimeoutError(
                    "Analysis process did not become ready within "
                    f"{startup_timeout_seconds}s (pid={pid}, stage={startup_stage}, "
                    f"exit_code={exit_code}, elapsed={time.monotonic() - startup_started:.2f}s)."
                )
            if parent.poll(min(max(0.01, poll_interval), startup_remaining)):
                try:
                    ready = parent.recv()
                except (EOFError, OSError) as exc:
                    process.join(timeout=1)
                    raise RuntimeError("Analysis process exited during startup.") from exc
                if ready[0] == "error":
                    raise RemoteTaskError(ready[1], ready[2], ready[3] if len(ready) > 3 else "")
                if ready[0] == "starting":
                    startup_stage = "target_module_import"
                    continue
                if ready[0] != "ready":
                    raise RuntimeError("Analysis process did not send its ready signal.")
                break
            if not process.is_alive():
                process.join(timeout=0)
                raise RuntimeError(
                    f"Analysis process exited during startup with code {process.exitcode}."
                )

        deadline = time.monotonic() + timeout_seconds
        while True:
            if cancellation_requested and cancellation_requested():
                _stop_child(process)
                raise TaskCancelledError("Task cancelled by workspace owner.")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                task_elapsed = time.monotonic() - (deadline - timeout_seconds)
                termination_started = time.monotonic()
                _stop_child(process)
                raise TaskTimeoutError(
                    f"Analysis exceeded configured {timeout_seconds}s deadline.",
                    task_elapsed_seconds=task_elapsed,
                    termination_seconds=time.monotonic() - termination_started,
                )
            if parent.poll(min(max(0.01, poll_interval), remaining)):
                try:
                    message = parent.recv()
                except (EOFError, OSError) as exc:
                    process.join(timeout=1)
                    raise RuntimeError("Analysis process exited without returning a result.") from exc
                process.join(timeout=5)
                if process.is_alive():
                    _stop_child(process)
                if message[0] == "ok":
                    return message[1]
                _, error_type, error_message, *remote_traceback = message
                raise RemoteTaskError(error_type, error_message,
                                       remote_traceback[0] if remote_traceback else "")
            if not process.is_alive():
                process.join(timeout=0)
                if parent.poll():
                    continue
                raise RuntimeError(f"Analysis process exited with code {process.exitcode} and no result.")
    finally:
        parent.close()
        if process.is_alive():
            _stop_child(process)
        process.close()


def main() -> None:
    path = database_path()
    root = Path(__file__).resolve().parents[4]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{path.as_posix()}")
    if os.environ.get("RIBOREG_AUTO_MIGRATE", "").lower() in {"1", "true", "yes"}:
        command.upgrade(config, "head")
    queue = SQLiteTaskQueue(make_engine(path))
    worker_id = f"{socket.gethostname()}-{os.getpid()}"
    while True:
        lease = queue.claim_next(worker_id)
        queue.recover_expired()
        if lease is None:
            time.sleep(1)
            continue
        stop = threading.Event()
        heartbeat = threading.Thread(target=heartbeat_loop, args=(queue, lease, stop), daemon=True)
        heartbeat.start()
        try:
            timeout_seconds = max(30, min(7200, int(os.environ.get("RIBOREG_TASK_TIMEOUT_SECONDS", "900"))))
            startup_timeout_seconds = max(
                30, min(600, int(os.environ.get("RIBOREG_WORKER_STARTUP_TIMEOUT_SECONDS", "120")))
            )
            result = run_isolated_task(
                lease.payload, timeout_seconds,
                cancellation_requested=lambda: queue.cancellation_requested(lease),
                startup_timeout_seconds=startup_timeout_seconds,
            )
            if queue.cancellation_requested(lease):
                queue.finish(lease, TaskStatus.CANCELLED)
            else:
                queue.finish(lease, TaskStatus.SUCCEEDED, result)
        except TaskCancelledError:
            queue.finish(lease, TaskStatus.CANCELLED)
        except TaskTimeoutError as exc:
            queue.fail_or_retry(lease, "task_timeout", retryable=False, error_message=str(exc))
        except RemoteTaskError as exc:
            detail = exc.args[0] if exc.error_type == "ValueError" else "任务执行失败，请联系维护者并提供任务 ID。"
            print(f"Analysis task failed task_id={lease.task_id} kind={lease.payload.get('kind')} error_type={exc.error_type}", file=sys.stderr, flush=True)
            if exc.remote_traceback:
                print(exc.remote_traceback, file=sys.stderr, flush=True)
            queue.fail_or_retry(lease, exc.error_type, retryable=exc.error_type != "ValueError",
                                error_message=detail, delay_seconds=min(300, 5 * (2 ** max(0, lease.generation - 1))))
        except Exception as exc:
            print(f"Analysis task failed task_id={lease.task_id} kind={lease.payload.get('kind')} error_type={type(exc).__name__}", file=sys.stderr, flush=True)
            traceback.print_tb(exc.__traceback__, file=sys.stderr)
            delay = min(300, 5 * (2 ** max(0, lease.generation - 1)))
            detail = str(exc) if isinstance(exc, ValueError) else "任务执行失败，请联系维护者并提供任务 ID。"
            queue.fail_or_retry(lease, type(exc).__name__, retryable=not isinstance(exc, ValueError),
                                error_message=detail, delay_seconds=delay)
        finally:
            stop.set()
            heartbeat.join(timeout=1)


if __name__ == "__main__":
    main()
