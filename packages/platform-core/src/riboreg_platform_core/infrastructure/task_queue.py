"""Transactional SQLite task queue for one local API and one Worker."""
from __future__ import annotations

import random
import sqlite3
import time
import os
from datetime import datetime, timedelta
from typing import Any, Callable, TypeVar
from uuid import uuid4

from sqlalchemy import Engine, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from riboreg_platform_core.domain.task_state import TaskStatus, validate_transition
from riboreg_platform_core.infrastructure.database import create_schema
from riboreg_platform_core.infrastructure.models import AlgorithmRecord, AnalysisResult, AnalysisTask, DataSourceRecord, utcnow

T = TypeVar("T")


def _limit(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.environ.get(name, str(default)))
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


class Lease:
    def __init__(self, task_id: str, token: str, generation: int, payload: dict[str, Any]):
        self.task_id, self.token, self.generation, self.payload = task_id, token, generation, payload


class SQLiteTaskQueue:
    """Short BEGIN IMMEDIATE claims, conditional fencing, and bounded SQLITE_BUSY retry."""
    def __init__(self, engine: Engine, *, busy_retries: int = 5):
        if engine.dialect.name != "sqlite":
            raise ValueError("P0 task queue requires SQLite; PostgreSQL adapter is a future extension.")
        self.engine = engine
        self._sessions: sessionmaker[Session] = sessionmaker(engine, expire_on_commit=False)
        self.busy_retries = busy_retries
        create_schema(engine)

    def _immediate(self, operation: Callable[[Session], T]) -> T:
        for attempt in range(self.busy_retries + 1):
            connection = self.engine.connect()
            session = Session(bind=connection, expire_on_commit=False)
            try:
                connection.exec_driver_sql("BEGIN IMMEDIATE")
                result = operation(session)
                session.flush()
                connection.commit()
                return result
            except OperationalError as exc:
                connection.rollback()
                busy = "locked" in str(exc).lower() or "busy" in str(exc).lower()
                if not busy or attempt >= self.busy_retries:
                    if busy:
                        raise TimeoutError("SQLite remained busy after bounded retries.") from exc
                    raise
                time.sleep(min(0.25, 0.01 * (2**attempt)) + random.random() * 0.005)
            except Exception:
                connection.rollback()
                raise
            finally:
                session.close()
                connection.close()
        raise AssertionError("unreachable")

    def enqueue(
        self, payload: dict[str, Any], idempotency_key: str, max_attempts: int = 3,
        *, project_id: str | None = None, sample_id: str | None = None,
        sequence_version_id: str | None = None, retry_of_task_id: str | None = None,
        workspace_id: str | None = None,
    ) -> str:
        if not idempotency_key or len(idempotency_key) > 128 or max_attempts < 1:
            raise ValueError("idempotency_key and positive max_attempts are required")
        now = utcnow()
        task_id = str(uuid4())

        def op(session: Session) -> str:
            existing = session.scalar(select(AnalysisTask).where(AnalysisTask.idempotency_key == idempotency_key))
            if existing:
                return existing.task_id
            from sqlalchemy import func
            total_queued = session.scalar(select(func.count()).select_from(AnalysisTask).where(
                AnalysisTask.status.in_([TaskStatus.QUEUED.value, TaskStatus.RETRYING.value]))) or 0
            if total_queued >= _limit("RIBOREG_GLOBAL_QUEUE_LIMIT", 500, 10, 5000):
                raise ValueError("全局任务队列已满，请稍后重试。")
            if workspace_id:
                from datetime import time as datetime_time
                workspace_queued = session.scalar(select(func.count()).select_from(AnalysisTask).where(
                    AnalysisTask.workspace_id == workspace_id,
                    AnalysisTask.status.in_([TaskStatus.QUEUED.value, TaskStatus.RETRYING.value, TaskStatus.RUNNING.value]))) or 0
                day_start = datetime.combine(now.date(), datetime_time.min)
                daily = session.scalar(select(func.count()).select_from(AnalysisTask).where(
                    AnalysisTask.workspace_id == workspace_id, AnalysisTask.created_at >= day_start)) or 0
                workspace_limit = _limit("RIBOREG_WORKSPACE_QUEUE_LIMIT", 10, 1, 100)
                if workspace_queued >= workspace_limit:
                    raise ValueError(f"当前工作空间最多可同时排队或运行 {workspace_limit} 个任务。")
                daily_limit = _limit("RIBOREG_DAILY_TASK_LIMIT", 100, 1, 10000)
                if daily >= daily_limit:
                    raise ValueError("当前工作空间今日任务额度已用完，请明天再试。")
            session.add(AnalysisTask(
                task_id=task_id, idempotency_key=idempotency_key, project_id=project_id,
                workspace_id=workspace_id,
                sample_id=sample_id, sequence_version_id=sequence_version_id,
                retry_of_task_id=retry_of_task_id,
                status=TaskStatus.QUEUED.value, payload=payload, attempts=0,
                max_attempts=max_attempts, available_at=now, lease_generation=0,
                created_at=now, updated_at=now,
            ))
            return task_id
        return self._immediate(op)

    def claim_next(self, worker_id: str, lease_seconds: int = 30) -> Lease | None:
        now = utcnow()

        def op(session: Session) -> Lease | None:
            task = session.scalar(
                select(AnalysisTask)
                .where(
                    AnalysisTask.status.in_([TaskStatus.QUEUED.value, TaskStatus.RETRYING.value]),
                    AnalysisTask.available_at <= now,
                    AnalysisTask.cancel_requested_at.is_(None),
                    AnalysisTask.attempts < AnalysisTask.max_attempts,
                )
                .order_by(AnalysisTask.available_at, AnalysisTask.created_at)
                .limit(1)
            )
            if task is None:
                return None
            validate_transition(TaskStatus(task.status), TaskStatus.RUNNING)
            token = str(uuid4())
            task.status = TaskStatus.RUNNING.value
            task.attempts += 1
            task.lease_generation += 1
            task.lease_owner, task.lease_token = worker_id, token
            task.lease_expires_at = now + timedelta(seconds=lease_seconds)
            task.heartbeat_at = now
            task.updated_at = now
            return Lease(task.task_id, token, task.lease_generation, dict(task.payload))
        return self._immediate(op)

    def heartbeat(self, lease: Lease, lease_seconds: int = 30) -> bool:
        now = utcnow()
        def op(session: Session) -> bool:
            task = self._valid_running(session, lease, now)
            if not task:
                return False
            task.heartbeat_at = now
            task.lease_expires_at = now + timedelta(seconds=lease_seconds)
            task.updated_at = now
            return True
        return self._immediate(op)

    def request_cancel(self, task_id: str) -> str | None:
        now = utcnow()
        def op(session: Session) -> str | None:
            task = session.get(AnalysisTask, task_id)
            if not task:
                return None
            status = TaskStatus(task.status)
            if status in {TaskStatus.QUEUED, TaskStatus.RETRYING}:
                validate_transition(status, TaskStatus.CANCELLED)
                task.status = TaskStatus.CANCELLED.value
                task.lease_owner = task.lease_token = None
                task.lease_expires_at = task.heartbeat_at = None
            elif status is TaskStatus.RUNNING:
                task.cancel_requested_at = task.cancel_requested_at or now
            task.updated_at = now
            return task.status
        return self._immediate(op)

    def cancellation_requested(self, lease: Lease) -> bool:
        now = utcnow()
        with self._sessions() as session:
            task = session.get(AnalysisTask, lease.task_id)
            return bool(task and task.status == TaskStatus.RUNNING.value and task.lease_token == lease.token
                        and task.lease_generation == lease.generation and task.lease_expires_at
                        and task.lease_expires_at > now and task.cancel_requested_at)

    def finish(self, lease: Lease, status: TaskStatus, result: dict[str, Any] | None = None,
               *, algorithm_id: str | None = None, source_id: str | None = None) -> bool:
        if status not in {TaskStatus.SUCCEEDED, TaskStatus.PARTIAL, TaskStatus.CANCELLED}:
            raise ValueError("finish accepts only terminal success/partial/cancelled states")
        now = utcnow()
        def op(session: Session) -> bool:
            task = self._valid_running(session, lease, now)
            if not task or (task.cancel_requested_at and status is not TaskStatus.CANCELLED):
                return False
            validate_transition(TaskStatus(task.status), status)
            if result is not None:
                kind = str(task.payload.get("kind", "unknown"))
                tool_version = "ViennaRNA 2.8.0" if kind in {"vienna_mfe", "snv_analysis"} else None
                if kind == "structure_mapping":
                    tool_version = "Gemmi 0.7.5; Biopython 1.88"
                algorithm = session.scalar(select(AlgorithmRecord).where(
                    AlgorithmRecord.name == kind, AlgorithmRecord.version == "0.1.0",
                    AlgorithmRecord.tool_version == tool_version,
                ))
                if algorithm is None:
                    algorithm = AlgorithmRecord(algorithm_id=str(uuid4()), name=kind, version="0.1.0",
                                                tool_version=tool_version,
                                                parameters_schema={})
                    session.add(algorithm)
                    session.flush()
                session.add(AnalysisResult(
                    result_id=str(uuid4()), task_id=task.task_id, algorithm_id=algorithm_id or algorithm.algorithm_id,
                    source_id=source_id or task.payload.get("_source_id"), generation=lease.generation, result_json=result, created_at=now,
                ))
            task.status = status.value
            task.error_code = task.error_message = None
            task.lease_owner = task.lease_token = None
            task.lease_expires_at = task.heartbeat_at = None
            task.updated_at = now
            return True
        return self._immediate(op)

    def fail_or_retry(self, lease: Lease, error_code: str, *, retryable: bool,
                      error_message: str | None = None, delay_seconds: int = 5) -> TaskStatus | None:
        now = utcnow()
        def op(session: Session) -> TaskStatus | None:
            task = self._valid_running(session, lease, now)
            if not task:
                return None
            if task.cancel_requested_at:
                target = TaskStatus.CANCELLED
            elif retryable and task.attempts < task.max_attempts:
                target = TaskStatus.RETRYING
            else:
                target = TaskStatus.FAILED
            validate_transition(TaskStatus(task.status), target)
            task.status, task.error_code = target.value, error_code[:96]
            task.error_message = error_message[:1000] if error_message else None
            task.available_at = now + timedelta(seconds=max(0, delay_seconds))
            task.lease_owner = task.lease_token = None
            task.lease_expires_at = task.heartbeat_at = None
            task.updated_at = now
            return target
        return self._immediate(op)

    def recover_expired(self, retry_delay_seconds: int = 0) -> int:
        now = utcnow()
        def op(session: Session) -> int:
            tasks = session.scalars(select(AnalysisTask).where(
                AnalysisTask.status == TaskStatus.RUNNING.value,
                AnalysisTask.lease_expires_at <= now,
            )).all()
            for task in tasks:
                target = (TaskStatus.CANCELLED if task.cancel_requested_at else
                          TaskStatus.RETRYING if task.attempts < task.max_attempts else TaskStatus.FAILED)
                validate_transition(TaskStatus(task.status), target)
                task.status, task.error_code = target.value, "worker_lease_expired"
                task.error_message = "Worker 任务租约已过期，任务已重新排队或失败。"
                task.available_at = now + timedelta(seconds=max(0, retry_delay_seconds))
                task.lease_generation += 1
                task.lease_owner = task.lease_token = None
                task.lease_expires_at = task.heartbeat_at = None
                task.updated_at = now
            return len(tasks)
        return self._immediate(op)

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        with self._sessions() as session:
            task = session.get(AnalysisTask, task_id)
            if not task:
                return None
            results = session.scalars(select(AnalysisResult).where(AnalysisResult.task_id == task_id).order_by(AnalysisResult.created_at)).all()
            latest = results[-1] if results else None
            algorithm = session.get(AlgorithmRecord, latest.algorithm_id) if latest and latest.algorithm_id else None
            source = session.get(DataSourceRecord, latest.source_id) if latest and latest.source_id else None
            return {"task_id": task.task_id, "status": task.status, "attempts": task.attempts,
                    "error_code": task.error_code, "error_message": task.error_message,
                    "result": latest.result_json if latest else None,
                    "generation": latest.generation if latest else None,
                    "provenance": ({"sequence_version_id": task.sequence_version_id,
                                    "algorithm": {"name": algorithm.name, "version": algorithm.version,
                                                  "tool_version": algorithm.tool_version,
                                                  "parameters": task.payload.get("parameters", {})} if algorithm else None,
                                    "source": {"source_id": source.source_id, "name": source.name,
                                               "license": source.license} if source else None} if latest else None)}

    @staticmethod
    def _valid_running(session: Session, lease: Lease, now: datetime) -> AnalysisTask | None:
        task = session.get(AnalysisTask, lease.task_id)
        if (task and task.status == TaskStatus.RUNNING.value and task.lease_token == lease.token
                and task.lease_generation == lease.generation and task.lease_expires_at
                and task.lease_expires_at > now):
            return task
        return None
