# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for chat pipeline and handler-to-pipeline timestamp propagation."""

import logging
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from bot_obormot.errors import (
    LLMEmptyResponseError,
)
from bot_obormot.services.chat import pipeline as chat_pipeline
from bot_obormot.services.chat.aggregation import AggregatedText
from bot_obormot.services.chat.stopping import GenerationStop
from tests.support.chat_pipeline import FakePipelineDatabase, FakePipelineLLM
from tests.unit.handlers.chat.test_handler import (
    Message,
    _answer_short,
    fixture_state,
)


async def _run(
    database: FakePipelineDatabase,
    llm: FakePipelineLLM,
    **options: object,
) -> chat_pipeline.ChatAnswer:
    return await chat_pipeline.process_chat(
        chat_input=chat_pipeline.ChatInput(
            user_id=options.pop("user_id", 77),
            user_content="вход",
            saved_user_text=options.pop("saved_user_text", "вход"),
            message_date=options.pop(
                "message_date", datetime(2026, 12, 16, 13, 40, tzinfo=UTC)
            ),
            media=options.pop("media", None),
        ),
        generation=chat_pipeline.Generation(
            stop=options.pop("stop", GenerationStop()),
            on_update=options.pop("on_update", None),
            on_reasoning=options.pop("on_reasoning", None),
        ),
        dependencies=chat_pipeline.ChatPipelineDependencies(
            llm_client=llm,
            database=database,
        ),
        **options,
    )


@pytest.mark.asyncio
async def test_puts_the_message_timestamp_in_the_system_prompt_only() -> None:
    timestamp = datetime(2026, 12, 16, 13, 40, 30, tzinfo=UTC)
    llm = FakePipelineLLM(["ответ"])
    await _run(FakePipelineDatabase(), llm, message_date=timestamp)
    actual = (
        llm.fit_arguments["system_prompt"],
        llm.fit_arguments["user_message"],
    )
    expected = (
        (
            "system\n\nCurrent incoming Telegram message timestamp (UTC): "
            "2026-12-16T13:40:30+00:00"
        ),
        "вход",
    )
    assert actual == expected, "the timestamp must be system metadata"


@pytest.mark.asyncio
async def test_returns_the_joined_streamed_response() -> None:
    chunks = ["ответ", " готов"]
    expected = "ответ готов"
    result = await _run(FakePipelineDatabase(), FakePipelineLLM(chunks))
    assert result.text == expected, "the pipeline must join the streamed chunks"


@pytest.mark.asyncio
async def test_reports_the_accumulated_text_after_every_chunk() -> None:
    chunks = ["Ёж", " бежит"]
    updates: list[str] = []

    def on_update(text: str) -> None:
        updates.append(text)

    await _run(FakePipelineDatabase(), FakePipelineLLM(chunks), on_update=on_update)
    expected = ["Ёж", "Ёж бежит"]
    assert updates == expected, "every update must carry the accumulated text"


@pytest.mark.asyncio
async def test_persists_the_saved_user_text_with_the_response_and_media() -> None:
    user_id = 4031
    saved = "сохранённый вход"
    media = [b"\x89PNG-bytes"]
    database = FakePipelineDatabase()
    await _run(
        database,
        FakePipelineLLM(["ответ"]),
        user_id=user_id,
        saved_user_text=saved,
        media=media,
    )
    expected = [("save", (user_id, saved, "ответ"), {"media": media})]
    assert database.calls_named("save") == expected, "the exchange must be saved"


@pytest.mark.asyncio
async def test_prunes_the_history_after_saving_the_exchange() -> None:
    user_id = 9182
    database = FakePipelineDatabase()
    await _run(database, FakePipelineLLM(["ответ"]), user_id=user_id)
    expected = ("prune", user_id)
    assert database.calls[-1] == expected, "pruning must follow the save"


@pytest.mark.asyncio
async def test_passes_the_fetched_history_to_the_llm() -> None:
    llm = FakePipelineLLM(["ответ"])
    await _run(FakePipelineDatabase(), llm)
    expected = [[[{"role": "user", "content": "old"}]]]
    assert llm.streamed == expected, "the fitted history must reach the stream"


@pytest.mark.asyncio
async def test_caps_the_history_limit_at_one_hundred() -> None:
    limit = 500
    database = FakePipelineDatabase(history_limit=limit)
    await _run(database, FakePipelineLLM(["ответ"]), user_id=13)
    expected = [("history", 13, 100)]
    assert database.calls_named("history") == expected, "the limit must be capped"


@pytest.mark.asyncio
async def test_keeps_a_history_limit_below_the_cap() -> None:
    limit = 17
    database = FakePipelineDatabase(history_limit=limit)
    await _run(database, FakePipelineLLM(["ответ"]), user_id=21)
    expected = [("history", 21, limit)]
    assert database.calls_named("history") == expected, "the limit must be kept"


@pytest.mark.asyncio
async def test_raises_on_an_empty_response() -> None:
    expected_text = "empty response"
    with pytest.raises(LLMEmptyResponseError) as excinfo:
        await _run(FakePipelineDatabase(), FakePipelineLLM([" ", "\n"]))
    assert expected_text in str(excinfo.value), "the empty response error is unclear"


@pytest.mark.asyncio
async def test_does_not_persist_an_empty_response() -> None:
    database = FakePipelineDatabase()
    with pytest.raises(LLMEmptyResponseError):
        await _run(database, FakePipelineLLM([]))
    expected_empty: list[tuple[object, ...]] = []
    assert database.calls_named("save") == expected_empty, (
        "an empty response must not be saved"
    )


@pytest.mark.asyncio
async def test_returns_the_response_when_history_pruning_fails() -> None:
    failure = RuntimeError("prune failed on disk")
    database = FakePipelineDatabase(prune_error=failure)
    expected = "ответ"
    result = await _run(database, FakePipelineLLM([expected]))
    assert result.text == expected, "a pruning failure must not lose the response"


async def _run_stopped(
    database: FakePipelineDatabase, llm: FakePipelineLLM, pressed_at: str
) -> chat_pipeline.ChatAnswer:
    stop = GenerationStop()

    def on_update(text: str) -> None:
        if text == pressed_at:
            stop.press()

    return await _run(database, llm, stop=stop, on_update=on_update)


@pytest.mark.asyncio
async def test_returns_the_text_generated_before_a_stop() -> None:
    chunks = ["Сначала", " вот это"]
    llm = FakePipelineLLM(chunks, endless=True)
    result = await _run_stopped(FakePipelineDatabase(), llm, "Сначала вот это")
    expected = "Сначала вот это"
    assert result.text == expected, "a stopped answer lost its generated text"


@pytest.mark.asyncio
async def test_saves_the_text_generated_before_a_stop() -> None:
    user_id = 6604
    database = FakePipelineDatabase()
    stop = GenerationStop()

    def on_update(_text: str) -> None:
        stop.press()

    await _run(
        database,
        FakePipelineLLM(["Обрывок"], endless=True),
        user_id=user_id,
        saved_user_text="длинный вопрос",
        stop=stop,
        on_update=on_update,
    )
    expected = [("save", (user_id, "длинный вопрос", "Обрывок"), {"media": None})]
    assert database.calls_named("save") == expected, "the stopped text was not saved"


@pytest.mark.asyncio
async def test_closes_the_llm_stream_on_a_stop() -> None:
    llm = FakePipelineLLM(["Три", " слова"], endless=True)
    await _run_stopped(FakePipelineDatabase(), llm, "Три")
    expected = True
    assert llm.closed is expected, "the LLM stream stayed open after a stop"


@pytest.mark.asyncio
async def test_returns_an_empty_answer_when_stopped_before_any_text() -> None:
    stop = GenerationStop()
    stop.press()
    llm = FakePipelineLLM([], endless=True)
    result = await _run(FakePipelineDatabase(), llm, stop=stop)
    expected = ""
    assert result.text == expected, "an answer stopped without text is not empty"


@pytest.mark.asyncio
async def test_does_not_save_an_answer_stopped_before_any_text() -> None:
    stop = GenerationStop()
    stop.press()
    database = FakePipelineDatabase()
    await _run(database, FakePipelineLLM([], endless=True), stop=stop)
    expected_empty: list[tuple[object, ...]] = []
    assert database.calls_named("save") == expected_empty, (
        "an answer stopped without text was saved"
    )


@pytest.mark.asyncio
async def test_reports_the_accumulated_reasoning_after_every_piece() -> None:
    llm = FakePipelineLLM(["Да."], reasoning=["Сравню 3", " и 4"])
    reasoning: list[str] = []
    await _run(FakePipelineDatabase(), llm, on_reasoning=reasoning.append)
    expected = ["Сравню 3", "Сравню 3 и 4"]
    assert reasoning == expected, "every reasoning update must carry the whole text"


@pytest.mark.asyncio
async def test_saves_the_answer_without_the_reasoning() -> None:
    database = FakePipelineDatabase()
    llm = FakePipelineLLM(["Ответ 9"], reasoning=["думаю о девятке"])
    await _run(database, llm, on_reasoning=lambda _text: None)
    saved = database.calls_named("save")[0][1][2]
    expected = "Ответ 9"
    assert saved == expected, "the reasoning reached the history"


@pytest.mark.asyncio
async def test_reports_an_unknown_context_size_with_the_answer() -> None:
    llm = FakePipelineLLM(["Ответ без истории"], context_size=None)
    result = await _run(FakePipelineDatabase(), llm)
    assert result.context_unknown is True, "the unknown context size was hidden"


@pytest.mark.asyncio
async def test_reports_a_known_context_size_with_the_answer() -> None:
    llm = FakePipelineLLM(["Ответ с историей"], context_size=32768)
    result = await _run(FakePipelineDatabase(), llm)
    assert result.context_unknown is False, "a known context size was reported unknown"


@pytest.mark.asyncio
async def test_warns_that_the_answer_omits_the_history_for_an_unknown_size(
    caplog: pytest.LogCaptureFixture,
) -> None:
    user_id = 5150
    llm = FakePipelineLLM(["Коротко"], context_size=None)
    with caplog.at_level(logging.WARNING, logger=chat_pipeline.logger.name):
        await _run(FakePipelineDatabase(), llm, user_id=user_id)
    expected = [
        (
            "LLM context size is unknown for user_id=5150, so the answer omits the "
            "history; set LLM_CONTEXT_SIZE if the server never reports it"
        )
    ]
    assert caplog.messages == expected, "the unknown context size was not logged"


@pytest.mark.asyncio
async def test_saves_the_exchange_when_the_context_size_is_unknown() -> None:
    user_id = 3388
    database = FakePipelineDatabase()
    llm = FakePipelineLLM(["Сохранить всё равно"], context_size=None)
    await _run(database, llm, user_id=user_id, saved_user_text="вопрос без истории")
    expected = [
        (
            "save",
            (user_id, "вопрос без истории", "Сохранить всё равно"),
            {"media": None},
        )
    ]
    assert database.calls_named("save") == expected, "the exchange was not saved"


@pytest.fixture(name="state")
def _state_fixture(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Reuse the chat handler's isolated dependency setup."""
    return fixture_state.__wrapped__(monkeypatch)


@pytest.mark.asyncio
async def test_handler_passes_message_date_to_processing(
    state: SimpleNamespace,
) -> None:
    sent_at = datetime(2026, 12, 16, 13, 40, tzinfo=UTC)
    message = Message()
    message.date = sent_at

    await _answer_short(state, message, "ответ")

    received = state.process_kwargs[0]["chat_input"].message_date
    assert received == sent_at, "processing got another message date"


@pytest.mark.asyncio
async def test_handler_uses_the_last_aggregated_message_date(
    state: SimpleNamespace,
) -> None:
    first_date = datetime(2026, 12, 16, 13, 40, tzinfo=UTC)
    last_date = datetime(2026, 12, 16, 13, 41, tzinfo=UTC)
    first_message = Message(message_id=1)
    first_message.date = first_date
    last_message = Message(message_id=2)
    last_message.date = last_date
    state.aggregator.result = AggregatedText("собранный текст", last_message)

    await _answer_short(state, first_message, "ответ")

    received = state.process_kwargs[0]["chat_input"].message_date
    assert received == last_date, "processing got the first part date"
