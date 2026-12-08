from enum import StrEnum


class TaskStatus(StrEnum):
    QUEUED = "Queued"
    RUNNING = "Running"
    RETRYING = "Retrying"
    SUCCEEDED = "Succeeded"
    PARTIAL = "Partial"
    FAILED = "Failed"
    CANCELLED = "Cancelled"


TERMINAL = {TaskStatus.SUCCEEDED, TaskStatus.PARTIAL, TaskStatus.FAILED, TaskStatus.CANCELLED}
ALLOWED = {
    TaskStatus.QUEUED: {TaskStatus.RUNNING, TaskStatus.CANCELLED},
    TaskStatus.RUNNING: {
        TaskStatus.SUCCEEDED, TaskStatus.PARTIAL, TaskStatus.FAILED,
        TaskStatus.RETRYING, TaskStatus.CANCELLED,
    },
    TaskStatus.RETRYING: {TaskStatus.RUNNING, TaskStatus.CANCELLED, TaskStatus.FAILED},
}


def validate_transition(current: TaskStatus, target: TaskStatus) -> None:
    if target not in ALLOWED.get(current, set()):
        raise ValueError(f"Illegal task transition: {current.value} -> {target.value}")
