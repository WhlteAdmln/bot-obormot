# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Chat pipeline: context fitting, LLM streaming and saving the exchange."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from bot_obormot.errors import LLMEmptyResponseError

if TYPE_CHECKING:
    from collections.abc import Callable

    from bot_obormot.services.chat.stopping import GenerationStop
    from bot_obormot.services.database import Database
    from bot_obormot.services.llm.client import LLMClient

logger = logging.getLogger("bot_obormot.services.chat.pipeline")


@dataclass(frozen=True, slots=True)
class ChatInput:
    """The current user message and its Telegram metadata."""

    user_id: int
    user_content: str
    saved_user_text: str
    message_date: datetime
    media: list[bytes] | None = None


@dataclass(frozen=True, slots=True)
class ChatPipelineDependencies:
    """Holds the shared services required by chat processing."""

    llm_client: LLMClient
    database: Database


@dataclass(frozen=True, slots=True)
class Generation:
    """How the caller follows and ends one answer while the model writes it.

    ``on_update`` receives the accumulated text after every streamed part,
    ``on_reasoning`` the accumulated reasoning of the model after every
    reasoning part, and a press of ``stop`` ends the stream with the text
    generated so far.
    """

    stop: GenerationStop
    on_update: Callable[[str], None] | None = None
    on_reasoning: Callable[[str], None] | None = None


@dataclass(frozen=True, slots=True)
class ChatAnswer:
    """The text of one answer and whether the model answered without history.

    ``context_unknown`` is true when the server reported no context size, so
    the request held only the system prompt and the current message.
    """

    text: str
    context_unknown: bool


def _accumulating(follower: Callable[[str], None]) -> Callable[[str], None]:
    """Return a callback that passes the text joined from its pieces to *follower*."""
    text = ""

    def follow(piece: str) -> None:
        """Add *piece* to the text and pass the whole text on."""
        nonlocal text
        text += piece
        follower(text)

    return follow


# Longer histories create additional requests during context fitting.
MAX_CONTEXT_EXCHANGES = 100


async def process_chat(
    chat_input: ChatInput,
    generation: Generation,
    dependencies: ChatPipelineDependencies,
) -> ChatAnswer:
    """Builds the context, streams the LLM reply and saves the exchange.

    Fit the context to the token limit, retrieve the LLM response, and save
    the complete exchange to the database. The current Telegram message date
    is included in the system prompt in UTC. Without a known context size the
    request omits the history, and the answer says so.

    ``generation`` follows the streamed text and may stop it; an answer
    stopped before any text is empty and not saved.
    """
    user_id = chat_input.user_id
    message_date = (
        chat_input.message_date
        if chat_input.message_date.tzinfo is not None
        else chat_input.message_date.replace(tzinfo=UTC)
    )
    system_prompt = await dependencies.database.get_system_prompt(user_id)
    timestamp = message_date.astimezone(UTC).isoformat(timespec="seconds")
    system_prompt = (
        f"{system_prompt}\n\n"
        "Current incoming Telegram message timestamp (UTC): "
        f"{timestamp}"
    )

    # Retrieve the user's individual history limit.
    # Use the default limit when no setting is available.
    history_limit = min(
        await dependencies.database.get_history_limit(user_id),
        MAX_CONTEXT_EXCHANGES,
    )

    # The limit now represents complete exchanges rather than individual messages.
    history = await dependencies.database.get_history(
        user_id,
        limit=history_limit,
    )

    fit = await dependencies.llm_client.fit_messages_to_context(
        system_prompt=system_prompt,
        history=history,
        user_message=chat_input.user_content,
    )
    messages = fit.messages
    context_unknown = fit.context_size is None
    if context_unknown:
        logger.warning(
            "LLM context size is unknown for user_id=%s, so the answer omits the "
            "history; set LLM_CONTEXT_SIZE if the server never reports it",
            user_id,
        )

    response_text = ""

    async with generation.stop.guard():
        async for token in dependencies.llm_client.stream(
            messages,
            on_reasoning=(
                None
                if generation.on_reasoning is None
                else _accumulating(generation.on_reasoning)
            ),
        ):
            response_text += token

            if generation.on_update is not None:
                generation.on_update(response_text)

    response = response_text.strip()

    if not response:
        if generation.stop.stopped:
            return ChatAnswer(response, context_unknown)
        raise LLMEmptyResponseError

    await dependencies.database.add_exchange(
        user_id,
        chat_input.saved_user_text,
        response,
        media=chat_input.media,
    )

    try:
        await dependencies.database.prune_history(user_id)
    except Exception:
        logger.warning(
            "History pruning failed for user_id=%s",
            user_id,
            exc_info=True,
        )

    return ChatAnswer(response, context_unknown)
