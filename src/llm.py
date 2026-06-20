"""LLM factory — returns BaseChatModel for the configured provider."""

from __future__ import annotations

from typing import TYPE_CHECKING

from langchain_core.language_models.chat_models import BaseChatModel

if TYPE_CHECKING:
    from src.config import AgentConfig, SwarmConfig


def get_llm(
    config: SwarmConfig,
    *,
    agent_overrides: AgentConfig | None = None,
) -> BaseChatModel:
    """Return a configured BaseChatModel for the given provider.

    Per-agent temperature/num_predict overrides take precedence over global model config.
    When config.model.max_retries > 0, wraps the model with LangChain's built-in retry.
    """
    temperature = (
        agent_overrides.temperature
        if agent_overrides and agent_overrides.temperature is not None
        else config.model.temperature
    )
    num_predict = (
        agent_overrides.num_predict
        if agent_overrides and agent_overrides.num_predict is not None
        else config.model.num_predict
    )

    llm: BaseChatModel

    if config.provider == "ollama":
        from langchain_ollama import ChatOllama

        from src.ollama_utils import ollama_check_reasoning_support

        # Per-agent reasoning override: None → True (global default), False → disabled
        use_reasoning = (
            agent_overrides.reasoning
            if agent_overrides and agent_overrides.reasoning is not None
            else True
        )
        if use_reasoning:
            supports_reasoning = ollama_check_reasoning_support(
                config.ollama.base_url, config.model.name
            )
            if not supports_reasoning:
                use_reasoning = False

        llm = ChatOllama(
            model=config.model.name,
            base_url=config.ollama.base_url,
            temperature=temperature,
            num_predict=num_predict,
            num_ctx=config.model.num_ctx,
            keep_alive=config.ollama.keep_alive,
            num_thread=config.ollama.num_thread,
            num_gpu=config.ollama.num_gpu,
            client_kwargs={"timeout": config.ollama.request_timeout},
            reasoning=use_reasoning,
        )
    elif config.provider == "openai":
        from langchain_openai import ChatOpenAI

        api_base = config.openai.base_url
        llm = ChatOpenAI(
            model=config.model.name,
            api_key=config.openai.api_key or "sk-placeholder",  # type: ignore[arg-type]
            base_url=api_base if api_base != "https://api.openai.com/v1" else None,
            temperature=temperature,
        )
    else:
        raise ValueError(f"Unknown provider: {config.provider!r}. Supported: ollama, openai")

    if config.model.max_retries > 0:
        return llm.with_retry(stop_after_attempt=config.model.max_retries)  # type: ignore[return-value]

    return llm
