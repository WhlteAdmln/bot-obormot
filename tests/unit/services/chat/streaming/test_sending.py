# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for sending and editing rich messages."""

import logging

import pytest
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError

from bot_obormot.services.chat.formatting import RichPart
from bot_obormot.services.chat.reply import ReplyTarget
from bot_obormot.services.chat.streaming.sending import (
    answer_plain,
    edit_part,
    edit_rich_message,
    send_part,
)
from tests.support.chat_streaming import (
    FakeReplyMessage,
    FakeStatus,
    bad_request,
    network_error,
)


async def _send(
    message: FakeReplyMessage, part: RichPart, max_length: int = 3900
) -> None:
    target = ReplyTarget(chat_id=5, message_id=77)
    await send_part(message, part, max_length=max_length, reply_to=target)


async def _edit(
    status: FakeStatus, part: RichPart, edits: list[tuple[str, str | None]]
) -> list[str]:
    async def safe_edit(_status: object, text: str, parse_mode: str | None) -> None:
        edits.append((text, parse_mode))

    return await edit_part(status, part, (edit_rich_message, safe_edit), 12)


@pytest.mark.asyncio
async def test_edits_a_message_into_rich_markdown() -> None:
    status = FakeStatus()
    markdown = "## Итог\n\n| a | b |"
    await edit_rich_message(status, markdown)
    assert status.edits[0]["rich_message"].markdown == markdown, "the edit is not rich"


@pytest.mark.asyncio
async def test_answers_plain_pieces_with_the_first_as_reply() -> None:
    message = FakeReplyMessage()
    pieces = ["первый кусок", "второй кусок"]
    await answer_plain(message, pieces, ReplyTarget(chat_id=5, message_id=31))
    reply_field = "reply_parameters"
    replies = [reply_field in kwargs for _text, kwargs in message.answers]
    assert replies == [True, False], "only the first piece must be a reply"


@pytest.mark.asyncio
async def test_sends_the_part_as_rich_markdown() -> None:
    message = FakeReplyMessage()
    part = RichPart(markdown="**жирно** &#33;[x](y)", text="**жирно** ![x](y)")
    await _send(message, part)
    _text, kwargs = message.answers[0]
    assert kwargs["rich_message"].markdown == part.markdown, "the markdown is wrong"


@pytest.mark.asyncio
async def test_sends_the_rich_part_as_a_reply() -> None:
    message = FakeReplyMessage()
    expected_message_id = 77
    await _send(message, RichPart(markdown="ответ 3", text="ответ 3"))
    _text, kwargs = message.answers[0]
    reply = kwargs["reply_parameters"]
    assert reply.message_id == expected_message_id, "the reply target is wrong"


@pytest.mark.asyncio
async def test_sends_the_original_text_after_a_rejection() -> None:
    message = FakeReplyMessage(failures=[bad_request("Bad Request: rich"), None])
    part = RichPart(markdown="&#33;[a](b) $x$", text="![a](b) $x$")
    await _send(message, part)
    expected = [("&#33;[a](b) $x$", True), ("![a](b) $x$", False)]
    rich_field = "rich_message"
    sent = [(text, rich_field in kwargs) for text, kwargs in message.answers]
    assert sent == expected, "the original text was not sent as plain text"


@pytest.mark.asyncio
async def test_keeps_the_reply_target_in_the_fallback() -> None:
    message = FakeReplyMessage(failures=[bad_request("Bad Request: rich"), None])
    expected_message_id = 77
    await _send(message, RichPart(markdown="q", text="q"))
    _text, kwargs = message.answers[1]
    reply = kwargs["reply_parameters"]
    assert reply.message_id == expected_message_id, "the fallback lost the reply target"


@pytest.mark.asyncio
async def test_splits_the_fallback_at_the_message_limit() -> None:
    message = FakeReplyMessage(failures=[bad_request("Bad Request: rich")])
    text = "альфа\nбета\nгамма"
    await _send(message, RichPart(markdown=text, text=text), max_length=10)
    expected = ["альфа\nбета", "гамма"]
    assert [text for text, _kwargs in message.answers[1:]] == expected, (
        "the fallback was not split at the limit"
    )


@pytest.mark.asyncio
async def test_sends_the_fallback_without_parse_mode() -> None:
    message = FakeReplyMessage(failures=[bad_request("Bad Request: rich")])
    await _send(message, RichPart(markdown="*a*", text="*a*"))
    _text, kwargs = message.answers[1]
    parse_mode_field = "parse_mode"
    assert parse_mode_field not in kwargs, "the fallback got a parse mode"


@pytest.mark.asyncio
async def test_logs_a_warning_when_telegram_rejects_the_rich_message(
    caplog: pytest.LogCaptureFixture,
) -> None:
    message = FakeReplyMessage(failures=[bad_request("Bad Request: rich")])
    with caplog.at_level(logging.WARNING, logger="bot_obormot.handlers.chat"):
        await _send(message, RichPart(markdown="w", text="w"))
    warning = "Telegram rejected a rich message"
    assert warning in caplog.text, "the warning is missing"


@pytest.mark.asyncio
async def test_does_not_retry_a_failed_fallback() -> None:
    failures: list[Exception | None] = [
        bad_request("Bad Request: rich"),
        bad_request("Bad Request: chat not found"),
    ]
    message = FakeReplyMessage(failures=failures)
    expected_count = 2
    with pytest.raises(TelegramBadRequest):
        await _send(message, RichPart(markdown="e", text="e"))
    assert len(message.answers) == expected_count, "the fallback was repeated"


@pytest.mark.asyncio
async def test_logs_a_failed_fallback(caplog: pytest.LogCaptureFixture) -> None:
    failures: list[Exception | None] = [
        bad_request("Bad Request: rich"),
        bad_request("Bad Request: chat not found"),
    ]
    message = FakeReplyMessage(failures=failures)
    with pytest.raises(TelegramBadRequest):
        await _send(message, RichPart(markdown="f", text="f"))
    failure = "Plain-text retry failed"
    assert failure in caplog.text, "the failed fallback was not logged"


@pytest.mark.asyncio
async def test_does_not_retry_a_network_error() -> None:
    message = FakeReplyMessage(failures=[network_error()])
    expected_count = 1
    with pytest.raises(TelegramNetworkError):
        await _send(message, RichPart(markdown="n", text="n"))
    assert len(message.answers) == expected_count, "the network error was retried"


@pytest.mark.asyncio
async def test_edit_leaves_no_pieces_after_a_rich_edit() -> None:
    edits: list[tuple[str, str | None]] = []
    rest = await _edit(
        FakeStatus(), RichPart(markdown="# Итог 1", text="# Итог 1"), edits
    )
    expected_empty: list[str] = []
    assert rest == expected_empty, "a rich edit left pieces to send"


@pytest.mark.asyncio
async def test_edit_falls_back_to_the_first_plain_piece() -> None:
    edits: list[tuple[str, str | None]] = []
    status = FakeStatus(failures=[bad_request("Bad Request: rich")])
    part = RichPart(markdown="альфа бета гамма", text="альфа бета гамма")
    await _edit(status, part, edits)
    expected = [("альфа бета", None)]
    assert edits == expected, "the edit did not fall back to the first plain piece"


@pytest.mark.asyncio
async def test_edit_returns_the_plain_pieces_left_after_a_rejection() -> None:
    edits: list[tuple[str, str | None]] = []
    status = FakeStatus(failures=[bad_request("Bad Request: rich")])
    part = RichPart(markdown="один\nдва\nтри\nпять", text="один\nдва\nтри\nпять")
    rest = await _edit(status, part, edits)
    expected = ["пять"]
    assert rest == expected, "the pieces left to send are wrong"


@pytest.mark.asyncio
async def test_edit_logs_a_failed_plain_edit(caplog: pytest.LogCaptureFixture) -> None:
    status = FakeStatus(failures=[bad_request("Bad Request: rich")])

    async def broken(_status: object, _text: str, parse_mode: str | None) -> None:
        del parse_mode
        reason = "Bad Request: message to edit not found"
        raise bad_request(reason)

    with pytest.raises(TelegramBadRequest):
        await edit_part(
            status, RichPart(markdown="z", text="z"), (edit_rich_message, broken), 9
        )
    failure = "Plain-text edit retry failed"
    assert failure in caplog.text, "the failure was not logged"


@pytest.mark.asyncio
async def test_edit_does_not_retry_a_network_error() -> None:
    edits: list[tuple[str, str | None]] = []
    status = FakeStatus(failures=[network_error()])
    with pytest.raises(TelegramNetworkError):
        await _edit(status, RichPart(markdown="s", text="s"), edits)
    expected_empty: list[tuple[str, str | None]] = []
    assert edits == expected_empty, "the network error was retried"
