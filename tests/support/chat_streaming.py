# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Shared helpers for chat streaming tests."""

from types import SimpleNamespace
from typing import Protocol

from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.methods import GetMe
from aiogram.types import InputRichMessage


class FakeMessage:
    """Fake message."""

    def __init__(self) -> None:
        """Initializes the test double."""
        self.answers = []

    async def answer(self, text: str, **kwargs: object) -> SimpleNamespace:
        """Answer."""
        self.answers.append((text, kwargs))
        return SimpleNamespace(text=text)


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


class FakeReplyMessage:
    """Record answers and raise the queued failures in order."""

    def __init__(
        self,
        text: str = "Ответ №7, ок?",
        message_id: int | None = 1,
        failures: list[Exception | None] | None = None,
    ) -> None:
        """Store the message fields and the queued failures."""
        self.text = text
        self.message_id = message_id
        self.chat = SimpleNamespace(id=5)
        self.from_user = SimpleNamespace(id=9)
        self.answers: list[tuple[str, dict[str, object]]] = []
        self.failures = list(failures or [])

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


class FakeStatus:
    """Record the edits of a status message and raise the queued failures."""

    def __init__(self, failures: list[Exception | None] | None = None) -> None:
        """Store the queued failures."""
        self.edits: list[dict[str, object]] = []
        self.failures = list(failures or [])

    async def edit_text(self, **kwargs: object) -> None:
        """Record the edit or raise the next queued failure."""
        self.edits.append(kwargs)
        if self.failures:
            failure = self.failures.pop(0)
            if failure is not None:
                raise failure


async def edit_status(
    _status: object, _text: str, parse_mode: str | None = None
) -> None:
    """Accept a status edit and ignore it."""
    del parse_mode


class AnsweringMessage(Protocol):
    """A fake message that records its answers."""

    answers: list[tuple[str, dict[str, object]]]


def single_answer(message: AnsweringMessage) -> tuple[str, dict[str, object]]:
    """Return the only recorded answer and fail when there is not exactly one."""
    (answer,) = message.answers
    return answer
