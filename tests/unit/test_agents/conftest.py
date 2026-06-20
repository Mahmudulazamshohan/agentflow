"""Shared fixtures for agent unit tests."""

from __future__ import annotations

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.runnables import RunnableLambda

from src.config import SwarmConfig


@pytest.fixture()
def cfg() -> SwarmConfig:
    return SwarmConfig()


class FakeStructuredChatModel(FakeListChatModel):
    """FakeListChatModel that supports with_structured_output via JsonOutputParser."""

    def with_structured_output(self, schema: type, **kwargs: object) -> object:  # type: ignore[override]
        parser = JsonOutputParser()
        return self | parser | RunnableLambda(lambda x: schema.model_validate(x))


@pytest.fixture()
def make_llm():  # type: ignore[no-untyped-def]
    """Factory: make_llm(responses) → FakeListChatModel."""

    def _factory(responses: list[str]) -> FakeListChatModel:
        return FakeListChatModel(responses=responses)

    return _factory


@pytest.fixture()
def make_structured_llm():  # type: ignore[no-untyped-def]
    """Factory: make_structured_llm(responses) → FakeStructuredChatModel."""

    def _factory(responses: list[str]) -> FakeStructuredChatModel:
        return FakeStructuredChatModel(responses=responses)

    return _factory
