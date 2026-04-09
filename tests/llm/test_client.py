"""
Tests for src/llm/client.py

LLMClient wraps the Anthropic SDK — all Anthropic calls are mocked here.
Tests verify: argument passing, structured output extraction, retry behaviour.
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch, call

import pytest
from pydantic import BaseModel

from src.llm.client import LLMClient


# ---------------------------------------------------------------------------
# A minimal Pydantic model used in structured output tests
# ---------------------------------------------------------------------------

class _SimpleResponse(BaseModel):
    answer: str
    confidence: int


def _make_text_response(text: str) -> MagicMock:
    """Build a minimal fake Anthropic messages.create() response."""
    block = MagicMock()
    block.text = text
    response = MagicMock()
    response.content = [block]
    return response


def _make_tool_response(data: dict) -> MagicMock:
    """Build a fake Anthropic tool-use response."""
    block = MagicMock()
    block.type = "tool_use"
    block.name = "respond"
    block.input = data
    response = MagicMock()
    response.content = [block]
    return response


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestComplete:
    def test_returns_text_from_response(self):
        with patch("anthropic.Anthropic") as mock_anthropic_cls:
            client_instance = MagicMock()
            mock_anthropic_cls.return_value = client_instance
            client_instance.messages.create.return_value = _make_text_response("hello")

            llm = LLMClient(api_key="test-key", model="claude-test")
            result = llm.complete(system="sys", user="usr")

        assert result == "hello"

    def test_passes_correct_arguments(self):
        with patch("anthropic.Anthropic") as mock_anthropic_cls:
            client_instance = MagicMock()
            mock_anthropic_cls.return_value = client_instance
            client_instance.messages.create.return_value = _make_text_response("ok")

            llm = LLMClient(api_key="test-key", model="claude-test")
            llm.complete(system="my-system", user="my-user", max_tokens=512)

        _, kwargs = client_instance.messages.create.call_args
        assert kwargs["system"] == "my-system"
        assert kwargs["max_tokens"] == 512
        assert kwargs["messages"][0]["content"] == "my-user"

    def test_retries_on_exception(self):
        """complete() should retry up to 3 times before re-raising."""
        with patch("anthropic.Anthropic") as mock_anthropic_cls:
            client_instance = MagicMock()
            mock_anthropic_cls.return_value = client_instance
            # Fail twice, succeed on third attempt
            client_instance.messages.create.side_effect = [
                Exception("transient"),
                Exception("transient"),
                _make_text_response("recovered"),
            ]

            llm = LLMClient(api_key="test-key", model="claude-test")
            result = llm.complete(system="s", user="u")

        assert result == "recovered"
        assert client_instance.messages.create.call_count == 3

    def test_raises_after_max_retries_exceeded(self):
        with patch("anthropic.Anthropic") as mock_anthropic_cls:
            client_instance = MagicMock()
            mock_anthropic_cls.return_value = client_instance
            client_instance.messages.create.side_effect = Exception("always fails")

            llm = LLMClient(api_key="test-key", model="claude-test")
            with pytest.raises(Exception, match="always fails"):
                llm.complete(system="s", user="u")

        assert client_instance.messages.create.call_count == 3


class TestCompleteStructured:
    def test_returns_validated_pydantic_model(self):
        with patch("anthropic.Anthropic") as mock_anthropic_cls:
            client_instance = MagicMock()
            mock_anthropic_cls.return_value = client_instance
            client_instance.messages.create.return_value = _make_tool_response(
                {"answer": "yes", "confidence": 9}
            )

            llm = LLMClient(api_key="test-key", model="claude-test")
            result = llm.complete_structured(
                system="s", user="u", response_model=_SimpleResponse
            )

        assert isinstance(result, _SimpleResponse)
        assert result.answer == "yes"
        assert result.confidence == 9

    def test_raises_if_no_tool_response(self):
        with patch("anthropic.Anthropic") as mock_anthropic_cls:
            client_instance = MagicMock()
            mock_anthropic_cls.return_value = client_instance
            # Response has a text block, not a tool_use block
            client_instance.messages.create.return_value = _make_text_response(
                "I don't want to use the tool"
            )

            llm = LLMClient(api_key="test-key", model="claude-test")
            with pytest.raises(ValueError, match="_SimpleResponse"):
                llm.complete_structured(
                    system="s", user="u", response_model=_SimpleResponse
                )

    def test_passes_tool_choice_force(self):
        """Claude must be forced to call the tool (tool_choice type=tool)."""
        with patch("anthropic.Anthropic") as mock_anthropic_cls:
            client_instance = MagicMock()
            mock_anthropic_cls.return_value = client_instance
            client_instance.messages.create.return_value = _make_tool_response(
                {"answer": "x", "confidence": 1}
            )

            llm = LLMClient(api_key="test-key", model="claude-test")
            llm.complete_structured(system="s", user="u", response_model=_SimpleResponse)

        _, kwargs = client_instance.messages.create.call_args
        assert kwargs["tool_choice"]["type"] == "tool"
        assert kwargs["tool_choice"]["name"] == "respond"
