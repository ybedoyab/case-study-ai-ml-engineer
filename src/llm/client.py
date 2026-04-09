"""
Single point of Anthropic API access.
All Claude calls in this project go through LLMClient — never import
`anthropic` anywhere else. Retry logic is handled here via tenacity.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Type, TypeVar

import anthropic
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from pydantic import BaseModel

from src.config import ANTHROPIC_API_KEY, MODEL
from src.utils.logger import get_logger

if TYPE_CHECKING:
    pass

logger = get_logger(__name__)
T = TypeVar("T", bound=BaseModel)


class LLMClient:
    """Thin Anthropic wrapper: retries, structured output, single config point."""

    def __init__(
        self,
        api_key: str = ANTHROPIC_API_KEY,
        model: str = MODEL,
    ) -> None:
        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = model

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    def complete(self, system: str, user: str, max_tokens: int = 2048) -> str:
        """Plain text completion with automatic retry."""
        response = self._client.messages.create(
            model=self._model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return response.content[0].text

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    def complete_structured(
        self,
        system: str,
        user: str,
        response_model: Type[T],
        max_tokens: int = 2048,
    ) -> T:
        """
        Structured output via tool use.
        Claude is forced to call the 'respond' tool, guaranteeing a valid JSON
        payload that is then validated by the Pydantic response_model.
        """
        schema = response_model.model_json_schema()
        tool_def = {
            "name": "respond",
            "description": "Submit your structured response using this tool.",
            "input_schema": schema,
        }

        response = self._client.messages.create(
            model=self._model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
            tools=[tool_def],
            tool_choice={"type": "tool", "name": "respond"},
        )

        for block in response.content:
            if (
                hasattr(block, "type")
                and block.type == "tool_use"
                and block.name == "respond"
            ):
                logger.debug("Structured response received for %s", response_model.__name__)
                return response_model.model_validate(block.input)

        raise ValueError(
            f"Claude did not return a structured tool response for {response_model.__name__}"
        )
