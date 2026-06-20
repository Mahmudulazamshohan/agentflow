"""Agent ABC — template method pattern using LCEL chains with BaseChatModel."""

from __future__ import annotations

import abc
import asyncio
import re
import time
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from loguru import logger

from src.context import SwarmContext, reset_context, set_current_context
from src.memory.provider import get_memory_store
from src.server.event_bus import EventBus
from src.server.events import (
    AgentCompleteEvent,
    AgentErrorEvent,
    AgentStartEvent,
    AgentThinkingEvent,
)
from src.tools.cache import cache_get, cache_set, is_cacheable

if TYPE_CHECKING:
    from src.config import AgentConfig, SwarmConfig

# Hard cap on a single tool result fed back into the model, protecting the
# context window of smaller local models from oversized fetch/batch outputs.
_MAX_TOOL_RESULT_CHARS = 16000
_MAX_LOG_TOPIC_CHARS = 64
_MAX_LOG_MODEL_CHARS = 40


def _slugify_log_component(value: object, *, max_chars: int) -> str:
    """Return a compact filesystem-safe component for human-readable log folders."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", str(value).strip().lower()).strip("-")
    return (slug or "unknown")[:max_chars].rstrip("-") or "unknown"


def _build_run_log_dir_name(
    *,
    run_id: str,
    topic: object,
    model_name: object,
    now: datetime | None = None,
) -> str:
    timestamp = (now or datetime.now().astimezone()).strftime("%Y-%m-%d_%H%M")
    topic_slug = _slugify_log_component(topic, max_chars=_MAX_LOG_TOPIC_CHARS)
    model_slug = _slugify_log_component(model_name, max_chars=_MAX_LOG_MODEL_CHARS)
    return f"{timestamp}_{topic_slug}_{model_slug}_{run_id}"


class AgentContext(dict[str, Any]):
    """Typed dict passed to every agent run."""


class AgentOutput(dict[str, Any]):
    """Typed dict returned from every agent run."""


class Agent(abc.ABC):
    """Base agent. Template method: run() = build_chain → get_chain_inputs → ainvoke → process_output."""  # noqa: E501

    name: str = "agent"
    MAX_TOOL_ITERATIONS: int = 10

    def __init__(
        self,
        llm: BaseChatModel,
        config: SwarmConfig,
        skill_guidance: str = "",
        tools: list[BaseTool] | None = None,
    ) -> None:
        self._llm = llm
        self._config = config
        self._skill_guidance = skill_guidance
        self._tools: list[BaseTool] = tools or []
        self._agent_cfg: AgentConfig = config.agents.get(self.name)
        self._max_tool_iterations: int = self._agent_cfg.max_tool_iterations

        # Check if thinking mode is enabled on the LLM
        self.thinking_enabled = False
        if config.provider == "ollama":
            self.thinking_enabled = getattr(self._llm, "reasoning", False)

    # ── hooks subclasses override ──────────────────────────────────────────

    @abc.abstractmethod
    def build_chain(self) -> Runnable[dict[str, Any], Any]:
        """Build the LCEL chain (e.g. prompt | llm | parser)."""

    @abc.abstractmethod
    def get_chain_inputs(self, context: AgentContext) -> dict[str, Any]:
        """Extract the dict of inputs to pass to the chain."""

    @abc.abstractmethod
    def process_output(self, output: Any, context: AgentContext) -> AgentOutput:  # noqa: ANN401
        """Wrap raw chain output in AgentOutput."""

    def build_system_message(self) -> str:
        """Build system message; subclasses may call super() and append."""
        base = f"You are the {self.name} agent in a knowledge-base generation swarm."
        if self._agent_cfg.system_prompt_append:
            base += f"\n\n{self._agent_cfg.system_prompt_append}"
        if self._skill_guidance:
            base += f"\n\n{self._skill_guidance}"
        return base

    def validate_output(self, output: AgentOutput) -> None:  # noqa: B027
        """Optionally validate output. Raise ValueError if invalid."""

    # ── template method ────────────────────────────────────────────────────

    def _build_prompt_chain(self) -> Runnable[dict[str, Any], Any]:
        """Build just the prompt portion of the chain (without parser).

        Subclasses that override build_chain() with prompt | llm | parser
        should also override this to return prompt | llm if they need
        custom streaming. Default implementation returns the full chain.
        """
        return self.build_chain()

    def _get_tools_by_name(self) -> dict[str, BaseTool]:
        """Map tool name → tool instance for quick lookup."""
        return {t.name: t for t in self._tools}

    async def _execute_tool(self, tool_call: dict[str, Any]) -> ToolMessage:
        """Execute a single tool call and return a ToolMessage.

        Idempotent tool results are served from a TTL cache to deduplicate
        repeated calls (e.g. the same search query or URL across loop iterations).
        Oversized results are truncated to protect the model's context window.
        """
        tools_map = self._get_tools_by_name()
        tool_name = tool_call["name"]
        tool_args = tool_call.get("args", {})
        tool_id = tool_call.get("id", "")

        if tool_name not in tools_map:
            return ToolMessage(
                content=f"Error: Tool '{tool_name}' not found.",
                tool_call_id=tool_id,
            )

        cacheable = is_cacheable(tool_name)
        if cacheable:
            cached = cache_get(tool_name, tool_args)
            if cached is not None:
                logger.info("[{}] tool '{}' served from cache", self.name, tool_name)
                return ToolMessage(content=cached, tool_call_id=tool_id)

        tool_instance = tools_map[tool_name]
        logger.info("[{}] executing tool '{}' args={}", self.name, tool_name, tool_args)
        try:
            result = await tool_instance.ainvoke(tool_args)
            result_str = str(result)
            if len(result_str) > _MAX_TOOL_RESULT_CHARS:
                result_str = (
                    result_str[:_MAX_TOOL_RESULT_CHARS]
                    + f"\n\n[...truncated at {_MAX_TOOL_RESULT_CHARS} chars...]"
                )
            if cacheable and not result_str.lstrip().lower().startswith("error"):
                cache_set(tool_name, tool_args, result_str)
            return ToolMessage(content=result_str, tool_call_id=tool_id)
        except Exception as exc:
            logger.warning("[{}] tool '{}' failed: {}", self.name, tool_name, exc)
            return ToolMessage(
                content=f"Error executing tool '{tool_name}': {exc}",
                tool_call_id=tool_id,
            )

    async def _run_with_tools(self, context: AgentContext) -> str:
        """Run agent with tool-calling loop. Returns final text content."""
        bus = EventBus()
        run_id = str(context.get("run_id", ""))
        inputs = self.get_chain_inputs(context)

        # Set runtime context for tools
        swarm_ctx = SwarmContext(
            run_id=run_id,
            topic=str(context.get("topic", "")),
            agent_name=self.name,
            user_id=str(context.get("user_id", "")),
            store=get_memory_store(),
            metadata=dict(context),
        )
        token = set_current_context(swarm_ctx)

        try:
            # Build messages
            messages: list[Any] = [
                SystemMessage(content=self.build_system_message()),
                HumanMessage(content=inputs.get("prompt_text", "")),
            ]

            # Bind tools to LLM
            llm_with_tools = self._llm.bind_tools(self._tools)

            for iteration in range(self._max_tool_iterations):
                logger.debug("[{}] tool loop iteration {}", self.name, iteration + 1)

                response: AIMessage | None = None
                in_reasoning = False
                async for chunk in llm_with_tools.astream(messages):
                    response = chunk if response is None else response + chunk

                    # Emit thinking/reasoning if available
                    reasoning = chunk.additional_kwargs.get("reasoning_content", "")
                    if reasoning:
                        if not in_reasoning:
                            in_reasoning = True
                            bus.emit(
                                "agent:thinking",
                                AgentThinkingEvent(
                                    run_id=run_id,
                                    agent_name=self.name,
                                    content="<think>",
                                ),
                            )
                        bus.emit(
                            "agent:thinking",
                            AgentThinkingEvent(
                                run_id=run_id,
                                agent_name=self.name,
                                content=reasoning,
                            ),
                        )

                    # Emit text content if available
                    content = str(chunk.content) if chunk.content else ""
                    if content:
                        if in_reasoning:
                            in_reasoning = False
                            bus.emit(
                                "agent:thinking",
                                AgentThinkingEvent(
                                    run_id=run_id,
                                    agent_name=self.name,
                                    content="</think>",
                                ),
                            )
                        bus.emit(
                            "agent:thinking",
                            AgentThinkingEvent(
                                run_id=run_id,
                                agent_name=self.name,
                                content=content,
                            ),
                        )
                if in_reasoning:
                    bus.emit(
                        "agent:thinking",
                        AgentThinkingEvent(
                            run_id=run_id,
                            agent_name=self.name,
                            content="</think>",
                        ),
                    )

                if response is None:
                    response = AIMessage(content="")

                # Check if there are tool calls
                if not response.tool_calls:
                    return str(response.content) if response.content else ""

                # Execute tool calls in parallel
                messages.append(response)
                for tool_call in response.tool_calls:
                    bus.emit(
                        "agent:thinking",
                        AgentThinkingEvent(
                            run_id=run_id,
                            agent_name=self.name,
                            content=f"[Tool Call] {tool_call['name']}({tool_call.get('args', {})})",
                        ),
                    )
                tool_msgs = await asyncio.gather(
                    *[self._execute_tool(cast(dict[str, Any], tc)) for tc in response.tool_calls]
                )
                for tool_msg in tool_msgs:
                    messages.append(tool_msg)
                    bus.emit(
                        "agent:thinking",
                        AgentThinkingEvent(
                            run_id=run_id,
                            agent_name=self.name,
                            content=f"[Tool Result] {tool_msg.content[:200]}",
                        ),
                    )

            # Max iterations reached — do final call without tools
            logger.warning("[{}] max tool iterations reached, forcing final response", self.name)
            final_response = None
            async for chunk in self._llm.astream(messages):
                final_response = chunk if final_response is None else final_response + chunk

                content = str(chunk.content) if chunk.content else ""
                if content:
                    bus.emit(
                        "agent:thinking",
                        AgentThinkingEvent(
                            run_id=run_id,
                            agent_name=self.name,
                            content=content,
                        ),
                    )
            final_content = (
                str(final_response.content) if final_response and final_response.content else ""
            )
            return final_content
        finally:
            reset_context(token)

    async def run(self, context: AgentContext) -> AgentOutput:
        bus = EventBus()
        run_id = str(context.get("run_id", ""))
        inputs = self.get_chain_inputs(context)
        logger.info("[{}] invoking chain inputs_keys={}", self.name, list(inputs.keys()))

        bus.emit(
            "agent:start",
            AgentStartEvent(
                run_id=run_id,
                agent_name=self.name,
                model_name=self._config.model.name,
                prompt_text=inputs.get("prompt_text", ""),
                tools=[t.name for t in self._tools],
                thinking_enabled=self.thinking_enabled,
            ),
        )

        t0 = time.monotonic()
        try:
            if self._tools:
                raw: Any = await self._run_with_tools(context)
            else:
                prompt_llm_chain = self._build_prompt_chain()

                # Resolve prompt → messages so we can stream from the LLM directly.
                # This avoids TextAccessor issues from chain.astream() and doubles
                # as a single LLM call (stream for UI + accumulate for result).
                steps = list(getattr(prompt_llm_chain, "steps", [prompt_llm_chain]))
                prompt_step = steps[0] if steps else None
                parser_steps = steps[1:] if len(steps) > 1 else []

                messages = None
                if prompt_step is not None and hasattr(prompt_step, "invoke"):
                    try:
                        prompt_value = prompt_step.invoke(inputs)
                        messages = (
                            prompt_value.to_messages()
                            if hasattr(prompt_value, "to_messages")
                            else None
                        )
                    except Exception:
                        pass

                if messages is not None:
                    # Single LLM stream: emit thinking events AND accumulate content
                    content_parts: list[str] = []
                    reasoning_parts: list[str] = []
                    in_reasoning = False
                    async for chunk in self._llm.astream(messages):
                        reasoning = chunk.additional_kwargs.get("reasoning_content", "")
                        if reasoning:
                            if not in_reasoning:
                                in_reasoning = True
                                bus.emit(
                                    "agent:thinking",
                                    AgentThinkingEvent(
                                        run_id=run_id,
                                        agent_name=self.name,
                                        content="<think>",
                                    ),
                                )
                            reasoning_parts.append(reasoning)
                            bus.emit(
                                "agent:thinking",
                                AgentThinkingEvent(
                                    run_id=run_id,
                                    agent_name=self.name,
                                    content=reasoning,
                                ),
                            )
                        content = str(chunk.content) if chunk.content else ""
                        if content:
                            if in_reasoning:
                                in_reasoning = False
                                bus.emit(
                                    "agent:thinking",
                                    AgentThinkingEvent(
                                        run_id=run_id,
                                        agent_name=self.name,
                                        content="</think>",
                                    ),
                                )
                            content_parts.append(content)
                            bus.emit(
                                "agent:thinking",
                                AgentThinkingEvent(
                                    run_id=run_id,
                                    agent_name=self.name,
                                    content=content,
                                ),
                            )
                    if in_reasoning:
                        bus.emit(
                            "agent:thinking",
                            AgentThinkingEvent(
                                run_id=run_id,
                                agent_name=self.name,
                                content="</think>",
                            ),
                        )

                    if reasoning_parts:
                        accumulated = (
                            "<think>"
                            + "".join(reasoning_parts)
                            + "</think>\n"
                            + "".join(content_parts)
                        )
                    else:
                        accumulated = "".join(content_parts)

                    # Run any parser steps (e.g. StrOutputParser, JsonOutputParser)
                    # without another LLM call
                    if parser_steps and accumulated:
                        try:
                            parsed = accumulated
                            for ps in parser_steps:
                                parsed = ps.invoke(parsed)
                            raw = parsed
                        except Exception:
                            raw = accumulated
                    else:
                        raw = accumulated or None
                else:
                    # Fallback: can't extract messages — use ainvoke on prompt_llm_chain
                    logger.warning(
                        "[{}] could not extract messages, using prompt_llm_chain.ainvoke", self.name
                    )
                    msg = await prompt_llm_chain.ainvoke(inputs)
                    if hasattr(msg, "content"):
                        raw = (
                            str(msg.content).strip()
                            or str(msg.additional_kwargs.get("reasoning_content", "")).strip()
                        )
                    else:
                        raw = str(msg) if msg is not None else None
        except Exception as exc:
            bus.emit(
                "agent:error",
                AgentErrorEvent(
                    run_id=run_id,
                    agent_name=self.name,
                    error_message=str(exc),
                    error_type=type(exc).__name__,
                ),
            )
            raise

        duration_ms = (time.monotonic() - t0) * 1000
        logger.debug("[{}] chain completed output_type={}", self.name, type(raw).__name__)

        # Log prompt and response to logs folder
        prompt_text = inputs.get("prompt_text", "")
        response_text = str(raw) if raw is not None else ""
        self._log_prompt_and_response(context, prompt_text, response_text)

        try:
            agent_output = self.process_output(raw, context)
            self.validate_output(agent_output)
        except Exception as exc:
            logger.opt(exception=True).error(
                "[{}] process_output failed — raw_output type={}, value={!r}",
                self.name,
                type(raw).__name__,
                raw,
            )
            bus.emit(
                "agent:error",
                AgentErrorEvent(
                    run_id=run_id,
                    agent_name=self.name,
                    error_message=f"{exc} | raw_output={raw!r}",
                    error_type=type(exc).__name__,
                ),
            )
            raise

        bus.emit(
            "agent:complete",
            AgentCompleteEvent(
                run_id=run_id,
                agent_name=self.name,
                output_summary=str(raw) if self.name == "critic" else str(raw)[:2000],
                duration_ms=duration_ms,
            ),
        )

        return agent_output

    def _resolve_log_dir(self, context: AgentContext) -> Path:
        run_id = str(context.get("run_id", "")).strip()
        logs_root = Path("logs")
        fallback_dir = logs_root / run_id

        if not run_id:
            return fallback_dir

        try:
            existing = sorted(path for path in logs_root.glob(f"*_{run_id}") if path.is_dir())
            if existing:
                return existing[0]
        except Exception:
            return fallback_dir

        log_dir_name = _build_run_log_dir_name(
            run_id=run_id,
            topic=context.get("topic", "run"),
            model_name=getattr(self._config.model, "name", "model"),
        )
        log_dir = logs_root / log_dir_name

        # Keep old log lookups working for operators used to logs/{run_id}.
        with suppress(Exception):
            logs_root.mkdir(parents=True, exist_ok=True)
            if not fallback_dir.exists():
                fallback_dir.symlink_to(log_dir.name, target_is_directory=True)

        return log_dir

    def _log_prompt_and_response(
        self,
        context: AgentContext,
        prompt_text: str,
        response_text: str,
    ) -> None:
        run_id = str(context.get("run_id", "")).strip()
        if not run_id:
            return
        try:
            log_dir = self._resolve_log_dir(context)
            log_dir.mkdir(parents=True, exist_ok=True)

            base_prompt = f"{self.name}_prompt.txt"
            base_response = f"{self.name}_response.txt"

            prompt_path = log_dir / base_prompt
            response_path = log_dir / base_response

            counter = 1
            while prompt_path.exists() or response_path.exists():
                counter += 1
                prompt_path = log_dir / f"{self.name}_prompt_{counter}.txt"
                response_path = log_dir / f"{self.name}_response_{counter}.txt"

            prompt_path.write_text(prompt_text, encoding="utf-8")
            response_path.write_text(response_text, encoding="utf-8")
            logger.info("[{}] Wrote logs to {}", self.name, log_dir)
        except Exception as exc:
            logger.warning("[{}] Failed to write logs: {}", self.name, exc)
