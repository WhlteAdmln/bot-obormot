# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Telegram handler for incoming chat messages."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from functools import cached_property, partial
from typing import TYPE_CHECKING, TypeAlias

from aiogram import Router

from bot_obormot.fsm.temporary_messages import TemporaryMessages
from bot_obormot.handlers.chat.texts import (
    CONTEXT_UNKNOWN_NOTICE,
    PENDING_REQUESTS_MESSAGE,
)
from bot_obormot.services.arrival import ORDER_FLAG
from bot_obormot.services.chat.aggregation import AggregatedText
from bot_obormot.services.chat.errors.handler import handle_chat_error
from bot_obormot.services.chat.formatting import prepare_response
from bot_obormot.services.chat.incoming_log import log_incoming_message
from bot_obormot.services.chat.input import (
    inspect_message,
    prepare_album,
    prepare_message,
)
from bot_obormot.services.chat.input.origin import framed_text
from bot_obormot.services.chat.pipeline import (
    ChatInput,
    ChatPipelineDependencies,
    Generation,
    process_chat,
)
from bot_obormot.services.chat.reply import ReplyTarget
from bot_obormot.services.chat.stopping import RunningAnswers
from bot_obormot.services.chat.streaming import (
    MAX_MESSAGE_LENGTH,
    STREAM_UPDATE_INTERVAL,
    ResponderState,
    StreamingResponder,
    deliver_final_response,
)
from bot_obormot.services.chat.streaming.delivery import DeliveryOptions
from bot_obormot.services.chat.streaming.sending import answer_plain
from bot_obormot.services.chat.streaming.texts import ANSWER_STOPPED_TEXT
from bot_obormot.services.telegram import TelegramDownloader
from bot_obormot.services.telegram.chat_action import keep_typing

if TYPE_CHECKING:
    from collections.abc import Awaitable
    from datetime import datetime

    from aiogram.fsm.context import FSMContext
    from aiogram.types import Message, MessageGenerationStopped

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
    from bot_obormot.services.telegram.limit import FileLimit
    from bot_obormot.settings import Settings

MAX_PENDING_PER_USER = 3

_Collected: TypeAlias = "str | tuple[Message, ...] | None"

logger = logging.getLogger("bot_obormot.handlers.chat")


@dataclass(frozen=True)
class ChatRuntime:
    """Objects that live as long as one running bot and serve the chat handler.

    The file limit bounds both the downloads and the choice of a video quality,
    so the downloader is built from it here instead of being given apart.
    """

    message_aggregator: MessageAggregator
    media_groups: MediaGroupCollector
    user_locks: UserLocks
    limit: FileLimit
    media_slots: MediaSlots
    settings: Settings
    running_answers: RunningAnswers = field(default_factory=RunningAnswers)

    @cached_property
    def downloader(self) -> TelegramDownloader:
        """Return the one downloader of this bot, bound to its file limit."""
        return TelegramDownloader(self.limit)


@dataclass(frozen=True)
class _ChatTurn:
    """Everything needed to answer one request, which may combine messages."""

    message: Message
    info: MessageInfo
    collected: _Collected
    user_id: int
    reply_to: ReplyTarget
    dependencies: ChatPipelineDependencies
    state: FSMContext


async def _prepare(turn: _ChatTurn, runtime: ChatRuntime) -> PreparedMessage:
    """Prepare the text, audio, images, and documents of the message or album."""
    if isinstance(turn.collected, tuple):
        return await prepare_album(
            turn.collected,
            settings=runtime.settings,
            downloader=runtime.downloader,
            media_slots=runtime.media_slots,
            limit=runtime.limit,
        )
    return await prepare_message(
        turn.message,
        turn.info,
        text_override=turn.collected,
        settings=runtime.settings,
        downloader=runtime.downloader,
        media_slots=runtime.media_slots,
    )


def _message_date(turn: _ChatTurn) -> datetime:
    """Return the date of the last Telegram message in this request."""
    if isinstance(turn.collected, tuple):
        return turn.collected[-1].date
    if isinstance(turn.collected, AggregatedText) and turn.collected.last_message:
        return turn.collected.last_message.date
    return turn.message.date


async def _answer_turn(
    turn: _ChatTurn,
    responder: StreamingResponder,
    runtime: ChatRuntime,
    typing_task: asyncio.Task[None],
) -> None:
    """Prepare the input, get the LLM reply, and deliver the final response.

    The typing status runs until the draft shows the model at work. The stop
    button of the draft ends the answer with the text generated so far and a
    note; an answer stopped before any text sends nothing. An answer given
    without history, since the context size is unknown, ends with a notice
    that the next message of the user deletes.
    """
    prepared = await _prepare(turn, runtime)
    await responder.start()
    if responder.state is ResponderState.DRAFTING:
        await _stop_typing(typing_task)

    # Get the response from the LLM.
    # The full response is saved to the database inside process_chat.
    with runtime.running_answers.running(
        turn.message.chat.id, responder.draft_id
    ) as stop:
        answer = await process_chat(
            chat_input=ChatInput(
                user_id=turn.user_id,
                user_content=prepared.user_content,
                saved_user_text=prepared.saved_user_text,
                media=prepared.image_bytes,
                message_date=_message_date(turn),
            ),
            generation=Generation(
                stop=stop,
                on_update=responder.on_update,
                on_reasoning=(
                    responder.on_reasoning
                    if runtime.settings.LLM_SHOW_REASONING
                    else None
                ),
            ),
            dependencies=turn.dependencies,
        )
    await responder.finish()
    if not answer.text:
        return
    await deliver_final_response(
        message=turn.message,
        response=answer.text,
        options=DeliveryOptions(
            preparer=prepare_response,
            max_message_length=MAX_MESSAGE_LENGTH,
            reply_to=turn.reply_to,
        ),
    )
    if stop.stopped:
        await answer_plain(turn.message, [ANSWER_STOPPED_TEXT], None)
    if answer.context_unknown:
        await _notify_context_unknown(turn)


async def _notify_context_unknown(turn: _ChatTurn) -> None:
    """Tell the user that the answer omits the history, until the next message."""
    notice = await turn.message.answer(CONTEXT_UNKNOWN_NOTICE)
    await TemporaryMessages(turn.state).add(notice.message_id)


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
        return await aggregator.register(message, user_id, framed_text(message) or "")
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
    *,
    llm_client: LLMClient,
    database: Database,
    chat_runtime: ChatRuntime,
    arrival: ArrivalTurn,
    state: FSMContext,
) -> None:
    """Processes an incoming chat message and streams the LLM reply."""
    log_incoming_message(message)

    info = inspect_message(message, limit=chat_runtime.limit)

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
            reply_to=reply_to,
        )
        typing_task = asyncio.create_task(keep_typing(message))

        turn = _ChatTurn(
            message=message,
            info=info,
            collected=collected,
            user_id=user_id,
            reply_to=reply_to,
            dependencies=ChatPipelineDependencies(
                llm_client=llm_client,
                database=database,
            ),
            state=state,
        )

        try:
            await _answer_turn(turn, responder, chat_runtime, typing_task)

        except asyncio.CancelledError:
            logger.info(
                "Message processing cancelled for user_id=%s",
                user_id,
            )
            await responder.cancel()
            raise

        except Exception as error:  # noqa: BLE001 - logged by handle_chat_error
            await responder.finish()
            await handle_chat_error(
                message=message,
                user_id=user_id,
                error=error,
            )

        finally:
            await _stop_typing(typing_task)


async def handle_stop(
    stopped: MessageGenerationStopped, *, chat_runtime: ChatRuntime
) -> None:
    """End the answer whose draft the user stopped, without waiting in the queue."""
    chat_runtime.running_answers.stop(stopped.chat.id, stopped.draft_id)


def create_router(runtime: ChatRuntime) -> Router:
    """Build a router whose chat handlers serve one bot's runtime."""
    router = Router()
    router.message.register(
        partial(handle_message, chat_runtime=runtime), flags={ORDER_FLAG: True}
    )
    router.stopped_message_generation.register(
        partial(handle_stop, chat_runtime=runtime)
    )
    return router


__all__ = [
    "MAX_MESSAGE_LENGTH",
    "MAX_PENDING_PER_USER",
    "STREAM_UPDATE_INTERVAL",
    "ChatRuntime",
    "create_router",
    "handle_chat_error",
    "handle_message",
    "handle_stop",
    "inspect_message",
    "keep_typing",
    "log_incoming_message",
    "logger",
    "prepare_album",
    "prepare_message",
    "prepare_response",
    "process_chat",
]
