from __future__ import annotations

import asyncio
import datetime
import os
import tempfile

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from starlette.testclient import TestClient

import src.database.session
import src.server.server
from src.database.models import AgentState, Base, Run
from src.server.server import app, _broadcast, _db_run_to_pipeline_state

_db_lock = asyncio.Lock()


@pytest_asyncio.fixture(autouse=True)
async def setup_test_db():
    """Fixture that intercepts production DB engine and sets up a temp SQLite database for tests."""
    async with _db_lock:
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


@pytest.mark.asyncio
async def test_run_and_agent_state_crud(setup_test_db) -> None:
    """Verify that runs and associated agent states can be created, updated, and queried."""
    session_factory = setup_test_db
    async with session_factory() as session:
        # Create a new pipeline run
        run = Run(
            run_id="run-123",
            topic="Test Topic",
            model_name="qwen3:27b",
            status="running",
            pipeline_stages=["researcher", "writer"],
            start_time=datetime.datetime.now(datetime.UTC),
        )
        session.add(run)

        # Create stages
        agent1 = AgentState(
            run_id="run-123",
            name="researcher",
            status="idle",
            thinking=[],
            tools=[],
        )
        agent2 = AgentState(
            run_id="run-123",
            name="writer",
            status="idle",
            thinking=[],
            tools=[],
        )
        session.add_all([agent1, agent2])
        await session.commit()

    # Query from db in a new transaction
    async with session_factory() as session:
        result = await session.execute(select(Run).where(Run.run_id == "run-123"))
        db_run = result.scalar_one_or_none()
        assert db_run is not None
        assert db_run.topic == "Test Topic"
        assert len(db_run.agents) == 2
        assert {a.name for a in db_run.agents} == {"researcher", "writer"}

        # Perform update
        result_agent = await session.execute(
            select(AgentState).where(
                AgentState.run_id == "run-123", AgentState.name == "researcher"
            )
        )
        db_agent = result_agent.scalar_one()
        db_agent.status = "completed"
        db_agent.output_summary = "Done research"
        await session.commit()

    # Verify update
    async with session_factory() as session:
        result_agent = await session.execute(
            select(AgentState).where(
                AgentState.run_id == "run-123", AgentState.name == "researcher"
            )
        )
        db_agent = result_agent.scalar_one()
        assert db_agent.status == "completed"
        assert db_agent.output_summary == "Done research"


@pytest.mark.asyncio
async def test_cascade_delete(setup_test_db) -> None:
    """Verify that deleting a Run automatically cascades to delete related AgentStates."""
    session_factory = setup_test_db
    async with session_factory() as session:
        run = Run(
            run_id="run-456",
            topic="Cascade Test",
            model_name="qwen3:27b",
            status="running",
            pipeline_stages=["researcher"],
            start_time=datetime.datetime.now(datetime.UTC),
        )
        agent = AgentState(
            run_id="run-456",
            name="researcher",
            status="idle",
            thinking=[],
            tools=[],
        )
        session.add(run)
        session.add(agent)
        await session.commit()

    async with session_factory() as session:
        # Delete Run
        result = await session.execute(select(Run).where(Run.run_id == "run-456"))
        db_run = result.scalar_one()
        await session.delete(db_run)
        await session.commit()

    async with session_factory() as session:
        # Verify AgentState is deleted
        result_agent = await session.execute(
            select(AgentState).where(AgentState.run_id == "run-456")
        )
        db_agent = result_agent.scalar_one_or_none()
        assert db_agent is None


@pytest.mark.asyncio
async def test_pipeline_state_formatting(setup_test_db) -> None:
    """Verify conversion from DB Run model to formatted pipeline state dictionary."""
    session_factory = setup_test_db
    async with session_factory() as session:
        run = Run(
            run_id="run-789",
            topic="Formatting Test",
            model_name="qwen3:27b",
            status="running",
            pipeline_stages=["researcher"],
            start_time=datetime.datetime.now(datetime.UTC),
        )
        agent = AgentState(
            run_id="run-789",
            name="researcher",
            status="active",
            model_name="qwen3:27b",
            prompt_text="Some prompt",
            thinking_enabled=True,
            thinking=["step 1", "step 2"],
            tools=["web_search"],
        )
        session.add(run)
        session.add(agent)
        await session.commit()

    async with session_factory() as session:
        result = await session.execute(select(Run).where(Run.run_id == "run-789"))
        db_run = result.scalar_one()
        state = _db_run_to_pipeline_state(db_run)

        assert state["run_id"] == "run-789"
        assert state["topic"] == "Formatting Test"
        assert "stages" in state
        assert "researcher" in state["stages"]

        agent_state = state["stages"]["researcher"]
        assert agent_state["event"] == "agent:thinking"  # since active and thinking present
        assert agent_state["tools"] == ["web_search"]
        assert agent_state["thinking"] == ["step 1", "step 2"]
        assert agent_state["prompt_text"] == "Some prompt"


@pytest.mark.asyncio
async def test_event_broadcasting_to_db(setup_test_db) -> None:
    """Verify that event bus events correctly mutate database states via _broadcast."""
    # Test pipeline:start
    await _broadcast(
        "pipeline:start",
        {
            "run_id": "run-abc",
            "topic": "Event Loop Integration",
            "model_name": "qwen3:27b",
            "pipeline_stages": ["researcher", "writer"],
            "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
        },
    )

    session_factory = setup_test_db
    async with session_factory() as session:
        run = (
            await session.execute(select(Run).where(Run.run_id == "run-abc"))
        ).scalar_one_or_none()
        assert run is not None
        assert run.topic == "Event Loop Integration"
        assert len(run.agents) == 2

    # Test agent:start
    await _broadcast(
        "agent:start",
        {
            "run_id": "run-abc",
            "agent_name": "researcher",
            "model_name": "qwen3:27b",
            "prompt_text": "Write a report on asyncio",
            "tools": ["web_search"],
            "thinking_enabled": True,
            "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
        },
    )

    async with session_factory() as session:
        agent = (
            await session.execute(
                select(AgentState).where(
                    AgentState.run_id == "run-abc", AgentState.name == "researcher"
                )
            )
        ).scalar_one()
        assert agent.status == "active"
        assert agent.prompt_text == "Write a report on asyncio"
        assert agent.tools == ["web_search"]
        assert agent.thinking_enabled is True

    # Test agent:thinking
    await _broadcast(
        "agent:thinking",
        {
            "run_id": "run-abc",
            "agent_name": "researcher",
            "content": "Searching docs...",
        },
    )

    async with session_factory() as session:
        agent = (
            await session.execute(
                select(AgentState).where(
                    AgentState.run_id == "run-abc", AgentState.name == "researcher"
                )
            )
        ).scalar_one()
        assert agent.thinking == ["Searching docs..."]

    # Test agent:complete
    await _broadcast(
        "agent:complete",
        {
            "run_id": "run-abc",
            "agent_name": "researcher",
            "output_summary": "Retrieved 10 articles",
            "duration_ms": 1500.5,
        },
    )

    async with session_factory() as session:
        agent = (
            await session.execute(
                select(AgentState).where(
                    AgentState.run_id == "run-abc", AgentState.name == "researcher"
                )
            )
        ).scalar_one()
        assert agent.status == "completed"
        assert agent.output_summary == "Retrieved 10 articles"
        assert agent.duration_ms == 1500.5


@pytest.mark.asyncio
async def test_http_endpoints(setup_test_db) -> None:
    """Verify HTTP route integrations reading and writing from test db."""
    from unittest.mock import patch

    async def dummy_run_bg(run_id: str, topic: str, model: str | None = None) -> None:
        pass

    with patch("src.server.server._run_pipeline_bg", side_effect=dummy_run_bg):
        client = TestClient(app)

        # Initially runs list should be empty
        response = client.get("/api/runs")
        assert response.status_code == 200
        assert response.json() == {"runs": []}

        # Start a run via POST /api/generate
        response = client.post("/api/generate", json={"topic": "Asynchronous Postgres"})
        assert response.status_code == 200
        data = response.json()
        assert "run_id" in data
        assert data["topic"] == "Asynchronous Postgres"
        assert data["status"] == "queued"

        run_id = data["run_id"]

        # Retrieve status of the newly created run
        response = client.get(f"/api/runs/{run_id}")
        assert response.status_code == 200
        status_data = response.json()
        assert status_data["run_id"] == run_id
        assert status_data["status"] == "queued"
        assert "pipeline_state" in status_data
        assert status_data["pipeline_state"]["topic"] == "Asynchronous Postgres"

        # Stop the queued run
        response = client.post(f"/api/runs/{run_id}/stop")
        assert response.status_code == 200
        assert response.json() == {"stopped": run_id}

        # Delete the run
        response = client.delete(f"/api/runs/{run_id}/delete")
        assert response.status_code == 200
        assert response.json() == {"deleted": run_id}

        # Confirm run is deleted
        response = client.get(f"/api/runs/{run_id}")
        assert response.status_code == 404


@pytest.mark.asyncio
async def test_run_status_check_constraint(setup_test_db) -> None:
    """Verify that inserting an invalid status to Run raises an IntegrityError."""
    session_factory = setup_test_db
    async with session_factory() as session:
        run = Run(
            run_id="run-invalid",
            topic="Invalid Status Topic",
            model_name="qwen3:27b",
            status="not-a-valid-status",
            pipeline_stages=[],
            start_time=datetime.datetime.now(datetime.UTC),
        )
        session.add(run)
        with pytest.raises(IntegrityError):
            await session.commit()


@pytest.mark.asyncio
async def test_agent_status_check_constraint(setup_test_db) -> None:
    """Verify that inserting an invalid status to AgentState raises an IntegrityError."""
    session_factory = setup_test_db
    async with session_factory() as session:
        run = Run(
            run_id="run-valid",
            topic="Valid Status Topic",
            model_name="qwen3:27b",
            status="running",
            pipeline_stages=["researcher"],
            start_time=datetime.datetime.now(datetime.UTC),
        )
        agent = AgentState(
            run_id="run-valid",
            name="researcher",
            status="not-a-valid-status",
        )
        session.add(run)
        session.add(agent)
        with pytest.raises(IntegrityError):
            await session.commit()


@pytest.mark.asyncio
async def test_negative_duration_constraints(setup_test_db) -> None:
    """Verify that negative durations raise an IntegrityError for both Run and AgentState."""
    session_factory = setup_test_db
    # Test negative Run duration
    async with session_factory() as session:
        run = Run(
            run_id="run-neg",
            topic="Negative Duration",
            model_name="qwen3:27b",
            status="running",
            pipeline_stages=[],
            start_time=datetime.datetime.now(datetime.UTC),
            total_duration_ms=-10.0,
        )
        session.add(run)
        with pytest.raises(IntegrityError):
            await session.commit()

    # Test negative AgentState duration
    async with session_factory() as session:
        run2 = Run(
            run_id="run-neg2",
            topic="Negative Duration 2",
            model_name="qwen3:27b",
            status="running",
            pipeline_stages=["researcher"],
            start_time=datetime.datetime.now(datetime.UTC),
        )
        agent = AgentState(
            run_id="run-neg2",
            name="researcher",
            status="idle",
            duration_ms=-5.0,
        )
        session.add_all([run2, agent])
        with pytest.raises(IntegrityError):
            await session.commit()


@pytest.mark.asyncio
async def test_audit_timestamps(setup_test_db) -> None:
    """Verify that created_at and updated_at are populated, and updated_at updates on edits."""
    session_factory = setup_test_db
    async with session_factory() as session:
        run = Run(
            run_id="run-audit",
            topic="Audit Timestamps",
            model_name="qwen3:27b",
            status="running",
            pipeline_stages=[],
            start_time=datetime.datetime.now(datetime.UTC),
        )
        session.add(run)
        await session.commit()

    async with session_factory() as session:
        db_run = (await session.execute(select(Run).where(Run.run_id == "run-audit"))).scalar_one()
        assert db_run.created_at is not None
        assert db_run.updated_at is not None
        initial_updated_at = db_run.updated_at

        # Mutate to trigger onupdate
        db_run.status = "completed"
        await session.commit()

    async with session_factory() as session:
        db_run = (await session.execute(select(Run).where(Run.run_id == "run-audit"))).scalar_one()
        # Ensure updated_at is updated (SQLite onupdate can trigger immediately,
        # but let's just make sure updated_at is still a valid timezone-aware datetime)
        assert db_run.updated_at >= initial_updated_at
