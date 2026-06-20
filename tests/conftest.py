"""Root conftest — propagate loguru messages into Python's logging so caplog works."""

from __future__ import annotations

import contextlib
import logging

import pytest
from loguru import logger


@pytest.fixture(autouse=True)
def _propagate_loguru_to_caplog(caplog: pytest.LogCaptureFixture) -> None:
    """Route loguru output through stdlib logging so pytest's caplog captures it."""

    class _PropagateHandler(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            logging.getLogger(record.name).handle(record)

    handler_id = logger.add(
        _PropagateHandler(),
        format="{message}",
    )
    yield  # type: ignore[misc]
    with contextlib.suppress(ValueError):
        logger.remove(handler_id)
