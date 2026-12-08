import pytest

from riboreg_platform_core.domain.task_state import TaskStatus, validate_transition


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (TaskStatus.QUEUED, TaskStatus.RUNNING),
        (TaskStatus.QUEUED, TaskStatus.CANCELLED),
        (TaskStatus.RUNNING, TaskStatus.RETRYING),
        (TaskStatus.RUNNING, TaskStatus.PARTIAL),
        (TaskStatus.RETRYING, TaskStatus.RUNNING),
        (TaskStatus.RETRYING, TaskStatus.FAILED),
    ],
)
def test_allowed_task_transitions(current, target):
    validate_transition(current, target)


@pytest.mark.parametrize("terminal", [TaskStatus.SUCCEEDED, TaskStatus.PARTIAL, TaskStatus.FAILED, TaskStatus.CANCELLED])
def test_terminal_statuses_cannot_be_reopened(terminal):
    with pytest.raises(ValueError, match="Illegal task transition"):
        validate_transition(terminal, TaskStatus.RUNNING)
