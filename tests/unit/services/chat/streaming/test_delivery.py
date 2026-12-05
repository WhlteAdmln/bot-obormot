# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for streaming delivery."""

import asyncio
import logging

import pytest
from aiogram.exceptions import TelegramNetworkError

from bot_obormot.services.chat.formatting import RichPart
from bot_obormot.services.chat.reply import ReplyTarget
from bot_obormot.services.chat.streaming.delivery import (
    DeliveryOptions,
    deliver_final_response,
)
from tests.support.chat_streaming import (
    FakeReplyMessage,
    FakeStatus,
    bad_request,
    edit_status,
    network_error,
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


async def _deliver_with_status(
    response: str, edits: list[tuple[object, str]]
) -> FakeReplyMessage:
    async def edit_rich(status: object, markdown: str) -> None:
        edits.append((status, markdown))

    message = FakeReplyMessage()
    await deliver_final_response(
        message,
        response,
        FakeStatus(),
        edit_status,
        options=DeliveryOptions(preparer=_prepare, edit_rich=edit_rich, user_id=42),
    )
    return message


async def _broken_edit(_status: object, _markdown: str) -> None:
    msg = "edit failed"
    raise RuntimeError(msg)


async def _deliver_after_broken_edit(response: str) -> FakeReplyMessage:
    message = FakeReplyMessage()
    await deliver_final_response(
        message,
        response,
        FakeStatus(),
        edit_status,
        options=DeliveryOptions(preparer=_prepare, edit_rich=_broken_edit, user_id=42),
    )
    return message


async def _deliver_reply(response: str, message: FakeReplyMessage) -> None:
    await deliver_final_response(
        message, response, None, edit_status, options=_options()
    )


async def _deliver_in_reverse_order(
    first: FakeReplyMessage, second: FakeReplyMessage
) -> None:
    async def finish(message: FakeReplyMessage, target: int, delay: float) -> None:
        await asyncio.sleep(delay)
        await deliver_final_response(
            message, "ответ", None, edit_status, options=_options(target)
        )

    await asyncio.gather(finish(first, 10, 0.05), finish(second, 11, 0))


@pytest.mark.asyncio
async def test_delivery_sends_all_parts_without_streaming_status() -> None:
    message = FakeReplyMessage()
    expected = ["*abc*", "*def*", "*gh*"]
    await deliver_final_response(
        message, "abcdefgh", None, edit_status, options=DeliveryOptions(_prepare)
    )
    assert _markdowns(message) == expected, "the parts were not all sent"


@pytest.mark.asyncio
async def test_delivery_edits_the_status_with_the_first_part() -> None:
    edits: list[tuple[object, str]] = []
    await _deliver_with_status("qwertyui", edits)
    assert [markdown for _status, markdown in edits] == ["*qwe*"], (
        "the status was not edited with the first part"
    )


@pytest.mark.asyncio
async def test_delivery_sends_the_remaining_parts_after_the_status_edit() -> None:
    edits: list[tuple[object, str]] = []
    expected = ["*vbn*", "*m1*"]
    message = await _deliver_with_status("zxcvbnm1", edits)
    assert _markdowns(message) == expected, "the remaining parts were not sent"


@pytest.mark.asyncio
async def test_delivery_sends_the_rest_of_a_rejected_edit_before_the_next_part() -> (
    None
):
    async def reject(_status: object, _markdown: str) -> None:
        reason = "Bad Request: can't parse rich message"
        raise bad_request(reason)

    def prepare(_text: str) -> list[RichPart]:
        return [
            RichPart(markdown="**один**\nдва", text="один\nдва"),
            RichPart(markdown="*три*", text="три"),
        ]

    message = FakeReplyMessage()
    options = DeliveryOptions(prepare, reject, max_message_length=4)
    await deliver_final_response(
        message, "x", FakeStatus(), edit_status, options=options
    )
    expected = ["два", "*три*"]
    assert [text for text, _kwargs in message.answers] == expected, (
        "the plain rest and the next part were not sent in order"
    )


@pytest.mark.asyncio
async def test_delivery_falls_back_to_all_parts_when_status_edit_fails() -> None:
    expected = ["*pqr*", "*stu*"]
    message = await _deliver_after_broken_edit("pqrstu")
    assert _markdowns(message) == expected, "the fallback did not send all parts"


@pytest.mark.asyncio
async def test_delivery_logs_a_warning_when_status_edit_fails(
    caplog: pytest.LogCaptureFixture,
) -> None:
    retry_warning = "Sending complete response again"
    with caplog.at_level(logging.WARNING, logger="bot_obormot.handlers.chat"):
        await _deliver_after_broken_edit("lmn0p")
    assert retry_warning in caplog.text, "the resend warning was not logged"


@pytest.mark.asyncio
async def test_delivery_does_nothing_for_an_answer_without_parts() -> None:
    message = FakeReplyMessage()
    await deliver_final_response(
        message,
        "что угодно",
        None,
        edit_status,
        options=DeliveryOptions(preparer=lambda _text: []),
    )
    expected_empty: list[tuple[str, dict[str, object]]] = []
    assert message.answers == expected_empty, "an answer without parts was sent"


@pytest.mark.asyncio
async def test_network_error_on_edit_does_not_send_a_duplicate() -> None:
    message = FakeReplyMessage()
    status = FakeStatus(failures=[network_error()])
    options = _options()
    with pytest.raises(TelegramNetworkError):
        await deliver_final_response(
            message, "привет", status, edit_status, options=options
        )
    expected_empty: list[tuple[str, dict[str, object]]] = []
    assert message.answers == expected_empty, "the answer was sent twice"


@pytest.mark.asyncio
async def test_edits_the_status_into_the_rich_answer() -> None:
    status = FakeStatus()
    response = "## Итог\n\n| ключ | 9 |\n|---|---|"
    await deliver_final_response(
        FakeReplyMessage(), response, status, edit_status, options=_options()
    )
    assert status.edits[0]["rich_message"].markdown == response, (
        "the status was not edited into the rich answer"
    )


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
