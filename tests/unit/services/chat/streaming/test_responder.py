# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the draft responder."""

import asyncio
import logging

import pytest
from aiogram.types import InputRichBlockThinking, InputRichMessage

from bot_obormot.services.chat.formatting.prepare import MAX_RICH_MESSAGE_LENGTH
from bot_obormot.services.chat.reply import ReplyTarget
from bot_obormot.services.chat.streaming.responder import (
    ResponderState,
    StreamingResponder,
    StreamingResponderOptions,
)
from tests.support.chat_streaming import (
    FakeDraftBot,
    FakeReplyMessage,
    bad_request,
    network_error,
)


def _responder(
    message: FakeReplyMessage, interval: float = 0.0, keepalive: float = 30.0
) -> StreamingResponder:
    return StreamingResponder(
        message,
        42,
        reply_to=ReplyTarget(chat_id=5, message_id=61),
        options=StreamingResponderOptions(
            update_interval=interval, keepalive_interval=keepalive
        ),
    )


async def _drafted(bot: FakeDraftBot, count: int) -> None:
    await asyncio.wait_for(bot.drafted(count), timeout=1)


async def _stream(text: str) -> FakeDraftBot:
    bot = FakeDraftBot()
    responder = _responder(FakeReplyMessage(bot=bot))
    await responder.start()
    responder.on_update(text)
    await _drafted(bot, 2)
    await responder.finish()
    return bot


async def _count_after_pause(bot: FakeDraftBot, count: int) -> int:
    waiting = asyncio.create_task(bot.drafted(count + 1))
    await asyncio.wait({waiting}, timeout=0.05)
    waiting.cancel()
    await asyncio.gather(waiting, return_exceptions=True)
    return len(bot.drafts)


@pytest.mark.asyncio
async def test_shows_an_empty_placeholder_draft_on_start() -> None:
    bot = FakeDraftBot()
    responder = _responder(FakeReplyMessage(bot=bot))
    await responder.start()
    await responder.finish()
    name, kwargs = bot.drafts[0]
    actual = (name, kwargs["text"])
    expected = ("send_message_draft", "")
    assert actual == expected, "the placeholder is not an empty draft"


@pytest.mark.asyncio
async def test_sends_the_draft_to_the_chat_of_the_message() -> None:
    bot = FakeDraftBot()
    responder = _responder(FakeReplyMessage(bot=bot))
    await responder.start()
    await responder.finish()
    expected_chat_id = 5
    assert bot.drafts[0][1]["chat_id"] == expected_chat_id, "the draft went elsewhere"


@pytest.mark.asyncio
async def test_uses_a_non_zero_draft_id() -> None:
    bot = FakeDraftBot()
    responder = _responder(FakeReplyMessage(bot=bot))
    await responder.start()
    await responder.finish()
    zero = 0
    assert bot.drafts[0][1]["draft_id"] != zero, "the draft id is zero"


@pytest.mark.asyncio
async def test_keeps_the_draft_id_of_the_placeholder_for_the_text() -> None:
    bot = await _stream("Первая строка ответа")
    ids = {kwargs["draft_id"] for _name, kwargs in bot.drafts}
    expected_count = 1
    assert len(ids) == expected_count, "the text got another draft id"


@pytest.mark.asyncio
async def test_gives_each_answer_its_own_draft_id() -> None:
    first, second = FakeDraftBot(), FakeDraftBot()
    for bot in (first, second):
        responder = _responder(FakeReplyMessage(bot=bot))
        await responder.start()
        await responder.finish()
    first_id = first.drafts[0][1]["draft_id"]
    assert second.drafts[0][1]["draft_id"] != first_id, "two answers share a draft id"


@pytest.mark.parametrize("index", [0, 1], ids=["placeholder", "text"])
@pytest.mark.asyncio
async def test_shows_the_stop_button_on_every_draft(index: int) -> None:
    bot = await _stream("Остановимся на шаге 4")
    expected = True
    assert bot.drafts[index][1]["can_stop"] is expected, "the draft has no stop button"


@pytest.mark.parametrize("index", [0, 1], ids=["placeholder", "text"])
@pytest.mark.asyncio
async def test_keeps_every_draft_after_a_stop(index: int) -> None:
    bot = await _stream("Черновик №12 остаётся")
    expected = True
    assert bot.drafts[index][1]["keep_on_stop"] is expected, "a stop hides the draft"


@pytest.mark.asyncio
async def test_streams_the_text_as_a_rich_draft() -> None:
    text = "**Жирный** шаг 3"
    bot = await _stream(text)
    name, kwargs = bot.drafts[1]
    actual = (name, kwargs["rich_message"].markdown)
    expected = ("send_rich_message_draft", text)
    assert actual == expected, "the text is not rich"


@pytest.mark.asyncio
async def test_neutralizes_the_text_of_the_draft() -> None:
    bot = await _stream("Схема: ![план](https://e.org/p.png)")
    expected = "Схема: &#33;[план](https://e.org/p.png)"
    markdown = bot.drafts[1][1]["rich_message"].markdown
    assert markdown == expected, "the draft was not neutralized"


@pytest.mark.asyncio
async def test_shows_a_long_text_up_to_the_rich_message_limit() -> None:
    bot = await _stream("абзац " * 7000)
    markdown = bot.drafts[1][1]["rich_message"].markdown
    assert len(markdown) <= MAX_RICH_MESSAGE_LENGTH, "the draft is over the limit"


@pytest.mark.asyncio
async def test_sends_the_latest_text_in_the_next_draft() -> None:
    bot = FakeDraftBot()
    responder = _responder(FakeReplyMessage(bot=bot))
    await responder.start()
    responder.on_update("Шу")
    responder.on_update("Шум, гам")
    await _drafted(bot, 2)
    await responder.finish()
    expected = "Шум, гам"
    assert bot.drafts[1][1]["rich_message"].markdown == expected, "a stale text won"


@pytest.mark.asyncio
async def test_sends_no_draft_before_the_update_interval() -> None:
    bot = FakeDraftBot()
    responder = _responder(FakeReplyMessage(bot=bot), interval=30.0)
    await responder.start()
    responder.on_update("слишком рано")
    count = await _count_after_pause(bot, 1)
    await responder.finish()
    expected_count = 1
    assert count == expected_count, "a draft was sent before the update interval"


@pytest.mark.asyncio
async def test_repeats_the_draft_while_no_text_arrives() -> None:
    bot = FakeDraftBot()
    responder = _responder(FakeReplyMessage(bot=bot), keepalive=0.01)
    await responder.start()
    await _drafted(bot, 3)
    await responder.finish()
    expected = ""
    assert bot.drafts[2][1]["text"] == expected, "the placeholder was not repeated"


@pytest.mark.asyncio
async def test_sends_no_draft_after_finish() -> None:
    bot = FakeDraftBot()
    responder = _responder(FakeReplyMessage(bot=bot), keepalive=0.01)
    await responder.start()
    await responder.finish()
    count = len(bot.drafts)
    assert await _count_after_pause(bot, count) == count, "a draft came after finish"


@pytest.mark.asyncio
async def test_finish_waits_for_the_draft_being_sent() -> None:
    hold = asyncio.Event()
    hold.set()
    bot = FakeDraftBot(hold=hold)
    responder = _responder(FakeReplyMessage(bot=bot))
    await responder.start()
    hold.clear()
    responder.on_update("в пути")
    await _drafted(bot, 2)
    finishing = asyncio.create_task(responder.finish())
    await asyncio.wait({finishing}, timeout=0.05)
    early = finishing.done()
    hold.set()
    await finishing
    assert not early, "finish did not wait for the draft being sent"


@pytest.mark.asyncio
async def test_starts_the_drafts_once() -> None:
    bot = FakeDraftBot()
    responder = _responder(FakeReplyMessage(bot=bot))
    await responder.start()
    await responder.start()
    await responder.finish()
    expected_count = 1
    assert len(bot.drafts) == expected_count, "the placeholder was sent twice"


@pytest.mark.asyncio
async def test_is_drafting_after_the_placeholder() -> None:
    responder = _responder(FakeReplyMessage())
    await responder.start()
    state = responder.state
    await responder.finish()
    assert state is ResponderState.DRAFTING, "the responder is not drafting"


@pytest.mark.asyncio
async def test_fails_when_telegram_rejects_the_placeholder() -> None:
    bot = FakeDraftBot(failures=[bad_request("Bad Request: drafts are off")])
    responder = _responder(FakeReplyMessage(bot=bot))
    await responder.start()
    assert responder.state is ResponderState.FAILED, "the responder did not fail"


@pytest.mark.asyncio
async def test_logs_a_failed_draft(caplog: pytest.LogCaptureFixture) -> None:
    bot = FakeDraftBot(failures=[network_error()])
    responder = _responder(FakeReplyMessage(bot=bot))
    with caplog.at_level(logging.WARNING, logger="bot_obormot.handlers.chat"):
        await responder.start()
    warning = "Could not send the answer draft for user_id=42"
    assert warning in caplog.text, "the failed draft was not logged"


@pytest.mark.asyncio
async def test_sends_no_more_drafts_after_a_failed_one() -> None:
    bot = FakeDraftBot(failures=[None, bad_request("Bad Request: rich draft")])
    responder = _responder(FakeReplyMessage(bot=bot), keepalive=0.01)
    await responder.start()
    responder.on_update("сбой")
    await _drafted(bot, 2)
    responder.on_update("после сбоя")
    count = await _count_after_pause(bot, 2)
    await responder.finish()
    expected_count = 2
    assert count == expected_count, "drafts went on after a failure"


@pytest.mark.asyncio
async def test_is_finished_after_finish() -> None:
    responder = _responder(FakeReplyMessage())
    await responder.start()
    await responder.finish()
    assert responder.state is ResponderState.FINISHED, "the responder is not finished"


@pytest.mark.asyncio
async def test_cancel_sends_the_cancellation_text_after_a_draft() -> None:
    message = FakeReplyMessage()
    responder = _responder(message)
    await responder.start()
    await responder.cancel()
    expected = ["⏹ Запрос отменён."]
    assert [text for text, _kwargs in message.answers] == expected, (
        "the cancellation text was not sent"
    )


@pytest.mark.asyncio
async def test_cancel_replies_to_the_request() -> None:
    message = FakeReplyMessage()
    responder = _responder(message)
    await responder.start()
    await responder.cancel()
    expected_message_id = 61
    reply = message.answers[0][1]["reply_parameters"]
    assert reply.message_id == expected_message_id, "the text replies elsewhere"


@pytest.mark.asyncio
async def test_cancel_sends_nothing_without_a_draft() -> None:
    message = FakeReplyMessage()
    await _responder(message).cancel()
    expected_empty: list[tuple[str, dict[str, object]]] = []
    assert message.answers == expected_empty, "a text was sent without a draft"


@pytest.mark.asyncio
async def test_cancel_sends_nothing_after_a_failed_draft() -> None:
    bot = FakeDraftBot(failures=[bad_request("Bad Request: no drafts here")])
    message = FakeReplyMessage(bot=bot)
    responder = _responder(message)
    await responder.start()
    await responder.cancel()
    expected_empty: list[tuple[str, dict[str, object]]] = []
    assert message.answers == expected_empty, "a text replaced a failed draft"


@pytest.mark.asyncio
async def test_cancel_sends_nothing_after_finish() -> None:
    message = FakeReplyMessage()
    responder = _responder(message)
    await responder.start()
    await responder.finish()
    await responder.cancel()
    expected_empty: list[tuple[str, dict[str, object]]] = []
    assert message.answers == expected_empty, "a text followed the delivered answer"


@pytest.mark.asyncio
async def test_cancel_logs_a_failed_cancellation_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    message = FakeReplyMessage(failures=[network_error()])
    responder = _responder(message)
    await responder.start()
    with caplog.at_level(logging.DEBUG, logger="bot_obormot.handlers.chat"):
        await responder.cancel()
    failure = "Could not send the cancellation text"
    assert failure in caplog.text, "the failed text was not logged"


@pytest.mark.asyncio
async def test_cancel_reraises_cancellation_of_caller() -> None:
    hold = asyncio.Event()
    hold.set()
    bot = FakeDraftBot(hold=hold)
    responder = _responder(FakeReplyMessage(bot=bot))
    await responder.start()
    hold.clear()
    responder.on_update("отмена в пути")
    await _drafted(bot, 2)
    task = asyncio.create_task(responder.cancel())
    await asyncio.wait({task}, timeout=0.05)
    task.cancel()
    hold.set()
    await asyncio.gather(task, return_exceptions=True)
    assert task.cancelled(), "cancel swallowed the cancellation of its task"


async def _think(reasoning: str, answer: str = "") -> dict[str, object]:
    bot = FakeDraftBot()
    responder = _responder(FakeReplyMessage(bot=bot))
    await responder.start()
    responder.on_update(answer)
    responder.on_reasoning(reasoning)
    await _drafted(bot, 2)
    await responder.finish()
    return bot.drafts[1][1]


@pytest.mark.asyncio
async def test_shows_the_reasoning_as_a_thinking_block() -> None:
    reasoning = "Сначала сравню 2 и 3"
    draft = await _think(reasoning)
    expected = InputRichMessage(blocks=[InputRichBlockThinking(text=reasoning)])
    assert draft["rich_message"] == expected, "the reasoning is not a thinking block"


@pytest.mark.asyncio
async def test_keeps_the_markup_of_the_reasoning_as_text() -> None:
    reasoning = "<b>не жирно</b> и **не это** [ссылка](https://e.org)"
    draft = await _think(reasoning)
    block = draft["rich_message"].blocks[0]
    assert block.text == reasoning, "the reasoning was turned into markup"


@pytest.mark.asyncio
async def test_shows_the_answer_instead_of_the_reasoning() -> None:
    answer = "Ответ: 5 яблок"
    draft = await _think("пересчитываю яблоки", answer)
    assert draft["rich_message"].markdown == answer, "the reasoning hid the answer"


@pytest.mark.asyncio
async def test_shows_a_long_reasoning_by_its_end() -> None:
    ending = "значит, ответ 17"
    draft = await _think("мысль " * 7000 + ending)
    text = draft["rich_message"].blocks[0].text
    assert text.endswith(ending), "the end of the reasoning is not shown"


@pytest.mark.asyncio
async def test_shows_a_long_reasoning_up_to_the_rich_message_limit() -> None:
    draft = await _think("рассуждение " * 4000)
    text = draft["rich_message"].blocks[0].text
    assert len(text) <= MAX_RICH_MESSAGE_LENGTH, "the reasoning is over the limit"


@pytest.mark.asyncio
async def test_marks_a_cut_reasoning_with_an_ellipsis() -> None:
    draft = await _think("шаг " * 9000)
    text = draft["rich_message"].blocks[0].text
    assert text.startswith("…"), "a cut reasoning does not show the cut"


@pytest.mark.asyncio
async def test_shows_the_placeholder_for_a_blank_reasoning() -> None:
    draft = await _think(" \n\t ")
    expected = ""
    assert draft["text"] == expected, "a blank reasoning replaced the placeholder"


@pytest.mark.asyncio
async def test_sends_no_reasoning_draft_after_a_failed_one() -> None:
    bot = FakeDraftBot(failures=[None, bad_request("Bad Request: thinking off")])
    responder = _responder(FakeReplyMessage(bot=bot), keepalive=0.01)
    await responder.start()
    responder.on_reasoning("первая мысль")
    await _drafted(bot, 2)
    responder.on_reasoning("вторая мысль")
    count = await _count_after_pause(bot, 2)
    await responder.finish()
    expected_count = 2
    assert count == expected_count, "reasoning drafts went on after a failure"
