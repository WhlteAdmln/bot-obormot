# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Shared helpers for chat streaming tests."""

import asyncio
from types import SimpleNamespace
from typing import Protocol

from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.methods import GetMe
from aiogram.types import InputRichMessage


def split_text(text: str, *, max_length: object) -> list[object]:
    """Split text into fixed-size chunks."""
    return [
        text[index : index + max_length] for index in range(0, len(text), max_length)
    ]


def bad_request(text: str) -> TelegramBadRequest:
    """Build a Telegram bad-request error with the given text."""
    return TelegramBadRequest(method=GetMe(), message=text)


def network_error() -> TelegramNetworkError:
    """Build a Telegram network timeout error."""
    return TelegramNetworkError(method=GetMe(), message="timeout")


class FakeDraftBot:
    """Record the drafts sent to Telegram and raise the queued failures in order.

    A draft is recorded as the name of the Bot method and its keyword arguments.
    """

    def __init__(
        self,
        failures: list[Exception | None] | None = None,
        hold: asyncio.Event | None = None,
    ) -> None:
        """Store the queued failures and the event that a draft waits for."""
        self.drafts: list[tuple[str, dict[str, object]]] = []
        self.failures = list(failures or [])
        self.hold = hold
        self.arrived = asyncio.Event()

    async def send_message_draft(self, **kwargs: object) -> bool:
        """Record a plain draft or raise the next queued failure."""
        return await self._record("send_message_draft", kwargs)

    async def send_rich_message_draft(self, **kwargs: object) -> bool:
        """Record a rich draft or raise the next queued failure."""
        return await self._record("send_rich_message_draft", kwargs)

    async def drafted(self, count: int) -> None:
        """Wait until at least *count* drafts are recorded."""
        while len(self.drafts) < count:
            self.arrived.clear()
            await self.arrived.wait()

    async def _record(self, name: str, kwargs: dict[str, object]) -> bool:
        self.drafts.append((name, kwargs))
        self.arrived.set()
        if self.hold is not None:
            await self.hold.wait()
        if self.failures:
            failure = self.failures.pop(0)
            if failure is not None:
                raise failure
        return True


class FakeReplyMessage:
    """Record answers and raise the queued failures in order."""

    def __init__(
        self,
        text: str = "Ответ №7, ок?",
        message_id: int | None = 1,
        failures: list[Exception | None] | None = None,
        bot: FakeDraftBot | None = None,
    ) -> None:
        """Store the message fields, the queued failures and the draft bot."""
        self.text = text
        self.message_id = message_id
        self.chat = SimpleNamespace(id=5)
        self.from_user = SimpleNamespace(id=9)
        self.answers: list[tuple[str, dict[str, object]]] = []
        self.failures = list(failures or [])
        self.bot = bot or FakeDraftBot()

    async def answer(self, text: str, **kwargs: object) -> SimpleNamespace:
        """Record the answer or raise the next queued failure."""
        self.answers.append((text, kwargs))
        self._fail()
        return SimpleNamespace(text=text)

    async def answer_rich(
        self, rich_message: InputRichMessage, **kwargs: object
    ) -> SimpleNamespace:
        """Record a rich answer by its Markdown or raise the next queued failure."""
        self.answers.append(
            (rich_message.markdown or "", {"rich_message": rich_message, **kwargs})
        )
        self._fail()
        return SimpleNamespace(text=rich_message.markdown)

    def _fail(self) -> None:
        if self.failures:
            failure = self.failures.pop(0)
            if failure is not None:
                raise failure


class AnsweringMessage(Protocol):
    """A fake message that records its answers."""

    answers: list[tuple[str, dict[str, object]]]


def single_answer(message: AnsweringMessage) -> tuple[str, dict[str, object]]:
    """Return the only recorded answer and fail when there is not exactly one."""
    (answer,) = message.answers
    return answer
