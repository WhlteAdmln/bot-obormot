# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Fit message history into the available LLM context window."""

import logging
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from bot_obormot.common.llm_messages import ChatMessage
from bot_obormot.errors import LLMContextTooSmallError, LLMInvalidHistoryError
from bot_obormot.services.llm.constants import (
    CONTEXT_SAFETY_MARGIN,
    COUNTING_MODE_ESTIMATE,
    ESTIMATE_CONTEXT_SAFETY_FACTOR,
    IMAGE_TOKEN_RESERVE,
    ROLE_ASSISTANT,
    ROLE_USER,
)
from bot_obormot.settings import Settings

logger = logging.getLogger(__name__)

# The system prompt and the current user message are always kept.
_PINNED_MESSAGES = 2


@dataclass(frozen=True, slots=True)
class ContextFit:
    """Messages that fit into the model context and how they were fitted.

    Without a known context size the messages hold no history, and neither
    the size nor the prompt tokens are known.
    """

    messages: list[ChatMessage]
    prompt_tokens: int | None
    dropped_history_messages: int
    context_size: int | None


class FittingClient(Protocol):
    """Minimal client interface required for fitting message history."""

    @property
    def settings(self) -> Settings:
        """Return the client settings."""
        ...

    async def get_context_size(self) -> int | None:
        """Returns the context window size of the model, or None when unknown."""

    def normalize_messages(
        self,
        messages: Sequence[object],
    ) -> list[ChatMessage]:
        """Normalize messages for the LLM API."""
        ...

    @staticmethod
    def count_images(messages: Sequence[Mapping[str, object]]) -> int:
        """Count image parts in normalized messages."""
        ...

    async def count_tokens(self, messages: list[ChatMessage], mode: str) -> int:
        """Counts the prompt tokens of the messages in the counting mode."""

    async def get_token_counting_mode(self) -> str:
        """Returns the selected token counting mode."""


def _from_first_user_message(history: list[ChatMessage]) -> list[ChatMessage]:
    """Return the history without the messages before the first user message."""
    for index, message in enumerate(history):
        if message.get("role") == ROLE_USER:
            return history[index:]
    return []


def _exchange_starts(history: list[ChatMessage]) -> tuple[list[int], bool]:
    """Return the history offsets where kept suffixes may start.

    Offset ``k`` keeps ``history[k:]``; each step drops one user message and
    the assistant reply after it. The flag is true when the history ends the
    sequence early because a dropped exchange would not start with a user message.
    """
    starts = [0]
    index = 0
    while index < len(history):
        if history[index].get("role") != ROLE_USER:
            return starts, True
        index += 1
        if index < len(history) and history[index].get("role") == ROLE_ASSISTANT:
            index += 1
        starts.append(index)
    return starts, False


@dataclass(frozen=True, slots=True)
class _Budget:
    """Token budget of the request apart from the image reserve."""

    context_size: int
    max_tokens: int
    safety_margin: int

    def available(self, image_count: int) -> int:
        """Return the prompt tokens available for messages with the images."""
        reserved = self.max_tokens + self.safety_margin
        return self.context_size - reserved - IMAGE_TOKEN_RESERVE * image_count


@dataclass(frozen=True, slots=True)
class _Candidates:
    """Requests that keep a shorter suffix of the history at each step."""

    client: FittingClient
    budget: _Budget
    mode: str
    messages: list[ChatMessage]
    starts: list[int]
    history_length: int

    async def fit(self, step: int) -> ContextFit | None:
        """Return the fit of the request after ``step`` dropped exchanges."""
        candidate = [
            self.messages[0],
            *self.messages[1:-1][self.starts[step] :],
            self.messages[-1],
        ]
        available_tokens = self.budget.available(self.client.count_images(candidate))
        if available_tokens <= 0:
            logger.debug("Context overflow: %s dropped exchanges leave no budget", step)
            return None
        token_count = await self.client.count_tokens(candidate, self.mode)
        if token_count > available_tokens:
            logger.debug("Context overflow: %s dropped exchanges do not fit", step)
            return None
        kept_history = len(candidate) - _PINNED_MESSAGES
        return ContextFit(
            messages=candidate,
            prompt_tokens=token_count,
            dropped_history_messages=self.history_length - kept_history,
            context_size=self.budget.context_size,
        )

    async def first_fit(self) -> ContextFit | None:
        """Return the fit with the fewest dropped exchanges, if any step fits.

        The full history is tried first; otherwise the steps are bisected.
        """
        fit = await self.fit(0)
        if fit is not None:
            return fit
        # Invariant: step ``low`` does not fit; step ``high`` fits or is past
        # the last step, and ``fit`` holds the fit of step ``high``.
        low, high = 0, len(self.starts)
        while high - low > 1:
            middle = (low + high) // 2
            candidate_fit = await self.fit(middle)
            if candidate_fit is None:
                low = middle
            else:
                high, fit = middle, candidate_fit
        return fit


def _log_fit(
    fit: ContextFit, client: FittingClient, budget: _Budget, mode: str
) -> None:
    """Log the token budget of the fitted request."""
    image_count = client.count_images(fit.messages)
    logger.info(
        (
            "Context fit: prompt_tokens=%s, input_budget=%s, "
            "context_window=%s, output_reserve=%s, safety_margin=%s, "
            "images=%s, image_reserve=%s, history_messages=%s, counting_mode=%s"
        ),
        fit.prompt_tokens,
        budget.available(image_count),
        budget.context_size,
        budget.max_tokens,
        budget.safety_margin,
        image_count,
        IMAGE_TOKEN_RESERVE * image_count,
        len(fit.messages) - _PINNED_MESSAGES,
        mode,
    )


async def fit_messages_to_context(
    client: FittingClient,
    system_prompt: str,
    history: list[ChatMessage],
    user_message: object,
) -> ContextFit:
    """Fit the largest possible history into the model context.

    The context size and the counting mode are read once per call, so a
    server that changes them is followed from the next answer on. The number
    of dropped exchanges is found by bisection, so the prompt is counted about
    ``log2(exchanges)`` times instead of once per exchange. Without a known
    context size the request keeps only the system prompt and the current
    message.
    """
    context_size = await client.get_context_size()
    system_message = {"role": "system", "content": system_prompt}
    current_message = {"role": "user", "content": user_message}
    if context_size is None:
        return ContextFit(
            messages=client.normalize_messages([system_message, current_message]),
            prompt_tokens=None,
            dropped_history_messages=len(history),
            context_size=None,
        )
    counting_mode = await client.get_token_counting_mode()
    safety_margin = CONTEXT_SAFETY_MARGIN
    if counting_mode == COUNTING_MODE_ESTIMATE:
        safety_margin += math.ceil(context_size * ESTIMATE_CONTEXT_SAFETY_FACTOR)
    budget = _Budget(context_size, client.settings.LLM_MAX_TOKENS, safety_margin)

    messages = client.normalize_messages(
        [system_message, *_from_first_user_message(history), current_message]
    )

    if budget.available(client.count_images([messages[0], messages[-1]])) <= 0:
        msg = "Not enough context space for the request."
        raise LLMContextTooSmallError(msg)

    starts, invalid_tail = _exchange_starts(messages[1:-1])
    fit = await _Candidates(
        client, budget, counting_mode, messages, starts, len(history)
    ).first_fit()
    if fit is None:
        if invalid_tail:
            msg = "Invalid history: expected a user message"
            raise LLMInvalidHistoryError(msg)
        # Only the system prompt and current user message remain;
        # even these do not fit into the available context.
        msg = "Message is too large for the model context."
        raise LLMContextTooSmallError(msg)

    _log_fit(fit, client, budget, counting_mode)
    return fit
