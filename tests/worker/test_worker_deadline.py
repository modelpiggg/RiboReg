import multiprocessing
import time

import pytest

from riboreg_worker.main import RemoteTaskError, TaskCancelledError, TaskTimeoutError, run_isolated_task, run_task


def test_isolated_task_returns_before_deadline():
    assert run_isolated_task(0.02, 5, runner=time.sleep) is None


def test_isolated_task_deadline_terminates_child_process():
    with pytest.raises(TaskTimeoutError, match="exceeded configured") as exc_info:
        run_isolated_task(30, 1, runner=time.sleep, poll_interval=0.05)
    # Measure from the child-ready handshake. Windows spawn and module import
    # time is startup latency, not biological task execution time.
    assert exc_info.value.task_elapsed_seconds is not None
    assert 1 <= exc_info.value.task_elapsed_seconds <= 1.2
    assert exc_info.value.termination_seconds is not None
    assert exc_info.value.termination_seconds < 2
    assert not [child for child in multiprocessing.active_children()
                if child.name == "riboreg-analysis-task"]
    # The Worker remains usable after terminating an over-deadline child.
    assert run_isolated_task(0.02, 5, runner=time.sleep) is None


def test_cancelled_isolated_task_terminates_child_process():
    with pytest.raises(TaskCancelledError):
        run_isolated_task(30, 10, runner=time.sleep,
                          cancellation_requested=lambda: True, poll_interval=0.02)
    assert not [child for child in multiprocessing.active_children()
                if child.name == "riboreg-analysis-task"]


def test_isolated_worker_preserves_domain_failure_details():
    with pytest.raises(RemoteTaskError) as caught:
        run_isolated_task(
            {"kind": "pwm_scan", "sequence": "ACG", "pwms": [{"matrix": []}]},
            30,
            runner=run_task,
        )
    assert caught.value.error_type == "ValueError"
    assert "PWM" in str(caught.value)
    assert "analysis_service.py" in caught.value.remote_traceback
