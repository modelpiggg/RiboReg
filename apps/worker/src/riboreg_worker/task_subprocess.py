"""Lightweight spawn target for isolated analysis tasks.

Keep this module free of application imports: Windows spawn imports the process
target before it starts the task, so importing the full Worker here would make
pytest/bootstrap latency part of startup and can also make the task deadline
unreliable. The selected callable is imported after the child reports booted.
"""

from __future__ import annotations

from importlib import import_module
import traceback
from typing import Any


def run_callable(connection: Any, module_name: str, qualname: str, payload: object) -> None:
    try:
        connection.send(("starting",))
        target: Any = import_module(module_name)
        for name in qualname.split("."):
            target = getattr(target, name)
        connection.send(("ready",))
        connection.send(("ok", target(payload)))
    except BaseException as exc:
        try:
            connection.send(("error", type(exc).__name__, str(exc)[:1000],
                             "".join(traceback.format_tb(exc.__traceback__))[-8000:]))
        except (BrokenPipeError, EOFError, OSError):
            pass
    finally:
        connection.close()
