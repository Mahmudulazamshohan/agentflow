"""Memory tools — BaseTool implementations for agent memory access.

Provides save_memory and recall_memory tools that agents can invoke
during their tool-calling loop. Tools operate on the shared memory store
and automatically access the current SwarmContext for agent/run metadata.
"""

from __future__ import annotations

from langchain_core.tools import BaseTool
from loguru import logger
from pydantic import BaseModel, Field

from src.context import get_current_context
from src.memory.provider import MemoryNamespace, get_memory_store


class SaveMemoryInput(BaseModel):
    namespace: str = Field(
        default="",
        description=(
            "Dot-separated namespace path (e.g. 'topics.python'). "
            "Leave empty to use current agent namespace."
        ),
    )
    key: str = Field(description="Unique key for this memory entry")
    content: str = Field(description="The content to remember")


class RecallMemoryInput(BaseModel):
    namespace: str = Field(
        default="",
        description=(
            "Dot-separated namespace path to search. "
            "Leave empty to search current agent namespace."
        ),
    )
    query: str = Field(default="", description="Search query to find relevant memories")


def _resolve_namespace(namespace: str) -> tuple[str, ...]:
    """Resolve namespace string, falling back to current agent context."""
    if namespace:
        return tuple(namespace.split("."))
    ctx = get_current_context()
    if ctx.agent_name:
        return MemoryNamespace.for_agent(ctx.agent_name)
    return MemoryNamespace.shared()


class SaveMemoryTool(BaseTool):
    name: str = "save_memory"
    description: str = (
        "Save information to long-term memory. Persists across agent runs. "
        "Omit namespace to save under current agent."
    )
    args_schema: type[BaseModel] = SaveMemoryInput

    def _run(self, key: str, content: str, namespace: str = "") -> str:
        ctx = get_current_context()
        store = ctx.store or get_memory_store()
        ns = _resolve_namespace(namespace)
        store.put(ns, key, {"content": content, "agent": ctx.agent_name, "run_id": ctx.run_id})
        logger.debug("Memory saved: ns={} key={} agent={}", ns, key, ctx.agent_name)
        return f"Saved to memory: [{'.'.join(ns)}] {key}"

    async def _arun(self, key: str, content: str, namespace: str = "") -> str:
        ctx = get_current_context()
        store = ctx.store or get_memory_store()
        ns = _resolve_namespace(namespace)
        await store.aput(
            ns, key, {"content": content, "agent": ctx.agent_name, "run_id": ctx.run_id}
        )
        logger.debug("Memory saved (async): ns={} key={} agent={}", ns, key, ctx.agent_name)
        return f"Saved to memory: [{'.'.join(ns)}] {key}"


class RecallMemoryTool(BaseTool):
    name: str = "recall_memory"
    description: str = (
        "Search long-term memory for previously stored information. "
        "Omit namespace to search current agent memories."
    )
    args_schema: type[BaseModel] = RecallMemoryInput

    def _run(self, query: str = "", namespace: str = "") -> str:
        ctx = get_current_context()
        store = ctx.store or get_memory_store()
        ns = _resolve_namespace(namespace)
        q = query.strip()
        results = store.search(ns, query=q if q else None, limit=5)
        if not results:
            return "No memories found."
        matched: list[str] = []
        for item in results:
            content = item.value.get("content", "")
            matched.append(f"[{item.key}] {content}")
        return "\n---\n".join(matched)

    async def _arun(self, query: str = "", namespace: str = "") -> str:
        ctx = get_current_context()
        store = ctx.store or get_memory_store()
        ns = _resolve_namespace(namespace)
        q = query.strip()
        results = await store.asearch(ns, query=q if q else None, limit=5)
        if not results:
            return "No memories found."
        matched: list[str] = []
        for item in results:
            content = item.value.get("content", "")
            matched.append(f"[{item.key}] {content}")
        return "\n---\n".join(matched)


def create_memory_tools() -> list[BaseTool]:
    """Create and return memory tools for agent registration."""
    return [SaveMemoryTool(), RecallMemoryTool()]
