from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.server.server import _queue_worker, _run_tasks


class QueueWorkerStopException(Exception):
    """Exception used to stop the infinite worker loop in tests."""
    pass


@pytest.mark.asyncio
async def test_queue_worker_resilient_to_cancellation() -> None:
    """Verify that a run task cancellation does not crash or stop the queue worker."""
    # 1. Setup mock run
    mock_run = MagicMock()
    mock_run.run_id = "test-run-cancel-123"
    mock_run.topic = "Testing Cancellation"
    mock_run.model_name = "test-model"

    # First call returns the run, second call raises QueueWorkerStopException to exit the loop
    claim_mock = AsyncMock(side_effect=[mock_run, QueueWorkerStopException("stop loop")])

    # We mock _run_pipeline_bg to simulate a running pipeline that can be cancelled
    async def mock_run_pipeline_bg(run_id: str, topic: str, model: str | None = None) -> None:
        try:
            await asyncio.sleep(5.0)
        except asyncio.CancelledError:
            raise

    emit_mock = AsyncMock()

    # Clear run tasks track
    _run_tasks.clear()

    # Patch the dependencies
    with patch("src.server.server._claim_next_queued_run", new=claim_mock), \
         patch("src.server.server._emit_pipeline_state", new=emit_mock), \
         patch("src.server.server._run_pipeline_bg", new=mock_run_pipeline_bg):

        # Start the queue worker task
        worker_task = asyncio.create_task(_queue_worker(1))

        # Give it a brief moment to claim the run and spin up the task
        await asyncio.sleep(0.02)

        # Verify that the run task is registered
        assert mock_run.run_id in _run_tasks
        run_task = _run_tasks[mock_run.run_id]
        assert not run_task.done()

        # Simulate user stopping/cancelling the run
        run_task.cancel()

        # Await the worker task to finish. It should raise QueueWorkerStopException
        # since the loop continued and called _claim_next_queued_run again.
        with pytest.raises(QueueWorkerStopException):
            await worker_task

        # Verify the run task was cleaned up and removed
        assert mock_run.run_id not in _run_tasks


@pytest.mark.asyncio
async def test_queue_worker_propagates_own_cancellation() -> None:
    """Verify that when the worker task itself is cancelled (e.g. shutdown), it propagates CancelledError."""
    # 1. Setup mock run
    mock_run = MagicMock()
    mock_run.run_id = "test-run-cancel-456"
    mock_run.topic = "Testing Worker Cancel"
    mock_run.model_name = "test-model"

    claim_mock = AsyncMock(return_value=mock_run)

    async def mock_run_pipeline_bg(run_id: str, topic: str, model: str | None = None) -> None:
        await asyncio.sleep(5.0)

    emit_mock = AsyncMock()
    _run_tasks.clear()

    with patch("src.server.server._claim_next_queued_run", new=claim_mock), \
         patch("src.server.server._emit_pipeline_state", new=emit_mock), \
         patch("src.server.server._run_pipeline_bg", new=mock_run_pipeline_bg):

        # Start the worker task
        worker_task = asyncio.create_task(_queue_worker(1))

        await asyncio.sleep(0.02)

        # Cancel the worker task itself (simulating server shutdown)
        worker_task.cancel()

        # The worker task should propagate CancelledError
        with pytest.raises(asyncio.CancelledError):
            await worker_task
