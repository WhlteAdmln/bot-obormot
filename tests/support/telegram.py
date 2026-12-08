# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Fake aiogram session and Telegram object builders for offline tests."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, cast

from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramRetryAfter
from aiogram.methods import DeleteMessage, DeleteMessages
from aiogram.types import (
    BotFullInfo,
    Chat,
    Message,
    MessageEntity,
    Update,
    User,
    UsersShared,
)
from typing_extensions import override

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Mapping, Sequence

    from aiogram.client.bot import Bot
    from aiogram.methods import TelegramMethod
    from aiogram.methods.base import TelegramType

_DEFAULT_MESSAGE_DATE = datetime(2024, 1, 1, tzinfo=UTC)


class FakeTelegramSession(BaseSession):
    """Provide deterministic Telegram API responses without network access."""

    def __init__(
        self,
        responses: Mapping[type[TelegramMethod[Any]], TelegramType] | None = None,
        *,
        stream_data: bytes = b"",
        failures: Mapping[type[TelegramMethod[Any]], Exception] | None = None,
        floods: Mapping[type[TelegramMethod[Any]], Sequence[int]] | None = None,
    ) -> None:
        """Create a fake session with method-specific responses and failures.

        Every flood is the seconds of one flood control answer that comes before
        the configured result of the method.
        """
        super().__init__()
        self.responses = dict(responses or {})
        self.failures = dict(failures or {})
        self.floods = {kind: list(waits) for kind, waits in (floods or {}).items()}
        self.stream_data = stream_data
        self.requests: list[TelegramMethod[TelegramType]] = []
        self.streamed_urls: list[str] = []
        self.closed = False

    @override
    async def close(self) -> None:
        """Mark the fake session as closed."""
        self.closed = True

    @override
    async def make_request(
        self,
        bot: Bot,
        method: TelegramMethod[TelegramType],
        timeout: int | None = None,
    ) -> TelegramType:
        """Record a Telegram API request and return or raise its configured result."""
        _ = timeout
        self.requests.append(method)
        method_type = type(method)
        if self.floods.get(method_type):
            raise TelegramRetryAfter(
                method, "Too Many Requests", self.floods[method_type].pop(0)
            )
        if method_type in self.failures:
            raise self.failures[method_type]
        if method_type not in self.responses:
            msg = f"No fake response configured for {method_type.__name__}"
            raise AssertionError(msg)

        response = self.responses[method_type]
        if isinstance(response, Message):
            return cast("TelegramType", response.as_(bot))
        return cast("TelegramType", response)

    @override
    async def stream_content(
        self,
        url: str,
        headers: dict[str, Any] | None = None,
        timeout: int = 30,
        chunk_size: int = 65536,
        raise_for_status: bool = True,
    ) -> AsyncGenerator[bytes]:
        """Return configured download data in chunks."""
        self.streamed_urls.append(url)
        _ = (headers, timeout, raise_for_status)
        if chunk_size <= 0:
            msg = "Chunk size must be positive"
            raise ValueError(msg)
        for offset in range(0, len(self.stream_data), chunk_size):
            yield self.stream_data[offset : offset + chunk_size]


def make_message(
    *,
    message_id: int = 1,
    chat_id: int = 1,
    user_id: int = 1,
    text: str | None = "Test message",
    date: datetime | None = None,
    entities: list[MessageEntity] | None = None,
) -> Message:
    """Create a deterministic Telegram message."""
    return Message(
        message_id=message_id,
        date=date if date is not None else _DEFAULT_MESSAGE_DATE,
        chat=Chat(id=chat_id, type="private"),
        from_user=User(id=user_id, is_bot=False, first_name="Test"),
        text=text,
        entities=entities,
    )


def make_users_shared_message(*, user_id: int, users_shared: UsersShared) -> Message:
    """Create a deterministic message that shares users chosen with a button."""
    return Message(
        message_id=1,
        date=_DEFAULT_MESSAGE_DATE,
        chat=Chat(id=1, type="private"),
        from_user=User(id=user_id, is_bot=False, first_name="Test"),
        users_shared=users_shared,
    )


def make_bot_info(*, can_join_groups: bool) -> BotFullInfo:
    """Create the full information of a bot that has every other option off."""
    return BotFullInfo(
        id=7_301_552,
        is_bot=True,
        first_name="Обормот",
        can_join_groups=can_join_groups,
        can_read_all_group_messages=False,
        supports_guest_queries=False,
        supports_inline_queries=False,
        needs_inline_query_location=False,
        can_connect_to_business=False,
        has_main_web_app=False,
        has_topics_enabled=False,
        allows_users_to_create_topics=False,
        has_topic_sidebar=False,
        can_manage_bots=False,
        supports_join_request_queries=False,
    )


def deleted_messages(session: FakeTelegramSession) -> list[tuple[int | str, int]]:
    """Return the chat and message IDs of every DeleteMessage(s) request."""
    pairs: list[tuple[int | str, int]] = []
    for request in session.requests:
        if isinstance(request, DeleteMessage):
            pairs.append((request.chat_id, request.message_id))
        elif isinstance(request, DeleteMessages):
            pairs.extend((request.chat_id, message) for message in request.message_ids)
    return pairs


def make_update(
    *,
    update_id: int = 1,
    message: Message | None = None,
) -> Update:
    """Create a Telegram update containing a message."""
    return Update(
        update_id=update_id,
        message=message if message is not None else make_message(),
    )
