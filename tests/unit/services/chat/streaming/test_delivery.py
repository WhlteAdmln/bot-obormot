# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for streaming delivery."""

import asyncio

import pytest

from bot_obormot.services.chat.formatting import RichPart
from bot_obormot.services.chat.reply import ReplyTarget
from bot_obormot.services.chat.streaming.delivery import (
    DeliveryOptions,
    deliver_final_response,
)
from tests.support.chat_streaming import (
    FakeReplyMessage,
    split_text,
)


def _prepare(text: str) -> list[RichPart]:
    return [
        RichPart(markdown=f"*{chunk}*", text=chunk)
        for chunk in split_text(text, max_length=3)
    ]


def _options(message_id: int | None = 42) -> DeliveryOptions:
    return DeliveryOptions(reply_to=ReplyTarget(chat_id=5, message_id=message_id))


def _markdowns(message: FakeReplyMessage) -> list[str]:
    rich_field = "rich_message"
    return [text for text, kwargs in message.answers if rich_field in kwargs]


async def _deliver_reply(response: str, message: FakeReplyMessage) -> None:
    await deliver_final_response(message, response, options=_options())


async def _deliver_in_reverse_order(
    first: FakeReplyMessage, second: FakeReplyMessage
) -> None:
    async def finish(message: FakeReplyMessage, target: int, delay: float) -> None:
        await asyncio.sleep(delay)
        await deliver_final_response(message, "ответ", options=_options(target))

    await asyncio.gather(finish(first, 10, 0.05), finish(second, 11, 0))


@pytest.mark.asyncio
async def test_delivery_sends_all_parts_as_new_messages() -> None:
    message = FakeReplyMessage()
    expected = ["*abc*", "*def*", "*gh*"]
    await deliver_final_response(message, "abcdefgh", options=DeliveryOptions(_prepare))
    assert _markdowns(message) == expected, "the parts were not all sent"


@pytest.mark.asyncio
async def test_delivery_does_nothing_for_an_answer_without_parts() -> None:
    message = FakeReplyMessage()
    await deliver_final_response(
        message, "что угодно", options=DeliveryOptions(preparer=lambda _text: [])
    )
    expected_empty: list[tuple[str, dict[str, object]]] = []
    assert message.answers == expected_empty, "an answer without parts was sent"


@pytest.mark.asyncio
async def test_sends_the_neutralized_answer() -> None:
    message = FakeReplyMessage()
    response = "**Вот** ![схема](https://e.org/s.png)"
    expected = ["**Вот** &#33;[схема](https://e.org/s.png)"]
    await _deliver_reply(response, message)
    assert _markdowns(message) == expected, "the answer was not neutralized"


@pytest.mark.asyncio
async def test_sends_the_answer_as_a_reply() -> None:
    message = FakeReplyMessage()
    expected_message_id = 42
    await _deliver_reply("_ответ_", message)
    reply = message.answers[0][1]["reply_parameters"]
    assert reply.message_id == expected_message_id, "the reply target is wrong"


@pytest.mark.asyncio
async def test_sends_an_answer_over_the_rich_limit_in_several_messages() -> None:
    message = FakeReplyMessage()
    expected_count = 2
    await _deliver_reply("слово " * 6000, message)
    assert len(message.answers) == expected_count, "the answer was not split"


@pytest.mark.asyncio
async def test_later_parts_of_a_long_answer_are_not_replies() -> None:
    message = FakeReplyMessage()
    await _deliver_reply("строка " * 9500, message)
    reply_field = "reply_parameters"
    later = [reply_field in kwargs for _text, kwargs in message.answers[1:]]
    assert not any(later), "a later part is a reply"


@pytest.mark.asyncio
async def test_slow_reply_keeps_its_own_target() -> None:
    first, second = FakeReplyMessage(), FakeReplyMessage()
    expected_message_id = 10
    await _deliver_in_reverse_order(first, second)
    reply = first.answers[0][1]["reply_parameters"]
    assert reply.message_id == expected_message_id, "the slow reply lost its target"


@pytest.mark.asyncio
async def test_fast_reply_keeps_its_own_target() -> None:
    first, second = FakeReplyMessage(), FakeReplyMessage()
    expected_message_id = 11
    await _deliver_in_reverse_order(first, second)
    reply = second.answers[0][1]["reply_parameters"]
    assert reply.message_id == expected_message_id, "the fast reply lost its target"
