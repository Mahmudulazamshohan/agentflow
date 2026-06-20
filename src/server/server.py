"""ASGI server that bridges EventBus events to connected UI clients via Socket.IO."""

from __future__ import annotations

import asyncio
import dataclasses
import datetime
import uuid
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from pathlib import Path
from typing import Any

import httpx
import socketio  # type: ignore[import-untyped]
from sqlalchemy import delete, func, select
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from src.config import load_config
from src.container import build as build_container
from loguru import logger
from src.database.models import AgentState, Run, RunQueue
from src.database.session import async_session, init_db
from src.server.event_bus import EventBus

sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ],
)

_sio_asgi = socketio.ASGIApp(sio)

# Track active tasks keyed by run_id
_run_tasks: dict[str, asyncio.Task[None]] = {}


_queue_workers: list[asyncio.Task[None]] = []
_queue_lock = asyncio.Lock()
_queue_wakeup: asyncio.Event | None = None


def _serialize(data: Any) -> Any:  # noqa: ANN401
    """Convert dataclass instances to dicts for JSON serialization."""
    if dataclasses.is_dataclass(data) and not isinstance(data, type):
        return dataclasses.asdict(data)
    return data


def _parse_timestamp(ts_str: object) -> datetime.datetime:
    if not ts_str or not isinstance(ts_str, str):
        return datetime.datetime.now(datetime.UTC)
    try:
        if ts_str.endswith("Z"):
            ts_str = ts_str[:-1] + "+00:00"
        return datetime.datetime.fromisoformat(ts_str)
    except Exception:
        return datetime.datetime.now(datetime.UTC)


def _db_run_to_pipeline_state(run: Run) -> dict[str, Any]:
    stages_dict = {}
    for agent in run.agents:
        event = "agent:start"
        if agent.status == "completed":
            event = "agent:complete"
        elif agent.status == "error":
            event = "agent:error"
        elif agent.status == "active" and agent.thinking:
            event = "agent:thinking"

        stages_dict[agent.name] = {
            "event": event,
            "run_id": run.run_id,
            "agent_name": agent.name,
            "model_name": agent.model_name,
            "prompt_text": agent.prompt_text,
            "output_summary": agent.output_summary,
            "error": agent.error,
            "tools": agent.tools or [],
            "thinking_enabled": agent.thinking_enabled,
            "thinking": agent.thinking or [],
            "duration_ms": agent.duration_ms,
            "status": agent.status,
            "start_time": agent.start_time.isoformat() if agent.start_time else None,
        }

    return {
        "run_id": run.run_id,
        "topic": run.topic,
        "model_name": run.model_name,
        "status": run.status,
        "pipeline_stages": run.pipeline_stages or [],
        "start_time": run.start_time.isoformat() if run.start_time else None,
        "total_duration_ms": run.total_duration_ms,
        "output_path": run.output_path,
        "error": run.error,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "stages": stages_dict,
    }


async def _emit_pipeline_state(run_id: str) -> None:
    state = await _get_pipeline_state_from_db(run_id)
    if state:
        await sio.emit("pipeline:state", state)


def _wake_queue_workers() -> None:
    if _queue_wakeup is not None:
        _queue_wakeup.set()


async def _next_queue_position() -> int:
    async with async_session() as session:
        result = await session.execute(select(func.max(RunQueue.position)))
        current_max = result.scalar_one_or_none()
        return int(current_max or 0) + 1


async def _claim_next_queued_run(worker_id: str) -> Run | None:
    """Claim the next queued run from the database for this process."""
    async with _queue_lock, async_session() as session, session.begin():
        result = await session.execute(
            select(RunQueue)
            .where(RunQueue.status == "queued")
            .order_by(RunQueue.position, RunQueue.queued_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        queue_item = result.scalar_one_or_none()
        if queue_item is None:
            return None

        run_result = await session.execute(select(Run).where(Run.run_id == queue_item.run_id))
        run = run_result.scalar_one_or_none()
        if run is None or run.status != "queued":
            queue_item.status = "cancelled"
            queue_item.finished_at = datetime.datetime.now(datetime.UTC)
            return None

        now = datetime.datetime.now(datetime.UTC)
        queue_item.status = "running"
        queue_item.worker_id = worker_id
        queue_item.started_at = now
        run.status = "running"
        run.start_time = now
        return run


async def _mark_queue_finished(run_id: str, status: str) -> None:
    async with async_session() as session, session.begin():
        result = await session.execute(select(RunQueue).where(RunQueue.run_id == run_id))
        queue_item = result.scalar_one_or_none()
        if queue_item:
            queue_item.status = status
            queue_item.finished_at = datetime.datetime.now(datetime.UTC)


async def _get_pipeline_state_from_db(run_id: str) -> dict[str, Any] | None:
    async with async_session() as session:
        result = await session.execute(select(Run).where(Run.run_id == run_id))
        run = result.scalar_one_or_none()
        if run:
            return _db_run_to_pipeline_state(run)
        return None


async def _broadcast(event: str, data: Any) -> None:  # noqa: ANN401
    """Broadcast event to the appropriate room (run_id) or globally."""
    payload = _serialize(data)
    run_id = payload.get("run_id") if isinstance(payload, dict) else None

    if run_id:
        if event == "pipeline:start":
            async with async_session() as session, session.begin():
                run_result = await session.execute(select(Run).where(Run.run_id == run_id))
                run = run_result.scalar_one_or_none()
                if not run:
                    run = Run(
                        run_id=run_id,
                        topic=payload.get("topic", ""),
                        model_name=payload.get("model_name", ""),
                        status="running",
                        pipeline_stages=payload.get("pipeline_stages", []),
                        start_time=_parse_timestamp(payload.get("timestamp")),
                    )
                    session.add(run)
                    for stage_name in payload.get("pipeline_stages", []):
                        agent = AgentState(
                            run_id=run_id,
                            name=stage_name,
                            status="idle",
                            thinking=[],
                            tools=[],
                        )
                        session.add(agent)
                else:
                    run.status = "running"
                    run.topic = payload.get("topic", "")
                    run.model_name = payload.get("model_name", "")
                    run.pipeline_stages = payload.get("pipeline_stages", [])
                    run.start_time = _parse_timestamp(payload.get("timestamp"))

                    existing_stages = {a.name for a in run.agents}
                    for stage_name in payload.get("pipeline_stages", []):
                        if stage_name not in existing_stages:
                            agent = AgentState(
                                run_id=run_id,
                                name=stage_name,
                                status="idle",
                                thinking=[],
                                tools=[],
                            )
                            session.add(agent)
        elif event == "pipeline:complete":
            async with async_session() as session, session.begin():
                run_result = await session.execute(select(Run).where(Run.run_id == run_id))
                run = run_result.scalar_one_or_none()
                if run:
                    final_status = payload.get("status") or "completed"
                    run.status = final_status
                    run.output_path = payload.get("output_path")
                    run.total_duration_ms = payload.get("total_duration_ms")
                    run.error = payload.get("error")
                    queue_result = await session.execute(
                        select(RunQueue).where(RunQueue.run_id == run_id)
                    )
                    queue_item = queue_result.scalar_one_or_none()
                    if queue_item:
                        queue_item.status = final_status
                        queue_item.finished_at = datetime.datetime.now(datetime.UTC)
        elif event == "agent:start":
            async with async_session() as session, session.begin():
                agent_result = await session.execute(
                    select(AgentState).where(
                        AgentState.run_id == run_id,
                        AgentState.name == payload.get("agent_name"),
                    )
                )
                existing_agent = agent_result.scalar_one_or_none()
                if not existing_agent:
                    existing_agent = AgentState(
                        run_id=run_id,
                        name=payload.get("agent_name"),
                    )
                    session.add(existing_agent)
                existing_agent.status = "active"
                existing_agent.model_name = payload.get("model_name")
                existing_agent.prompt_text = payload.get("prompt_text")
                existing_agent.tools = payload.get("tools") or []
                existing_agent.thinking_enabled = payload.get("thinking_enabled", False)
                existing_agent.start_time = _parse_timestamp(payload.get("timestamp"))
                existing_agent.thinking = []
                existing_agent.duration_ms = None
                existing_agent.output_summary = None
                existing_agent.error = None

                # Reset downstream agents to idle to prevent inconsistent UI states on retry
                run_result = await session.execute(select(Run).where(Run.run_id == run_id))
                run = run_result.scalar_one_or_none()
                if run and run.pipeline_stages:
                    stages = run.pipeline_stages
                    current_agent_name = payload.get("agent_name")
                    if current_agent_name in stages:
                        idx = stages.index(current_agent_name)
                        downstream_stages = stages[idx + 1 :]
                        if downstream_stages:
                            downstream_result = await session.execute(
                                select(AgentState).where(
                                    AgentState.run_id == run_id,
                                    AgentState.name.in_(downstream_stages),
                                )
                            )
                            for ds_agent in downstream_result.scalars().all():
                                ds_agent.status = "idle"
                                ds_agent.start_time = None
                                ds_agent.duration_ms = None
                                ds_agent.prompt_text = None
                                ds_agent.output_summary = None
                                ds_agent.error = None
                                ds_agent.thinking = []
                                ds_agent.tools = []
        elif event == "agent:thinking":
            async with async_session() as session, session.begin():
                agent_result = await session.execute(
                    select(AgentState).where(
                        AgentState.run_id == run_id,
                        AgentState.name == payload.get("agent_name"),
                    )
                )
                existing_agent = agent_result.scalar_one_or_none()
                if existing_agent:
                    current_thinking = list(existing_agent.thinking or [])
                    current_thinking.append(payload.get("content", ""))
                    existing_agent.thinking = current_thinking
        elif event.startswith("agent:"):
            async with async_session() as session, session.begin():
                agent_result = await session.execute(
                    select(AgentState).where(
                        AgentState.run_id == run_id,
                        AgentState.name == payload.get("agent_name"),
                    )
                )
                existing_agent = agent_result.scalar_one_or_none()
                if existing_agent:
                    if event == "agent:complete":
                        existing_agent.status = "completed"
                        existing_agent.output_summary = payload.get("output_summary")
                        existing_agent.duration_ms = payload.get("duration_ms")
                    elif event == "agent:error":
                        existing_agent.status = "error"
                        existing_agent.error = payload.get("error_message")

    # Broadcast globally — avoids race between join_run and first agent:start
    await sio.emit(event, payload)


async def _start_run(topic: str, model: str | None = None, force: bool = False) -> str:
    """Register a new run, enqueue it, and return its run_id."""
    run_id = uuid.uuid4().hex[:12]
    config = load_config()
    from src.ollama_utils import resolve_model_name

    model_name = resolve_model_name(config, model)

    async with _queue_lock:
        position = await _next_queue_position()
        async with async_session() as session, session.begin():
            stages = ["researcher"] if config.agents.researcher.enabled else []
            stages.append("writer")
            if config.agents.critic.enabled:
                stages.append("critic")
            run = Run(
                run_id=run_id,
                topic=topic,
                model_name=model_name,
                status="queued",
                pipeline_stages=stages,
                start_time=datetime.datetime.now(datetime.UTC),
                force=force,
            )
            session.add(run)
            session.add(RunQueue(run_id=run_id, status="queued", position=position))
            for stage_name in stages:
                agent = AgentState(
                    run_id=run_id,
                    name=stage_name,
                    status="idle",
                    thinking=[],
                    tools=[],
                )
                session.add(agent)

    await _emit_pipeline_state(run_id)
    _wake_queue_workers()
    return run_id


async def _queue_worker(worker_id: int) -> None:
    """Claim and process queued runs from the database."""
    worker_name = f"worker-{worker_id}"
    while True:
        claimed = await _claim_next_queued_run(worker_name)
        if claimed is None:
            if _queue_wakeup is not None:
                with suppress(TimeoutError):
                    await asyncio.wait_for(_queue_wakeup.wait(), timeout=5.0)
                _queue_wakeup.clear()
            else:
                await asyncio.sleep(5.0)
            continue

        run_id = claimed.run_id
        try:
            await _emit_pipeline_state(run_id)
            task = asyncio.create_task(
                _run_pipeline_bg(run_id, claimed.topic, model=claimed.model_name, force=claimed.force)
            )
            _run_tasks[run_id] = task
            try:
                await task
            except asyncio.CancelledError:
                current_task = asyncio.current_task()
                if task.cancelled() and (current_task is None or not current_task.cancelling()):
                    logger.info("Run {} task was cancelled by user.", run_id)
                else:
                    raise
            finally:
                if _run_tasks.get(run_id) is task:
                    _run_tasks.pop(run_id, None)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            await _cancel_run_cleanup(run_id, "failed", str(exc))


def _start_queue_workers(max_concurrent_runs: int) -> None:
    while len(_queue_workers) < max_concurrent_runs:
        worker_id = len(_queue_workers) + 1
        _queue_workers.append(asyncio.create_task(_queue_worker(worker_id)))


async def _stop_queue_workers() -> None:
    for worker in _queue_workers:
        worker.cancel()
    for worker in _queue_workers:
        with suppress(asyncio.CancelledError):
            await worker
    _queue_workers.clear()


async def _enqueue_existing_pending_runs() -> None:
    async with async_session() as session:
        result = await session.execute(
            select(Run).where(Run.status.in_(["queued", "running"])).order_by(Run.created_at)
        )
        runs = result.scalars().all()
        for idx, run in enumerate(runs, start=1):
            if run.status == "running":
                run.status = "queued"
                run.error = None
            queue_result = await session.execute(
                select(RunQueue).where(RunQueue.run_id == run.run_id)
            )
            queue_item = queue_result.scalar_one_or_none()
            if queue_item:
                queue_item.status = "queued"
                queue_item.worker_id = None
                queue_item.started_at = None
                queue_item.finished_at = None
            else:
                session.add(RunQueue(run_id=run.run_id, status="queued", position=idx))
        await session.commit()
    _wake_queue_workers()


def start_bridge() -> None:
    """Subscribe to all EventBus events and forward to Socket.IO clients."""
    bus = EventBus()
    for evt in [
        "pipeline:start",
        "pipeline:complete",
        "agent:start",
        "agent:complete",
        "agent:error",
        "agent:thinking",
    ]:
        bus.on(evt, _broadcast)


@sio.event  # type: ignore[untyped-decorator]
async def connect(sid: str, environ: dict[str, Any]) -> None:
    pass


@sio.event  # type: ignore[untyped-decorator]
async def disconnect(sid: str) -> None:
    pass


@sio.event  # type: ignore[untyped-decorator]
async def join_run(sid: str, data: dict[str, Any]) -> None:
    """Client joins a run room to receive scoped events."""
    run_id = data.get("run_id")
    if run_id:
        await sio.enter_room(sid, run_id)
        state = await _get_pipeline_state_from_db(run_id)
        if state:
            await sio.emit("pipeline:state", state, to=sid)


@sio.event  # type: ignore[untyped-decorator]
async def leave_run(sid: str, data: dict[str, Any]) -> None:
    """Client leaves a run room."""
    run_id = data.get("run_id")
    if run_id:
        await sio.leave_room(sid, run_id)


@sio.event  # type: ignore[untyped-decorator]
async def generate(sid: str, data: dict[str, Any]) -> dict[str, str]:
    """Handle generate event from client — queues a pipeline run."""
    topic = (data.get("topic") or "").strip()
    if not topic:
        return {"error": "missing topic"}
    force = bool(data.get("force", False))
    run_id = await _start_run(topic, force=force)
    return {"run_id": run_id, "topic": topic, "status": "queued"}


async def _mark_stuck_agents_failed(run_id: str, exc: Exception) -> None:
    """Emit agent:error for any agent still in 'active' (agent:start) state."""
    bus = EventBus()
    async with async_session() as session:
        result = await session.execute(
            select(AgentState).where(AgentState.run_id == run_id, AgentState.status == "active")
        )
        active_agents = result.scalars().all()
        for agent in active_agents:
            bus.emit(
                "agent:error",
                {
                    "run_id": run_id,
                    "agent_name": agent.name,
                    "error_message": str(exc),
                    "error_type": type(exc).__name__,
                },
            )


async def _cancel_run_cleanup(run_id: str, status: str, error: str) -> None:
    """Mark stuck agents failed and emit pipeline:complete. Safe to call from finally."""
    with suppress(Exception):
        await _mark_stuck_agents_failed(run_id, Exception(error))
    await _mark_queue_finished(run_id, status)
    EventBus().emit(
        "pipeline:complete",
        {
            "run_id": run_id,
            "output_path": None,
            "total_duration_ms": 0,
            "status": status,
            "error": error,
        },
    )


async def _run_pipeline_bg(run_id: str, topic: str, model: str | None = None, force: bool = False) -> None:
    """Background task: run the pipeline and record the result."""
    config = load_config()
    if model:
        config.model.name = model
    if force:
        config.output.force = True
    orchestrator = build_container(config=config)
    error: str | None = None
    cancelled = False
    try:
        async for _, _ in orchestrator.stream_topic(topic, run_id=run_id):
            pass
    except asyncio.CancelledError:
        cancelled = True
        error = "Run cancelled by user"
        raise
    except Exception as exc:
        error = str(exc)
    finally:
        if error:
            status = "cancelled" if cancelled else "failed"
            # Shield cleanup so it runs even when this task is being cancelled.
            # If shield itself is interrupted, fall back to a new independent task.
            cleanup = asyncio.ensure_future(_cancel_run_cleanup(run_id, status, error))
            with suppress(asyncio.CancelledError):
                await asyncio.shield(cleanup)


async def _generate(request: Request) -> JSONResponse:
    """POST /api/generate — queue a pipeline run in the background."""
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "invalid JSON"}, status_code=400)

    topic = body.get("topic", "").strip()
    if not topic:
        return JSONResponse({"error": "missing 'topic' field"}, status_code=400)
    model = body.get("model", "").strip() or None
    force = bool(body.get("force", False))

    run_id = await _start_run(topic, model=model, force=force)
    return JSONResponse({"run_id": run_id, "topic": topic, "status": "queued"})


async def _run_status(request: Request) -> JSONResponse:
    """GET /api/runs/{run_id} — poll the status of a pipeline run."""
    run_id = request.path_params.get("run_id", "")
    async with async_session() as session:
        result = await session.execute(select(Run).where(Run.run_id == run_id))
        run = result.scalar_one_or_none()
    if run is None:
        return JSONResponse({"error": "run not found"}, status_code=404)
    pipeline_state = _db_run_to_pipeline_state(run)
    return JSONResponse(
        {
            "run_id": run.run_id,
            "status": run.status,
            "output_path": run.output_path,
            "error": run.error,
            "pipeline_state": pipeline_state,
        }
    )


async def _models_list(request: Request) -> JSONResponse:
    """GET /api/models — list available Ollama models."""
    config = load_config()
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{config.ollama.base_url}/api/tags")
            resp.raise_for_status()
            data = resp.json()
            models = [
                {"name": m["name"], "size": m.get("size", 0)}
                for m in data.get("models", [])
                if "cloud" not in m["name"]
            ]
        from src.ollama_utils import resolve_model_name

        current_model = resolve_model_name(config)
        return JSONResponse({"models": models, "current": current_model})
    except Exception as exc:
        from src.ollama_utils import resolve_model_name

        current_model = resolve_model_name(config)
        return JSONResponse({"models": [], "current": current_model, "error": str(exc)})


async def _run_stop(request: Request) -> JSONResponse:
    """POST /api/runs/{run_id}/stop — cancel a queued or running pipeline without deleting it."""
    run_id = request.path_params.get("run_id", "")
    async with async_session() as session:
        run = (await session.execute(select(Run).where(Run.run_id == run_id))).scalar_one_or_none()
    if run is None:
        return JSONResponse({"error": "run not found"}, status_code=404)

    if run.status == "queued":
        await _cancel_run_cleanup(run_id, "cancelled", "Queued run cancelled by user")
        return JSONResponse({"stopped": run_id})

    task = _run_tasks.pop(run_id, None)
    if task and not task.done():
        task.cancel()
        # Immediately update DB and notify UI — don't wait for task's own cleanup,
        # which may be interrupted by the cancellation before it finishes.
        await _cancel_run_cleanup(run_id, "cancelled", "Run cancelled by user")
        return JSONResponse({"stopped": run_id})

    if run.status == "running":
        await _cancel_run_cleanup(run_id, "cancelled", "Run stopped manually (inactive task)")
        return JSONResponse({"stopped": run_id})

    return JSONResponse({"error": "run is not queued or active"}, status_code=400)


async def _run_delete(request: Request) -> JSONResponse:
    """DELETE /api/runs/{run_id} — cancel and remove a run from database and memory."""
    run_id = request.path_params.get("run_id", "")
    async with async_session() as session:
        run = (await session.execute(select(Run).where(Run.run_id == run_id))).scalar_one_or_none()
    if run is None:
        return JSONResponse({"error": "run not found"}, status_code=404)

    task = _run_tasks.pop(run_id, None)
    if run.status == "queued":
        EventBus().emit(
            "pipeline:complete",
            {
                "run_id": run_id,
                "output_path": None,
                "total_duration_ms": 0,
                "status": "cancelled",
                "error": "Queued run deleted by user",
            },
        )
    elif task and not task.done():
        task.cancel()
        # Notify active agents immediately before DB row is deleted
        await _mark_stuck_agents_failed(run_id, Exception("Run deleted"))
        EventBus().emit(
            "pipeline:complete",
            {
                "run_id": run_id,
                "output_path": None,
                "total_duration_ms": 0,
                "status": "cancelled",
                "error": "Run deleted by user",
            },
        )

    async with async_session() as session, session.begin():
        await session.execute(delete(Run).where(Run.run_id == run_id))
    return JSONResponse({"deleted": run_id})


async def _runs_list(request: Request) -> JSONResponse:
    """GET /api/runs — list all known runs with their current status."""
    async with async_session() as session:
        result = await session.execute(select(Run).order_by(Run.created_at.desc()))
        runs_entities = result.scalars().all()
    runs = []
    for run in runs_entities:
        pipeline_state = _db_run_to_pipeline_state(run)
        runs.append(
            {
                "run_id": run.run_id,
                "status": run.status,
                "output_path": run.output_path,
                "error": run.error,
                "pipeline_state": pipeline_state,
            }
        )
    return JSONResponse({"runs": runs})


async def _kb_list(request: Request) -> JSONResponse:
    """GET /api/kb — list all generated knowledge base files."""
    try:
        config = load_config()
        kb_dir = Path(config.output.dir).resolve()
        if not kb_dir.exists():
            return JSONResponse({"files": []})
        files: list[dict[str, Any]] = []

        # New structure: kb/{slug}/main.md + kb/{slug}/references/{feature}/
        for main_path in kb_dir.glob("*/main.md"):
            if not main_path.is_file():
                continue
            stat = main_path.stat()
            slug = main_path.parent.name
            refs_dir = main_path.parent / "references"
            features: list[dict[str, Any]] = []
            if refs_dir.exists():
                for feat_dir in sorted(refs_dir.iterdir()):
                    if feat_dir.is_dir():
                        feat_files = sorted(p.name for p in feat_dir.glob("*.md"))
                        features.append({"name": feat_dir.name, "files": feat_files})
            files.append(
                {
                    "name": f"{slug}/main.md",
                    "slug": slug,
                    "path": str(main_path),
                    "size": stat.st_size,
                    "modified": datetime.datetime.fromtimestamp(
                        stat.st_mtime, tz=datetime.UTC
                    ).isoformat(),
                    "features": features,
                }
            )

        # Legacy: flat *.md files at root level
        for file_path in kb_dir.glob("*.md"):
            if not file_path.is_file():
                continue
            stat = file_path.stat()
            files.append(
                {
                    "name": file_path.name,
                    "slug": file_path.stem,
                    "path": str(file_path),
                    "size": stat.st_size,
                    "modified": datetime.datetime.fromtimestamp(
                        stat.st_mtime, tz=datetime.UTC
                    ).isoformat(),
                    "features": [],
                }
            )

        files.sort(key=lambda f: f["modified"], reverse=True)
        return JSONResponse({"files": files})
    except Exception as exc:
        return JSONResponse({"files": [], "error": str(exc)})


async def _kb_content(request: Request) -> JSONResponse:
    """GET /api/kb/{filename} — read a KB file. Supports slug/main.md and slug/references/section.md."""
    filename = request.path_params.get("filename", "")
    if not filename:
        return JSONResponse({"error": "filename is required"}, status_code=400)
    try:
        config = load_config()
        kb_dir = Path(config.output.dir).resolve()
        file_path = (kb_dir / filename).resolve()
        if not file_path.is_relative_to(kb_dir):
            return JSONResponse({"error": "access denied"}, status_code=403)

        # If slug given without extension, resolve to slug/main.md
        if not file_path.suffix and (file_path / "main.md").exists():
            file_path = file_path / "main.md"

        if not file_path.exists() or not file_path.is_file():
            return JSONResponse({"error": "file not found"}, status_code=404)

        content = file_path.read_text(encoding="utf-8")

        # Include feature index if this is a main.md
        features: list[dict[str, Any]] = []
        if file_path.name == "main.md":
            refs_dir = file_path.parent / "references"
            if refs_dir.exists():
                for feat_dir in sorted(refs_dir.iterdir()):
                    if feat_dir.is_dir():
                        feat_files = sorted(p.name for p in feat_dir.glob("*.md"))
                        features.append({"name": feat_dir.name, "files": feat_files})

        return JSONResponse({"content": content, "features": features})
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=500)


async def _test_emit(request: Request) -> JSONResponse:
    """POST /api/test/emit — emit an event through the EventBus for UI testing."""
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "invalid JSON"}, status_code=400)
    event = body.get("event")
    data = body.get("data", {})
    if not event:
        return JSONResponse({"error": "missing 'event' field"}, status_code=400)
    EventBus().emit(event, data)
    return JSONResponse({"status": "emitted", "event": event})


@asynccontextmanager
async def _lifespan(app: Starlette) -> AsyncIterator[None]:
    from src.database.checkpointer import get_checkpointer
    from src.memory.provider import lifespan_memory_store

    global _queue_wakeup
    await init_db()
    start_bridge()
    _queue_wakeup = asyncio.Event()

    config = load_config()
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(get_checkpointer())
        await stack.enter_async_context(lifespan_memory_store(config))
        await _enqueue_existing_pending_runs()
        _start_queue_workers(config.runtime.max_concurrent_runs)
        try:
            yield
        finally:
            await _stop_queue_workers()


app = Starlette(
    lifespan=_lifespan,
    routes=[
        Route("/api/models", _models_list, methods=["GET"]),
        Route("/api/generate", _generate, methods=["POST"]),
        Route("/api/runs", _runs_list, methods=["GET"]),
        Route("/api/runs/{run_id}", _run_status, methods=["GET"]),
        Route("/api/runs/{run_id}/stop", _run_stop, methods=["POST"]),
        Route("/api/runs/{run_id}/delete", _run_delete, methods=["DELETE"]),
        Route("/api/kb", _kb_list, methods=["GET"]),
        Route("/api/kb/{filename:path}", _kb_content, methods=["GET"]),
        Route("/api/test/emit", _test_emit, methods=["POST"]),
        Mount("/", _sio_asgi),
    ],
)
