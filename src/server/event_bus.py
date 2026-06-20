"""EventBus — singleton event emitter for pipeline lifecycle events."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Callable, Coroutine
from typing import Any, ClassVar

from loguru import logger

_CB = Callable[..., Coroutine[Any, Any, Any]]


class EventBus:
    """Process-wide singleton that dispatches pipeline/agent events.

    Listeners are async callables registered via ``on(event, callback)``.
    ``emit()`` is fire-and-forget — it schedules callbacks on the running
    event loop without blocking the caller.  If no loop is running or no
    listeners are registered the call is a silent no-op.
    """

    _instance: ClassVar[EventBus | None] = None
    _listeners: dict[str, list[_CB]]

    def __new__(cls) -> EventBus:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        if not hasattr(self, "_listeners"):
            self._listeners = defaultdict(list)

    # -- public API --------------------------------------------------------

    def on(self, event: str, callback: _CB) -> None:
        """Register an async callback for *event*."""
        self._listeners[event].append(callback)
        logger.debug("EventBus — registered listener for '{}'", event)

    def off(self, event: str, callback: _CB | None = None) -> None:
        """Remove a specific callback, or all callbacks for *event*."""
        if callback is None:
            self._listeners.pop(event, None)
        else:
            cbs = self._listeners.get(event, [])
            self._listeners[event] = [cb for cb in cbs if cb is not callback]

    def emit(self, event: str, data: Any = None) -> None:  # noqa: ANN401
        """Fire-and-forget: schedule all listeners for *event*.

        Does nothing if there are no listeners or no running event loop.
        """
        callbacks = self._listeners.get(event)
        if not callbacks:
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return  # no loop — silently skip

        for cb in callbacks:
            loop.create_task(self._safe_invoke(cb, event, data))

    @property
    def listeners(self) -> dict[str, list[_CB]]:
        return dict(self._listeners)

    def clear(self) -> None:
        """Remove all listeners (useful for tests)."""
        self._listeners.clear()

    # -- internals ---------------------------------------------------------

    @staticmethod
    async def _safe_invoke(cb: _CB, event: str, data: Any) -> None:  # noqa: ANN401
        try:
            await cb(event, data)
        except Exception:
            logger.opt(exception=True).warning("EventBus listener error on '{}'", event)

    @classmethod
    def reset(cls) -> None:
        """Destroy the singleton (testing only)."""
        if cls._instance is not None:
            cls._instance._listeners.clear()
            cls._instance = None
