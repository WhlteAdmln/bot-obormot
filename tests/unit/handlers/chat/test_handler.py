# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Characterization tests for the package-based chat handler.

The handler dependencies are replaced on the real handler module so these
tests focus on ordering, stream lifecycle, cancellation, and task cleanup
without requiring a running Telegram/LLM service.
"""

import asyncio
import contextlib
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from aiogram.types import Chat, InputRichMessage, MessageGenerationStopped

from bot_obormot.fsm.temporary_messages import TemporaryMessages
from bot_obormot.handlers.chat import handler as handler_module
from bot_obormot.handlers.chat.texts import CONTEXT_UNKNOWN_NOTICE
from bot_obormot.services.arrival import ArrivalOrder
from bot_obormot.services.chat.aggregation import AggregatedText
from bot_obormot.services.chat.aggregation.media_group import MediaGroupCollector
from bot_obormot.services.chat.pipeline import ChatAnswer, Generation
from bot_obormot.services.media import MediaSlots
from bot_obormot.services.telegram.limit import FileLimit
from bot_obormot.settings import Settings
from tests.support.chat_handler import RecordingAggregator, RecordingUserLocks
from tests.support.chat_streaming import FakeDraftBot, bad_request, single_answer
from tests.support.fsm import FakeFSMContext
from tests.support.settings import make_settings


def _create_chat_handler_state() -> SimpleNamespace:
    calls: list[object] = []
    user_locks = RecordingUserLocks(calls)
    aggregator = RecordingAggregator(calls)
    return SimpleNamespace(
        calls=calls,
        typing_started=asyncio.Event(),
        typing_stopped=asyncio.Event(),
        lock_entered=user_locks.entered,
        user_locks=user_locks,
        error_calls=[],
        pipeline=SimpleNamespace(),
        typing_stopped_in_processing=None,
        aggregator=aggregator,
        arrival_order=ArrivalOrder(5.0),
        chat_runtime=handler_module.ChatRuntime(
            message_aggregator=aggregator,
            media_groups=MediaGroupCollector(window=0.05),
            user_locks=user_locks,
            limit=FileLimit(20),
            media_slots=MediaSlots(),
            settings=make_settings(),
        ),
        llm_client=object(),
        database=object(),
        prepare_args=[],
        album_items=[],
        album_limits=[],
        inspected_limits=[],
        process_kwargs=[],
        fsm=FakeFSMContext(),
    )


def _patch_input_stubs(
    monkeypatch: pytest.MonkeyPatch,
    state: SimpleNamespace,
) -> None:
    calls = state.calls

    def log_incoming(_message: object) -> None:
        calls.append("log")

    def inspect(_message: object, *, limit: FileLimit) -> SimpleNamespace:
        calls.append("inspect")
        state.inspected_limits.append(limit)
        return SimpleNamespace(
            has_content=True,
            has_text=True,
            has_media=False,
            has_audio=False,
            has_document=False,
        )

    async def prepare(
        _message: object,
        _info: object,
        text_override: str | None = None,
        settings: Settings | None = None,
        *,
        downloader: object,
        media_slots: object,
    ) -> SimpleNamespace:
        state.prepare_args.extend([downloader, media_slots, settings])
        calls.append(("prepare", text_override))
        await asyncio.sleep(0)
        return SimpleNamespace(
            user_content="prepared user content",
            saved_user_text="saved user text",
            image_bytes=None,
        )

    async def prepare_album(
        messages: tuple[Message, ...], *, limit: FileLimit, **_kwargs: object
    ) -> SimpleNamespace:
        state.album_items.append([message.message_id for message in messages])
        state.album_limits.append(limit)
        return SimpleNamespace(
            user_content="prepared album content",
            saved_user_text="saved album text",
            image_bytes=None,
        )

    monkeypatch.setattr(handler_module, "log_incoming_message", log_incoming)
    monkeypatch.setattr(handler_module, "prepare_album", prepare_album)
    monkeypatch.setattr(handler_module, "inspect_message", inspect)
    monkeypatch.setattr(handler_module, "prepare_message", prepare)


def _patch_typing_stub(
    monkeypatch: pytest.MonkeyPatch,
    typing_started: asyncio.Event,
    typing_stopped: asyncio.Event,
) -> None:
    async def keep_typing(_message: object) -> None:
        typing_started.set()
        try:
            await asyncio.Future()
        except asyncio.CancelledError:
            typing_stopped.set()
            raise

    monkeypatch.setattr(handler_module, "keep_typing", keep_typing)


def _patch_processing_stubs(
    monkeypatch: pytest.MonkeyPatch,
    state: SimpleNamespace,
) -> None:
    async def process_chat(**kwargs: object) -> object:
        state.calls.append("process")
        state.process_kwargs.append(kwargs)
        process = state.pipeline.process
        return await process(kwargs)

    state.pipeline.process = lambda _kwargs: None
    monkeypatch.setattr(handler_module, "process_chat", process_chat)


def _patch_reporting_stubs(
    monkeypatch: pytest.MonkeyPatch,
    state: SimpleNamespace,
) -> None:
    async def handle_error(**kwargs: object) -> None:
        state.error_calls.append(kwargs)

    monkeypatch.setattr(handler_module, "handle_chat_error", handle_error)


@pytest.fixture(name="state")
def fixture_state(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Replace the chat handler dependencies and expose the recorded state."""
    result = _create_chat_handler_state()
    _patch_input_stubs(monkeypatch, result)
    _patch_typing_stub(monkeypatch, result.typing_started, result.typing_stopped)
    _patch_processing_stubs(monkeypatch, result)
    _patch_reporting_stubs(monkeypatch, result)
    return result


class Message:
    """Message."""

    entities = None
    rich_message = None
    forward_origin = None
    date = datetime(2026, 1, 1, tzinfo=UTC)

    def __init__(
        self,
        text: str = "Как дела, бот?",
        user_id: int = 7,
        message_id: int | None = None,
        media_group_id: str | None = None,
        bot: FakeDraftBot | None = None,
    ) -> None:
        """Initializes the test double."""
        self.text = text
        self.media_group_id = media_group_id
        self.from_user = SimpleNamespace(id=user_id)
        self.message_id = message_id
        self.chat = SimpleNamespace(id=user_id)
        self.answers = []
        self.bot = bot or FakeDraftBot()

    async def answer(self, text: str, **kwargs: object) -> SimpleNamespace:
        """Answer."""
        self.answers.append((text, kwargs))
        return SimpleNamespace(text=text, message_id=4200 + len(self.answers))

    async def answer_rich(
        self, rich_message: InputRichMessage, **kwargs: object
    ) -> SimpleNamespace:
        """Record a rich answer by its Markdown, with the rich message in kwargs."""
        self.answers.append(
            (rich_message.markdown or "", {"rich_message": rich_message, **kwargs})
        )
        return SimpleNamespace(text=rich_message.markdown)


async def _handle(state: SimpleNamespace, message: Message) -> None:
    """Run the handler with the recorded collaborators of the state."""
    await handler_module.handle_message(
        message,
        llm_client=state.llm_client,
        database=state.database,
        chat_runtime=state.chat_runtime,
        arrival=state.arrival_order.enter(message.from_user.id),
        state=state.fsm,
    )


async def _answer_short(state: SimpleNamespace, message: Message, answer: str) -> None:
    """Handle a message whose pipeline returns a short answer without streaming."""

    async def process(_kwargs: object) -> ChatAnswer:
        return ChatAnswer(answer, context_unknown=False)

    state.pipeline.process = process
    await _handle(state, message)


async def _answer_streamed(
    state: SimpleNamespace, message: Message, final: str
) -> None:
    """Handle a message whose pipeline streams two updates, then answers."""

    async def process(kwargs: dict[str, Generation]) -> ChatAnswer:
        state.typing_stopped_in_processing = state.typing_stopped.is_set()
        kwargs["generation"].on_update("A" * 300)
        kwargs["generation"].on_update("B" * 300)
        return ChatAnswer(final, context_unknown=False)

    state.pipeline.process = process
    await _handle(state, message)


async def _answer_without_history(
    state: SimpleNamespace, message: Message, answer: str
) -> None:
    """Handle a message whose pipeline answers without a known context size."""

    async def process(_kwargs: object) -> ChatAnswer:
        return ChatAnswer(answer, context_unknown=True)

    state.pipeline.process = process
    await _handle(state, message)


async def _cancel_after_update(state: SimpleNamespace, message: Message) -> None:
    """Handle a message whose pipeline streams once and is then cancelled."""

    async def process(kwargs: dict[str, Generation]) -> None:
        kwargs["generation"].on_update("X" * 300)
        raise asyncio.CancelledError

    state.pipeline.process = process
    with pytest.raises(asyncio.CancelledError):
        await _handle(state, message)


async def _answer_stopped(
    state: SimpleNamespace, message: Message, generated: str
) -> None:
    """Handle a message whose draft the user stops while the model writes."""

    async def process(kwargs: dict[str, Generation]) -> ChatAnswer:
        async with kwargs["generation"].stop.guard():
            await handler_module.handle_stop(
                MessageGenerationStopped(
                    chat=Chat(id=message.chat.id, type="private"),
                    draft_id=message.bot.drafts[0][1]["draft_id"],
                ),
                chat_runtime=state.chat_runtime,
            )
            await asyncio.Future()
        return ChatAnswer(generated, context_unknown=False)

    state.pipeline.process = process
    await asyncio.wait_for(_handle(state, message), timeout=2)


async def _fail_processing(state: SimpleNamespace, message: Message) -> None:
    """Handle a message whose pipeline fails before any update."""

    async def process(_kwargs: object) -> None:
        msg = "pipeline failed"
        raise RuntimeError(msg)

    state.pipeline.process = process
    await _handle(state, message)


async def _lose_llm_connection(state: SimpleNamespace, message: Message) -> None:
    """Handle a message whose LLM connection breaks after one streamed update."""

    async def process(kwargs: dict[str, Generation]) -> None:
        kwargs["generation"].on_update("S" * 300)
        msg = "llama-server stopped"
        raise ConnectionError(msg)

    state.pipeline.process = process
    await _handle(state, message)


async def _break_drafts(state: SimpleNamespace, user_id: int, final: str) -> Message:
    """Handle a streamed answer while Telegram rejects the draft."""
    bot = FakeDraftBot(failures=[bad_request("Bad Request: drafts are off")])
    message = Message(user_id=user_id, bot=bot)
    await _answer_streamed(state, message, final)
    return message


async def _fail_delivery(
    state: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
    message: Message,
    error: BaseException,
) -> None:
    """Handle a streamed answer whose final delivery raises the given error."""

    async def broken_delivery(**_kwargs: object) -> None:
        raise error

    monkeypatch.setattr(handler_module, "deliver_final_response", broken_delivery)
    await _answer_streamed(state, message, "Сохранённый ответ")


@pytest.mark.asyncio
async def test_handler_passes_user_id_to_processing(state: SimpleNamespace) -> None:
    user_id = 7
    await _answer_short(state, Message(user_id=user_id), "ответ про id")
    received = state.process_kwargs[0]["chat_input"].user_id
    assert received == user_id, "processing got another user id"


@pytest.mark.asyncio
async def test_handler_passes_prepared_content_to_processing(
    state: SimpleNamespace,
) -> None:
    expected_user_content = "prepared user content"
    await _answer_short(state, Message(text="контент"), "ответ про контент")
    received = state.process_kwargs[0]["chat_input"].user_content
    assert received == expected_user_content, "processing got unprepared content"


@pytest.mark.asyncio
async def test_handler_passes_runtime_and_settings_to_prepare_message(
    state: SimpleNamespace,
) -> None:
    runtime = state.chat_runtime
    expected = [id(runtime.downloader), id(runtime.media_slots), id(runtime.settings)]
    await _answer_short(state, Message(text="подготовка"), "ответ о подготовке")
    received = [id(argument) for argument in state.prepare_args]
    assert received == expected, "prepare_message got other collaborators"


@pytest.mark.asyncio
async def test_handler_inspects_the_message_within_the_runtime_limit(
    state: SimpleNamespace,
) -> None:
    await _answer_short(state, Message(text="лимит файла"), "ответ о лимите")
    expected = [id(state.chat_runtime.limit)]
    actual = [id(limit) for limit in state.inspected_limits]
    assert actual == expected, "the message was inspected with another file limit"


@pytest.mark.asyncio
async def test_router_handler_passes_given_runtime_to_prepare_message(
    state: SimpleNamespace,
) -> None:
    runtime = state.chat_runtime
    expected = [id(runtime.downloader), id(runtime.media_slots)]
    router = handler_module.create_router(runtime)
    callback = router.message.handlers[0].callback
    await callback(
        Message(text="через роутер", user_id=58),
        llm_client=state.llm_client,
        database=state.database,
        arrival=state.arrival_order.enter(58),
        state=state.fsm,
    )
    received = [id(argument) for argument in state.prepare_args[:2]]
    assert received == expected, "the router handler got another runtime"


@pytest.mark.asyncio
async def test_handler_sends_short_answer_without_streaming(
    state: SimpleNamespace,
) -> None:
    answer = "короткий ответ"
    expected_answers: list[tuple[str, dict[str, object]]] = [
        (answer, {"rich_message": InputRichMessage(markdown=answer)})
    ]
    message = Message()
    await _answer_short(state, message, answer)
    assert message.answers == expected_answers, "the short answer was not sent once"


@pytest.mark.asyncio
async def test_handler_preserves_order_before_preparing_the_message(
    state: SimpleNamespace,
) -> None:
    expected_calls = [
        "log",
        "inspect",
        "aggregate",
        "lock-enter",
        ("prepare", "входящий текст"),
    ]
    await _answer_short(state, Message(user_id=31), "порядок")
    assert state.calls[:5] == expected_calls, "steps before preparing are reordered"


@pytest.mark.asyncio
async def test_handler_processes_after_preparing_the_message(
    state: SimpleNamespace,
) -> None:
    prepare_call = ("prepare", "входящий текст")
    await _answer_short(state, Message(user_id=44), "после подготовки")
    process_index = state.calls.index("process")
    prepare_index = state.calls.index(prepare_call)
    assert process_index > prepare_index, "processing ran before preparing"


@pytest.mark.asyncio
async def test_handler_starts_typing_for_short_answer(state: SimpleNamespace) -> None:
    await _answer_short(state, Message(user_id=52), "печатает")
    assert state.typing_started.is_set(), "the typing indicator did not start"


@pytest.mark.asyncio
async def test_handler_stops_typing_after_short_answer(state: SimpleNamespace) -> None:
    await _answer_short(state, Message(user_id=63), "перестал печатать")
    assert state.typing_stopped.is_set(), "the typing indicator kept running"


@pytest.mark.asyncio
async def test_handler_releases_user_lock_last_after_short_answer(
    state: SimpleNamespace,
) -> None:
    expected_last_call = "lock-exit"
    await _answer_short(state, Message(user_id=78), "замок")
    assert state.calls[-1] == expected_last_call, "the user lock was not released last"


@pytest.mark.asyncio
async def test_handler_shows_the_placeholder_draft(state: SimpleNamespace) -> None:
    message = Message(user_id=81)
    await _answer_streamed(state, message, "Итоговый ответ")
    expected = ("send_message_draft", "")
    name, kwargs = message.bot.drafts[0]
    actual = (name, kwargs["text"])
    assert actual == expected, "the placeholder draft was not shown"


@pytest.mark.asyncio
async def test_handler_sends_the_streamed_answer_as_a_new_message(
    state: SimpleNamespace,
) -> None:
    final = "Итоговый ответ"
    expected_answers: list[tuple[str, dict[str, object]]] = [
        (final, {"rich_message": InputRichMessage(markdown=final)})
    ]
    message = Message(user_id=82)
    await _answer_streamed(state, message, final)
    assert message.answers == expected_answers, "the answer was not sent once"


@pytest.mark.asyncio
async def test_handler_delivers_the_text_generated_before_the_stop(
    state: SimpleNamespace,
) -> None:
    generated = "Половина ответа про **WAL**"
    message = Message(user_id=83)
    await _answer_stopped(state, message, generated)
    assert message.answers[0][0] == generated, "the stopped text was not delivered"


@pytest.mark.asyncio
async def test_handler_sends_the_stopped_note_after_the_stopped_answer(
    state: SimpleNamespace,
) -> None:
    note = ("⏹ Ответ остановлен.", {})
    message = Message(user_id=84)
    await _answer_stopped(state, message, "Начало ответа")
    assert message.answers[-1] == note, "the stopped answer has no note"


@pytest.mark.asyncio
async def test_handler_sends_nothing_for_an_answer_stopped_before_its_text(
    state: SimpleNamespace,
) -> None:
    message = Message(user_id=85)
    await _answer_stopped(state, message, "")
    expected_empty: list[tuple[str, dict[str, object]]] = []
    assert message.answers == expected_empty, "an answer without text was sent"


@pytest.mark.asyncio
async def test_handler_stops_typing_once_the_draft_is_shown(
    state: SimpleNamespace,
) -> None:
    await _answer_streamed(state, Message(user_id=83), "Черновик виден")
    assert state.typing_stopped_in_processing, "typing ran beside the draft"


@pytest.mark.asyncio
async def test_handler_keeps_typing_when_the_draft_fails(
    state: SimpleNamespace,
) -> None:
    await _break_drafts(state, 85, "Без черновика")
    assert not state.typing_stopped_in_processing, "typing stopped without a draft"


@pytest.mark.asyncio
async def test_handler_preserves_final_answer_after_draft_failure(
    state: SimpleNamespace,
) -> None:
    final = "Финальный ответ не должен потеряться"
    expected_answers: list[tuple[str, dict[str, object]]] = [
        (final, {"rich_message": InputRichMessage(markdown=final)})
    ]
    message = await _break_drafts(state, 121, final)
    assert message.answers == expected_answers, "the final answer was lost"


@pytest.mark.asyncio
async def test_handler_stops_typing_after_draft_failure(
    state: SimpleNamespace,
) -> None:
    await _break_drafts(state, 122, "Ответ после сбоя")
    assert state.typing_stopped.is_set(), "the typing indicator kept running"


@pytest.mark.asyncio
async def test_handler_stops_typing_after_streamed_answer(
    state: SimpleNamespace,
) -> None:
    await _answer_streamed(state, Message(user_id=84), "Стрим закончен")
    assert state.typing_stopped.is_set(), "the typing indicator kept running"


@pytest.mark.asyncio
async def test_handler_cancellation_replaces_the_draft_with_a_text(
    state: SimpleNamespace,
) -> None:
    expected = "⏹ Запрос отменён."
    message = Message(user_id=91)
    await _cancel_after_update(state, message)
    assert message.answers[-1][0] == expected, "the cancellation text was not sent"


@pytest.mark.asyncio
async def test_handler_cancellation_happens_after_typing_started(
    state: SimpleNamespace,
) -> None:
    await _cancel_after_update(state, Message(user_id=92))
    assert state.typing_started.is_set(), "the typing indicator did not start"


@pytest.mark.asyncio
async def test_handler_cancellation_cleans_typing_task(state: SimpleNamespace) -> None:
    await _cancel_after_update(state, Message(user_id=93))
    assert state.typing_stopped.is_set(), "the typing task was not cancelled"


@pytest.mark.asyncio
async def test_handler_cancellation_releases_user_lock_last(
    state: SimpleNamespace,
) -> None:
    expected_last_call = "lock-exit"
    await _cancel_after_update(state, Message(user_id=94))
    assert state.calls[-1] == expected_last_call, "the user lock was not released last"


@pytest.mark.asyncio
async def test_handler_stops_after_aggregating_a_continuation(
    state: SimpleNamespace,
) -> None:
    expected_calls = ["log", "inspect", "aggregate"]
    state.aggregator.result = None
    await _handle(state, Message(text="продолжение"))
    assert state.calls == expected_calls, "the handler went on after aggregation"


@pytest.mark.asyncio
async def test_handler_takes_the_user_lock_before_the_text_is_aggregated(
    state: SimpleNamespace,
) -> None:
    state.aggregator.delayed = True
    task = asyncio.create_task(_handle(state, Message(text="начало длинного текста")))
    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(state.lock_entered.wait(), timeout=1)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    assert state.lock_entered.is_set(), "the user lock waited for the aggregation"


@pytest.mark.asyncio
async def test_handler_does_not_lock_user_for_aggregated_continuation(
    state: SimpleNamespace,
) -> None:
    state.aggregator.result = None
    await _handle(state, Message(text="хвост сообщения"))
    assert not state.lock_entered.is_set(), "the user lock was taken"


@pytest.mark.asyncio
async def test_handler_sends_no_answer_for_aggregated_continuation(
    state: SimpleNamespace,
) -> None:
    expected_empty: list[tuple[str, dict[str, object]]] = []
    message = Message(text="ещё кусок")
    state.aggregator.result = None
    await _handle(state, message)
    assert message.answers == expected_empty, "an answer was sent for a continuation"


@pytest.mark.asyncio
async def test_handler_waits_for_an_earlier_message_before_aggregating(
    state: SimpleNamespace,
) -> None:
    aggregation = "aggregate"
    earlier = state.arrival_order.enter(31)
    state.aggregator.result = None
    handling = asyncio.create_task(_handle(state, Message(text="вторая", user_id=31)))
    await asyncio.wait({handling}, timeout=0.05)
    calls = list(state.calls)
    earlier.release()
    await handling
    assert aggregation not in calls, "the handler aggregated before an earlier message"


@pytest.mark.asyncio
async def test_handler_releases_its_turn_after_aggregating_a_continuation(
    state: SimpleNamespace,
) -> None:
    state.aggregator.result = None
    await _handle(state, Message(text="продолжение", user_id=64))
    later = asyncio.create_task(state.arrival_order.enter(64).wait())
    done, _ = await asyncio.wait({later}, timeout=1)
    assert later in done, "the handler kept its turn after aggregating"


@pytest.mark.asyncio
async def test_handler_tells_user_to_wait_when_pending_limit_is_reached(
    state: SimpleNamespace,
) -> None:
    expected_answers: list[tuple[str, dict[str, object]]] = [
        ("⏳ Я ещё обрабатываю твои предыдущие сообщения. Подожди немного.", {})
    ]
    message = Message(user_id=101)
    state.user_locks.pending_count = 3
    await _handle(state, message)
    assert message.answers == expected_answers, "the user was not told to wait"


@pytest.mark.asyncio
async def test_handler_does_not_lock_user_when_pending_limit_is_reached(
    state: SimpleNamespace,
) -> None:
    lock_event = "lock-enter"
    state.user_locks.pending_count = 4
    await _handle(state, Message(user_id=102))
    assert lock_event not in state.calls, "the user lock was taken over the limit"


@pytest.mark.asyncio
async def test_handler_does_not_type_when_pending_limit_is_reached(
    state: SimpleNamespace,
) -> None:
    state.user_locks.pending_count = 3
    await _handle(state, Message(user_id=103))
    assert not state.typing_started.is_set(), "typing started over the limit"


@pytest.mark.asyncio
async def test_handler_routes_processing_error_to_central_handler_once(
    state: SimpleNamespace,
) -> None:
    expected_count = 1
    await _fail_processing(state, Message(user_id=111))
    assert len(state.error_calls) == expected_count, "the error was not routed once"


@pytest.mark.asyncio
async def test_handler_passes_message_to_error_handler(state: SimpleNamespace) -> None:
    message = Message(user_id=112)
    await _fail_processing(state, message)
    received = state.error_calls[0]["message"]
    assert received is message, "the error handler got another message"


@pytest.mark.asyncio
async def test_handler_passes_user_id_to_error_handler(state: SimpleNamespace) -> None:
    user_id = 113
    await _fail_processing(state, Message(user_id=user_id))
    received = state.error_calls[0]["user_id"]
    assert received == user_id, "the error handler got another user id"


@pytest.mark.asyncio
async def test_handler_passes_processing_error_to_error_handler(
    state: SimpleNamespace,
) -> None:
    await _fail_processing(state, Message(user_id=114))
    error = state.error_calls[0]["error"]
    assert isinstance(error, RuntimeError), "the error handler got another error"


@pytest.mark.asyncio
async def test_handler_stops_typing_after_processing_error(
    state: SimpleNamespace,
) -> None:
    await _fail_processing(state, Message(user_id=115))
    assert state.typing_stopped.is_set(), "the typing indicator kept running"


@pytest.mark.asyncio
async def test_handler_routes_llm_connection_loss_once(state: SimpleNamespace) -> None:
    expected_count = 1
    await _lose_llm_connection(state, Message(user_id=131))
    assert len(state.error_calls) == expected_count, "the error was not routed once"


@pytest.mark.asyncio
async def test_handler_passes_message_on_llm_connection_loss(
    state: SimpleNamespace,
) -> None:
    message = Message(user_id=132)
    await _lose_llm_connection(state, message)
    received = state.error_calls[0]["message"]
    assert received is message, "the error handler got another message"


@pytest.mark.asyncio
async def test_handler_passes_connection_error_on_llm_connection_loss(
    state: SimpleNamespace,
) -> None:
    await _lose_llm_connection(state, Message(user_id=134))
    error = state.error_calls[0]["error"]
    assert isinstance(error, ConnectionError), "the error handler got another error"


@pytest.mark.asyncio
async def test_handler_stops_typing_after_llm_connection_loss(
    state: SimpleNamespace,
) -> None:
    await _lose_llm_connection(state, Message(user_id=135))
    assert state.typing_stopped.is_set(), "the typing indicator kept running"


@pytest.mark.asyncio
async def test_handler_sends_markdown_answer_unchanged(
    state: SimpleNamespace,
) -> None:
    answer = "**ответ** | и таблица |"
    message = Message(message_id=11)
    await _answer_short(state, message, answer)
    text, _kwargs = single_answer(message)
    assert text == answer, "the Markdown of the answer was changed"


@pytest.mark.asyncio
async def test_handler_sends_the_answer_as_a_rich_message(
    state: SimpleNamespace,
) -> None:
    answer = "## жирный"
    message = Message(message_id=12)
    await _answer_short(state, message, answer)
    _text, kwargs = single_answer(message)
    assert kwargs["rich_message"].markdown == answer, "the answer is not rich"


@pytest.mark.asyncio
async def test_handler_replies_to_the_incoming_message(
    state: SimpleNamespace,
) -> None:
    expected_message_id = 14
    message = Message(message_id=expected_message_id)
    await _answer_short(state, message, "**ответ на сообщение**")
    _text, kwargs = single_answer(message)
    reply_to = kwargs["reply_parameters"].message_id
    assert reply_to == expected_message_id, "the answer replies to another message"


@pytest.mark.asyncio
async def test_handler_allows_sending_without_reply(state: SimpleNamespace) -> None:
    message = Message(message_id=15)
    await _answer_short(state, message, "**без ответа**")
    _text, kwargs = single_answer(message)
    allowed = kwargs["reply_parameters"].allow_sending_without_reply
    assert allowed is True, "the answer fails when the original is gone"


async def _answer_aggregated(state: SimpleNamespace) -> Message:
    """Answer an aggregated text whose last part is another message."""
    first = Message(message_id=11)
    last = Message(message_id=13)
    state.aggregator.result = AggregatedText("первая\nтретья", last)
    await _answer_short(state, first, "ответ")
    return first


@pytest.mark.asyncio
async def test_handler_sends_plain_answer_for_aggregated_messages(
    state: SimpleNamespace,
) -> None:
    expected_text = "ответ"
    first = await _answer_aggregated(state)
    text, _kwargs = single_answer(first)
    assert text == expected_text, "the aggregated answer text changed"


@pytest.mark.asyncio
async def test_handler_sends_plain_answer_without_parse_mode(
    state: SimpleNamespace,
) -> None:
    parse_mode_field = "parse_mode"
    first = await _answer_aggregated(state)
    _text, kwargs = single_answer(first)
    assert parse_mode_field not in kwargs, "a plain answer got a parse mode"


@pytest.mark.asyncio
async def test_handler_replies_to_the_last_aggregated_message(
    state: SimpleNamespace,
) -> None:
    expected_message_id = 13
    first = await _answer_aggregated(state)
    _text, kwargs = single_answer(first)
    reply_to = kwargs["reply_parameters"].message_id
    assert reply_to == expected_message_id, "the answer replies to another message"


@pytest.mark.asyncio
async def test_handler_sends_no_cancellation_text_when_delivery_is_cancelled(
    state: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cancelled = "⏹ Запрос отменён."
    message = Message(user_id=142)
    error = asyncio.CancelledError()
    with pytest.raises(asyncio.CancelledError):
        await _fail_delivery(state, monkeypatch, message, error)
    texts = [text for text, _kwargs in message.answers]
    assert cancelled not in texts, "the delivery was marked as cancelled"


async def _answer_album(state: SimpleNamespace, message_ids: list[int]) -> Message:
    """Handle the items of one album together and return the first that arrived."""

    async def process(_kwargs: object) -> ChatAnswer:
        return ChatAnswer("ответ на альбом", context_unknown=False)

    state.pipeline.process = process
    items = [
        Message(message_id=index, media_group_id="альбом-9") for index in message_ids
    ]
    await asyncio.wait_for(
        asyncio.gather(*(_handle(state, item) for item in items)), timeout=2
    )
    return items[0]


@pytest.mark.asyncio
async def test_handler_answers_an_album_with_one_request(
    state: SimpleNamespace,
) -> None:
    await _answer_album(state, [31, 32, 33, 34, 35])
    expected = 1
    assert len(state.process_kwargs) == expected, "the album got several requests"


@pytest.mark.asyncio
async def test_handler_prepares_the_album_items_in_album_order(
    state: SimpleNamespace,
) -> None:
    await _answer_album(state, [21, 20, 22])
    expected = [[20, 21, 22]]
    assert state.album_items == expected, "the album items were prepared out of order"


@pytest.mark.asyncio
async def test_handler_prepares_the_album_within_the_runtime_limit(
    state: SimpleNamespace,
) -> None:
    await _answer_album(state, [63, 62])
    expected = [id(state.chat_runtime.limit)]
    actual = [id(limit) for limit in state.album_limits]
    assert actual == expected, "the album was prepared with another file limit"


@pytest.mark.asyncio
async def test_handler_replies_to_the_first_album_item(
    state: SimpleNamespace,
) -> None:
    owner = await _answer_album(state, [41, 40])
    _text, kwargs = single_answer(owner)
    reply_to = kwargs["reply_parameters"].message_id
    expected_message_id = 40
    assert reply_to == expected_message_id, "the album answer replies to another item"


@pytest.mark.asyncio
async def test_handler_answers_a_single_photo_without_collecting_it(
    state: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def inspect(_message: object, **_kwargs: object) -> SimpleNamespace:
        return SimpleNamespace(
            has_content=True,
            has_text=False,
            has_media=True,
            has_audio=False,
            has_document=False,
        )

    monkeypatch.setattr(handler_module, "inspect_message", inspect)
    await _answer_short(state, Message(text="", message_id=88), "ответ про фото")
    collected, prepared = "aggregate", ("prepare", None)
    steps = [call for call in state.calls if call in {collected, prepared}]
    expected = [prepared]
    assert steps == expected, "a single photo was collected or got a text"


@pytest.mark.parametrize(
    ("shown", "expected"), [(True, True), (False, False)], ids=["on", "off"]
)
@pytest.mark.asyncio
async def test_handler_follows_the_reasoning_only_when_it_is_shown(
    state: SimpleNamespace, *, shown: bool, expected: bool
) -> None:
    state.chat_runtime = replace(
        state.chat_runtime, settings=make_settings(LLM_SHOW_REASONING=shown)
    )
    await _answer_short(state, Message(user_id=318), "Готово, 3 шага")
    followed = state.process_kwargs[0]["generation"].on_reasoning is not None
    assert followed is expected, "the reasoning setting was ignored"


@pytest.mark.asyncio
async def test_handler_sends_the_unknown_context_notice_after_the_answer(
    state: SimpleNamespace,
) -> None:
    message = Message(text="сколько лап у паука?", user_id=8123)
    await _answer_without_history(state, message, "Восемь лап")
    texts = [text for text, _kwargs in message.answers]
    expected = ["Восемь лап", CONTEXT_UNKNOWN_NOTICE]
    assert texts == expected, "the notice did not follow the answer"


@pytest.mark.asyncio
async def test_handler_keeps_the_unknown_context_notice_for_deletion(
    state: SimpleNamespace,
) -> None:
    message = Message(text="какой сегодня день?", user_id=8124)
    await _answer_without_history(state, message, "Вторник")
    expected_ids = [4202]
    ids = await TemporaryMessages(state.fsm).take()
    assert ids == expected_ids, "the next message would not delete the notice"


@pytest.mark.asyncio
async def test_handler_sends_no_notice_for_a_known_context_size(
    state: SimpleNamespace,
) -> None:
    message = Message(text="столица Перу?", user_id=8125)
    await _answer_short(state, message, "Лима")
    texts = [text for text, _kwargs in message.answers]
    assert CONTEXT_UNKNOWN_NOTICE not in texts, "a known size got the notice"


@pytest.mark.asyncio
async def test_handler_sends_no_notice_for_an_empty_answer(
    state: SimpleNamespace,
) -> None:
    message = Message(text="остановлено сразу", user_id=8126)
    await _answer_without_history(state, message, "")
    expected_empty: list[tuple[str, dict[str, object]]] = []
    assert message.answers == expected_empty, "an empty answer got the notice"
