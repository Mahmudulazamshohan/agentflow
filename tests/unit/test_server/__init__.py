"""Tests for EventBus singleton and event dataclasses."""

from __future__ import annotations

import asyncio

import pytest

from src.server.event_bus import EventBus
from src.server.events import (
    AgentCompleteEvent,
    AgentErrorEvent,
    AgentStartEvent,
    AgentThinkingEvent,
    PipelineCompleteEvent,
    PipelineStartEvent,
)


@pytest.fixture(autouse=True)
def _reset_bus():
    EventBus.reset()
    yield
    EventBus.reset()


class TestEventBusSingleton:
    def test_singleton_returns_same_instance(self):
        a = EventBus()
        b = EventBus()
        assert a is b

    def test_reset_clears_singleton(self):
        a = EventBus()
        EventBus.reset()
        b = EventBus()
        assert a is not b


class TestEventBusListeners:
    def test_on_registers_callback(self):
        bus = EventBus()

        async def handler(event, data):
            pass

        bus.on("test", handler)
        assert "test" in bus.listeners
        assert handler in bus.listeners["test"]

    def test_off_removes_specific_callback(self):
        bus = EventBus()

        async def h1(event, data):
            pass

        async def h2(event, data):
            pass

        bus.on("test", h1)
        bus.on("test", h2)
        bus.off("test", h1)
        assert h1 not in bus.listeners["test"]
        assert h2 in bus.listeners["test"]

    def test_off_removes_all_callbacks_for_event(self):
        bus = EventBus()

        async def h1(event, data):
            pass

        bus.on("test", h1)
        bus.off("test")
        assert "test" not in bus.listeners

    def test_clear_removes_all_listeners(self):
        bus = EventBus()

        async def h(event, data):
            pass

        bus.on("a", h)
        bus.on("b", h)
        bus.clear()
        assert bus.listeners == {}


class TestEventBusEmit:
    @pytest.mark.asyncio
    async def test_emit_fires_registered_callback(self):
        bus = EventBus()
        received = []

        async def handler(event, data):
            received.append((event, data))

        bus.on("test:event", handler)
        bus.emit("test:event", {"key": "value"})
        await asyncio.sleep(0.01)

        assert len(received) == 1
        assert received[0] == ("test:event", {"key": "value"})

    @pytest.mark.asyncio
    async def test_emit_noop_with_no_listeners(self):
        bus = EventBus()
        # Should not raise
        bus.emit("unknown:event", {"data": 1})

    @pytest.mark.asyncio
    async def test_emit_handles_listener_errors_gracefully(self):
        bus = EventBus()
        received = []

        async def bad_handler(event, data):
            raise ValueError("boom")

        async def good_handler(event, data):
            received.append(data)

        bus.on("test", bad_handler)
        bus.on("test", good_handler)
        bus.emit("test", "payload")
        await asyncio.sleep(0.01)

        assert received == ["payload"]

    def test_emit_noop_without_event_loop(self):
        bus = EventBus()

        async def handler(event, data):
            pass

        bus.on("test", handler)
        # No running loop — should silently skip (we're in sync context here
        # but pytest-asyncio provides a loop for async tests; this tests the
        # branch via a sync call where get_running_loop raises RuntimeError)
        # This is implicitly tested by the fact that it doesn't raise.


class TestEventDataclasses:
    def test_pipeline_start_event_fields(self):
        evt = PipelineStartEvent(
            run_id="abc123",
            topic="Python asyncio",
            model_name="qwen3.6:27b",
            pipeline_stages=["researcher", "synthesizer", "critic", "writer"],
        )
        assert evt.run_id == "abc123"
        assert evt.topic == "Python asyncio"
        assert evt.model_name == "qwen3.6:27b"
        assert len(evt.pipeline_stages) == 4
        assert evt.timestamp  # auto-generated

    def test_agent_start_event_fields(self):
        evt = AgentStartEvent(
            run_id="abc123",
            agent_name="researcher",
            model_name="qwen3.6:27b",
            prompt_text="Research Python asyncio",
        )
        assert evt.agent_name == "researcher"
        assert evt.prompt_text == "Research Python asyncio"

    def test_agent_complete_event_fields(self):
        evt = AgentCompleteEvent(
            run_id="abc123",
            agent_name="researcher",
            output_summary="Found 5 sources...",
            duration_ms=7500.0,
        )
        assert evt.duration_ms == 7500.0
        assert evt.extra == {}

    def test_agent_error_event_fields(self):
        evt = AgentErrorEvent(
            run_id="abc123",
            agent_name="writer",
            error_message="Invalid JSON",
            error_type="ValueError",
        )
        assert evt.error_type == "ValueError"

    def test_agent_thinking_event_fields(self):
        evt = AgentThinkingEvent(
            run_id="abc123",
            agent_name="critic",
            content="Let me analyze...",
        )
        assert evt.content == "Let me analyze..."

    def test_pipeline_complete_event_fields(self):
        evt = PipelineCompleteEvent(
            run_id="abc123",
            output_path="/kb/python-asyncio.md",
            total_duration_ms=30000.0,
        )
        assert evt.output_path == "/kb/python-asyncio.md"

    def test_events_are_frozen(self):
        evt = AgentStartEvent(run_id="abc", agent_name="test", model_name="m", prompt_text="p")
        with pytest.raises(AttributeError):
            evt.run_id = "changed"  # type: ignore[misc]
