"""Integration tests for Socket.IO server + EventBus bridge."""

from __future__ import annotations

import os
import tempfile
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import src.database.session
import src.server.server
from src.database.models import Base
from src.server.event_bus import EventBus
from src.server.events import (
    AgentStartEvent,
    PipelineCompleteEvent,
    PipelineStartEvent,
)
from src.server.server import _get_pipeline_state_from_db, sio, start_bridge


@pytest_asyncio.fixture(autouse=True)
async def setup_test_db():
    """Fixture that intercepts production DB engine and sets up a temp SQLite database for tests."""
    db_fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(db_fd)
    db_url = f"sqlite+aiosqlite:///{db_path}"

    test_engine = create_async_engine(db_url)
    test_session = async_sessionmaker(
        bind=test_engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )

    # Patch session engine and async_session maker references
    orig_engine = src.database.session.engine
    orig_session = src.database.session.async_session
    src.database.session.engine = test_engine
    src.database.session.async_session = test_session

    # Also patch direct imports in server.py
    orig_server_session = src.server.server.async_session
    orig_server_init = src.server.server.init_db
    src.server.server.async_session = test_session

    # Create tables
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield test_session

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()

    try:
        os.unlink(db_path)
    except Exception:
        pass

    src.database.session.engine = orig_engine
    src.database.session.async_session = orig_session
    src.server.server.async_session = orig_server_session
    src.server.server.init_db = orig_server_init


class TestSocketIOBridge:
    """Unit tests for the Socket.IO server bridge logic."""

    def test_start_bridge_registers_listeners(self):
        """start_bridge should subscribe to all event types on EventBus."""
        start_bridge()
        bus = EventBus()
        expected_events = [
            "pipeline:start",
            "pipeline:complete",
            "agent:start",
            "agent:complete",
            "agent:error",
            "agent:thinking",
        ]
        for evt in expected_events:
            assert evt in bus._listeners
            assert len(bus._listeners[evt]) > 0

    @pytest.mark.asyncio
    async def test_broadcast_stores_pipeline_state(self):
        """Broadcasting pipeline:start should create a state snapshot."""
        from src.server.server import _broadcast

        with patch.object(sio, "emit", new_callable=AsyncMock):
            event = PipelineStartEvent(
                run_id="test-run-1",
                topic="Testing",
                model_name="qwen3:27b",
                pipeline_stages=["researcher", "synthesizer", "critic", "writer"],
                timestamp="2024-01-01T00:00:00Z",
            )
            await _broadcast("pipeline:start", event)

        state = await _get_pipeline_state_from_db("test-run-1")
        assert state is not None
        assert state["status"] == "running"
        assert state["topic"] == "Testing"

    @pytest.mark.asyncio
    async def test_broadcast_updates_agent_state(self):
        """Broadcasting agent events should update the state snapshot."""
        from src.server.server import _broadcast

        with patch.object(sio, "emit", new_callable=AsyncMock):
            # First create the pipeline
            start_event = PipelineStartEvent(
                run_id="test-run-2",
                topic="Agents",
                model_name="m",
                pipeline_stages=["researcher"],
                timestamp="ts1",
            )
            await _broadcast("pipeline:start", start_event)

            # Then emit agent:start
            agent_event = AgentStartEvent(
                run_id="test-run-2",
                agent_name="researcher",
                model_name="m",
                prompt_text="hello",
                timestamp="ts2",
            )
            await _broadcast("agent:start", agent_event)

        state = await _get_pipeline_state_from_db("test-run-2")
        assert state is not None
        assert "researcher" in state["stages"]
        assert state["stages"]["researcher"]["event"] == "agent:start"

    @pytest.mark.asyncio
    async def test_broadcast_pipeline_complete(self):
        """Broadcasting pipeline:complete should mark state completed."""
        from src.server.server import _broadcast

        with patch.object(sio, "emit", new_callable=AsyncMock):
            start_event = PipelineStartEvent(
                run_id="test-run-3",
                topic="Test",
                model_name="m",
                pipeline_stages=[],
                timestamp="ts1",
            )
            await _broadcast("pipeline:start", start_event)

            complete_event = PipelineCompleteEvent(
                run_id="test-run-3",
                output_path="/kb/test.md",
                total_duration_ms=5000,
                timestamp="ts2",
            )
            await _broadcast("pipeline:complete", complete_event)

        state = await _get_pipeline_state_from_db("test-run-3")
        assert state is not None
        assert state["status"] == "completed"
        assert state["total_duration_ms"] == 5000
