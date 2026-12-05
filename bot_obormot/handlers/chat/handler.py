# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Telegram handler for incoming chat messages."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, TypeAlias

from aiogram import Router

from bot_obormot.handlers.chat.texts import PENDING_REQUESTS_MESSAGE
from bot_obormot.services.arrival import ORDER_FLAG
from bot_obormot.services.chat.errors.handler import handle_chat_error
from bot_obormot.services.chat.formatting import prepare_response
from bot_obormot.services.chat.incoming_log import log_incoming_message
from bot_obormot.services.chat.input import (
    inspect_message,
    prepare_album,
    prepare_message,
)
from bot_obormot.services.chat.pipeline import (
    ChatPipelineDependencies,
    process_chat,
)
from bot_obormot.services.chat.reply import ReplyTarget
from bot_obormot.services.chat.reporting import safe_edit
from bot_obormot.services.chat.streaming import (
    MAX_MESSAGE_LENGTH,
    STREAM_TOKEN_THRESHOLD,
    STREAM_UPDATE_INTERVAL,
    StreamingResponder,
    deliver_final_response,
)
from bot_obormot.services.chat.streaming.delivery import DeliveryOptions
from bot_obormot.services.chat.streaming.sending import edit_rich_message
from bot_obormot.services.telegram.chat_action import keep_typing
from bot_obormot.settings import get_settings

if TYPE_CHECKING:
    from collections.abc import Awaitable

    from aiogram.types import Message

    from bot_obormot.services.arrival import ArrivalTurn
    from bot_obormot.services.chat.aggregation import (
        MediaGroupCollector,
        MessageAggregator,
    )
    from bot_obormot.services.chat.input import MessageInfo, PreparedMessage
    from bot_obormot.services.chat.locks import UserLocks
    from bot_obormot.services.database import Database
    from bot_obormot.services.llm.client import LLMClient
    from bot_obormot.services.media import MediaSlots
    from bot_obormot.services.telegram import TelegramDownloader
    from bot_obormot.settings import Settings

MAX_PENDING_PER_USER = 3

_Collected: TypeAlias = "str | tuple[Message, ...] | None"

logger = logging.getLogger("bot_obormot.handlers.chat")


@dataclass(frozen=True)
class ChatRuntime:
    """Objects that live as long as one running bot and serve the chat handler."""

    message_aggregator: MessageAggregator
    media_groups: MediaGroupCollector
    user_locks: UserLocks
    downloader: TelegramDownloader
    media_slots: MediaSlots


@dataclass(frozen=True)
class _ChatTurn:
    """Everything needed to answer one request, which may combine messages."""

    message: Message
    info: MessageInfo
    collected: _Collected
    settings: Settings
    user_id: int
    reply_to: ReplyTarget
    dependencies: ChatPipelineDependencies


async def _prepare(turn: _ChatTurn, runtime: ChatRuntime) -> PreparedMessage:
    """Prepare the text, audio, images, and documents of the message or album."""
    if isinstance(turn.collected, tuple):
        return await prepare_album(
            turn.collected,
            settings=turn.settings,
            downloader=runtime.downloader,
            media_slots=runtime.media_slots,
        )
    return await prepare_message(
        turn.message,
        turn.info,
        text_override=turn.collected,
        settings=turn.settings,
        downloader=runtime.downloader,
        media_slots=runtime.media_slots,
    )


async def _answer_turn(
    turn: _ChatTurn,
    responder: StreamingResponder,
    runtime: ChatRuntime,
) -> None:
    """Prepare the input, get the LLM reply, and deliver the final response."""
    prepared = await _prepare(turn, runtime)

    # Get the response from the LLM.
    # The full response is saved to the database inside process_chat.
    response = await process_chat(
        user_id=turn.user_id,
        user_content=prepared.user_content,
        saved_user_text=prepared.saved_user_text,
        media=prepared.image_bytes,
        on_update=responder.on_update,
        dependencies=turn.dependencies,
    )
    status = responder.status
    responder.release()
    await deliver_final_response(
        message=turn.message,
        response=response,
        status=status,
        safe_edit=safe_edit,
        options=DeliveryOptions(
            preparer=prepare_response,
            edit_rich=edit_rich_message,
            max_message_length=MAX_MESSAGE_LENGTH,
            user_id=turn.user_id,
            reply_to=turn.reply_to,
        ),
    )


def _is_plain_text(info: MessageInfo) -> bool:
    """Check that a message is ordinary text that may be aggregated.

    Media, audio, and documents remain unchanged.
    """
    return (
        info.has_text
        and not info.has_media
        and not info.has_audio
        and not info.has_document
    )


async def _stop_typing(typing_task: asyncio.Task[None]) -> None:
    """Cancel the typing indicator and wait for it to finish."""
    if not typing_task.done():
        typing_task.cancel()

    await asyncio.gather(
        typing_task,
        return_exceptions=True,
    )


def _reply_target(message: Message, collected: _Collected, user_id: int) -> ReplyTarget:
    """Link the response to the message the request is about.

    This is the message itself, the last one of several combined messages, or
    the first item of an album.
    """
    reply_to = ReplyTarget.from_message(
        collected[0]
        if isinstance(collected, tuple)
        else getattr(collected, "last_message", None) or message
    )
    logger.debug(
        "Reply target for user_id=%s: chat_id=%s, message_id=%s",
        user_id,
        reply_to.chat_id,
        reply_to.message_id,
    )
    return reply_to


async def _register_in_turn(
    message: Message,
    user_id: int,
    aggregator: MessageAggregator,
    arrival: ArrivalTurn,
) -> asyncio.Future[str] | None:
    """Register the text once the earlier messages of the user are registered."""
    await arrival.wait()
    try:
        return await aggregator.register(message, user_id)
    finally:
        arrival.release()


async def _join_album_in_turn(
    message: Message, collector: MediaGroupCollector, arrival: ArrivalTurn
) -> asyncio.Future[tuple[Message, ...]] | None:
    """Join the album once the earlier messages of the user are registered."""
    await arrival.wait()
    try:
        return collector.join(message)
    finally:
        arrival.release()


def _nothing_to_collect() -> asyncio.Future[_Collected]:
    """Return a finished collection for a message that is answered on its own."""
    future: asyncio.Future[_Collected] = asyncio.get_running_loop().create_future()
    future.set_result(None)
    return future


async def _register(
    message: Message,
    info: MessageInfo,
    user_id: int,
    runtime: ChatRuntime,
    arrival: ArrivalTurn,
) -> Awaitable[_Collected] | None:
    """Register the message in its request and return what the request collects.

    Return None for a later album item or a continuation part, which the
    handler of the first message answers.
    """
    if message.media_group_id is not None:
        return await _join_album_in_turn(message, runtime.media_groups, arrival)
    if _is_plain_text(info):
        return await _register_in_turn(
            message, user_id, runtime.message_aggregator, arrival
        )
    arrival.release()
    return _nothing_to_collect()


async def handle_message(
    message: Message,
    settings: Settings | None = None,
    *,
    llm_client: LLMClient,
    database: Database,
    chat_runtime: ChatRuntime,
    arrival: ArrivalTurn,
) -> None:
    """Processes an incoming chat message and streams the LLM reply."""
    if settings is None:
        settings = get_settings()

    log_incoming_message(message)

    info = inspect_message(message)

    if not info.has_content or message.from_user is None:
        return

    user_id = message.from_user.id

    pending = await _register(message, info, user_id, chat_runtime, arrival)

    if pending is None:
        return

    if chat_runtime.user_locks.pending(user_id) >= MAX_PENDING_PER_USER:
        await message.answer(PENDING_REQUESTS_MESSAGE)
        return

    # The request takes its place in the user's queue before the text or the
    # album is collected, so later commands of the user run after it.
    async with chat_runtime.user_locks.hold(user_id):
        collected = await pending
        reply_to = _reply_target(message, collected, user_id)

        responder = StreamingResponder(
            message=message,
            user_id=user_id,
            count_text_tokens=llm_client.count_text_tokens,
            safe_edit=safe_edit,
            reply_to=reply_to,
        )
        typing_task = asyncio.create_task(keep_typing(message))

        turn = _ChatTurn(
            message=message,
            info=info,
            collected=collected,
            settings=settings,
            user_id=user_id,
            reply_to=reply_to,
            dependencies=ChatPipelineDependencies(
                llm_client=llm_client,
                database=database,
            ),
        )

        try:
            await _answer_turn(turn, responder, chat_runtime)

        except asyncio.CancelledError:
            logger.info(
                "Message processing cancelled for user_id=%s",
                user_id,
            )
            await responder.cancel()
            raise

        except Exception as error:  # noqa: BLE001 - logged by handle_chat_error
            await handle_chat_error(
                message=message,
                status=responder.status,
                user_id=user_id,
                error=error,
            )

        finally:
            await _stop_typing(typing_task)


def create_router(runtime: ChatRuntime) -> Router:
    """Build a router whose chat message handler serves one bot's runtime."""
    router = Router()
    router.message.register(
        partial(handle_message, chat_runtime=runtime), flags={ORDER_FLAG: True}
    )
    return router


__all__ = [
    "MAX_MESSAGE_LENGTH",
    "MAX_PENDING_PER_USER",
    "STREAM_TOKEN_THRESHOLD",
    "STREAM_UPDATE_INTERVAL",
    "ChatRuntime",
    "create_router",
    "edit_rich_message",
    "handle_chat_error",
    "handle_message",
    "inspect_message",
    "keep_typing",
    "log_incoming_message",
    "logger",
    "prepare_album",
    "prepare_message",
    "prepare_response",
    "process_chat",
    "safe_edit",
]
