# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for prompt handler."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime

import pytest
from aiogram import Bot, Dispatcher
from aiogram.methods import SendMessage
from aiogram.types import ForceReply, MessageEntity

from bot_obormot.common.text import utf16_length
from bot_obormot.services.chat.aggregation import aggregator as aggregator_module
from bot_obormot.services.chat.errors.texts import DATABASE_ERROR
from tests.support.dispatcher import (
    SETTINGS,
    AccessDatabase,
    DatabaseScenario,
    feed_command,
    sent_texts,
)
from tests.support.telegram import (
    FakeTelegramSession,
    deleted_messages,
    make_message,
    make_update,
)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case",
    [
        (555000000, None, "📄 Стандартный", "Тестовый системный промпт"),
        (
            555000001,
            "Мой персональный промпт",
            "👤 Персональный",
            "Мой персональный промпт",
        ),
    ],
)
async def test_prompt_command_shows_the_effective_prompt(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    case: tuple[int, str | None, str, str],
) -> None:
    user_id, personal_prompt, source, effective_prompt = case
    if personal_prompt is not None:
        access_database.user_prompts[user_id] = personal_prompt

    session = await feed_command(dispatcher_runtime, user_id, "/prompt extra")

    expected_texts = [
        (
            "Текущий системный промпт\n"
            f"Источник: {source}\n\n"
            f"{effective_prompt}\n\n"
            "Изменить:\n"
            "/prompt_set\n\n"
            "Сбросить персональный промпт:\n"
            "/prompt_reset"
        )
    ]
    assert sent_texts(session) == expected_texts, "the effective prompt differs"


@pytest.mark.asyncio
async def test_prompt_command_truncates_a_long_effective_prompt(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000002
    access_database.default_system_prompt = "x" * 3501

    session = await feed_command(dispatcher_runtime, user_id, "/prompt")

    displayed_prompt = "x" * 3500 + "\n\n... (промпт сокращён при отображении)"
    expected_texts = [
        (
            "Текущий системный промпт\n"
            "Источник: 📄 Стандартный\n\n"
            f"{displayed_prompt}\n\n"
            "Изменить:\n"
            "/prompt_set\n\n"
            "Сбросить персональный промпт:\n"
            "/prompt_reset"
        )
    ]
    assert sent_texts(session) == expected_texts, "the long prompt was not truncated"


@pytest.mark.asyncio
async def test_prompt_command_fits_an_emoji_prompt_into_one_telegram_message(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000017
    access_database.user_prompts[user_id] = "🦊" * 2000
    limit = 4096

    session = await feed_command(dispatcher_runtime, user_id, "/prompt")

    assert utf16_length(sent_texts(session)[0]) <= limit, "the prompt exceeds a message"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_prompt_set_starts_the_input_flow(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000003

    session = await feed_command(
        dispatcher_runtime,
        user_id,
        "/prompt_set extra arguments",
    )

    expected_texts = [
        (
            "✍️ Отправь следующим сообщением новый системный промпт.\n\n"
            "Максимальная длина — 4000 символов.\n"
            "Для отмены используй /cancel."
        )
    ]
    assert sent_texts(session) == expected_texts, "the input flow did not start"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_prompt_set_opens_the_reply_field_with_a_hint(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000041
    session = await feed_command(dispatcher_runtime, user_id, "/prompt_set")
    expected_markups = [
        ForceReply(force_reply=True, input_field_placeholder="Новый системный промпт")
    ]
    markups = [
        request.reply_markup
        for request in session.requests
        if isinstance(request, SendMessage)
    ]
    assert markups == expected_markups, "the prompt request did not open the field"


@pytest.mark.asyncio
async def test_prompt_save_persists_a_prompt_sent_as_a_reply(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    dispatcher, bot, _ = dispatcher_runtime
    user_id = 555000043
    new_prompt = "Отвечай коротко, как штурман на вахте"
    instruction = make_message(message_id=17, user_id=user_id, text="Жду промпт")
    await feed_command(dispatcher_runtime, user_id, "/prompt_set")
    await dispatcher.feed_update(
        bot,
        make_update(
            message=make_message(
                message_id=18, user_id=user_id, text=new_prompt
            ).model_copy(update={"reply_to_message": instruction})
        ),
    )
    stored_prompt = access_database.user_prompts.get(user_id)
    assert stored_prompt == new_prompt, "a prompt sent as a reply was not stored"


@pytest.mark.asyncio
async def test_prompt_save_persists_the_new_personal_prompt(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000004
    new_prompt = "Новый системный промпт"
    await feed_command(dispatcher_runtime, user_id, "/prompt_set")

    await feed_command(dispatcher_runtime, user_id, new_prompt)

    stored_prompt = access_database.user_prompts[user_id]
    assert stored_prompt == new_prompt, "the personal prompt was not stored"


@pytest.mark.asyncio
async def test_prompt_save_persists_a_prompt_that_starts_with_a_slash(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    dispatcher, bot, _ = dispatcher_runtime
    user_id = 555000032
    new_prompt = "/srv/notes объясняй как админу"
    await feed_command(dispatcher_runtime, user_id, "/prompt_set")
    await dispatcher.feed_update(
        bot,
        make_update(message=make_message(user_id=user_id, text=new_prompt)),
    )
    stored_prompt = access_database.user_prompts.get(user_id)
    assert stored_prompt == new_prompt, "a slash-prefixed prompt was not stored"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_prompt_save_confirms_the_new_personal_prompt(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000013
    await feed_command(dispatcher_runtime, user_id, "/prompt_set")

    session = await feed_command(dispatcher_runtime, user_id, "Отвечай стихами")

    expected_texts = [
        (
            "✍️ Отправь следующим сообщением новый системный промпт.\n\n"
            "Максимальная длина — 4000 символов.\n"
            "Для отмены используй /cancel."
        ),
        (
            "✅ Персональный системный промпт сохранён.\n\n"
            "Теперь он используется только в твоём чате."
        ),
    ]
    assert sent_texts(session) == expected_texts, "the save was not confirmed"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_prompt_save_deletes_the_input_messages(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000014
    await feed_command(dispatcher_runtime, user_id, "/prompt_set")

    session = await feed_command(dispatcher_runtime, user_id, "Be terse, please.")

    expected_ids = [900, 1]
    deleted_ids = [message_id for _, message_id in deleted_messages(session)]
    assert deleted_ids == expected_ids, "the input messages were not deleted"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
@pytest.mark.parametrize(
    "case",
    [
        (555000005, "   ", "Промпт не может быть пустым. Попробуй ещё раз."),
        (
            555000006,
            "x" * 4001,
            "Промпт слишком длинный. Максимум 4000 символов.",
        ),
    ],
)
async def test_prompt_save_rejects_invalid_prompt_text(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    case: tuple[int, str, str],
) -> None:
    user_id, prompt_text, expected_text = case
    await feed_command(dispatcher_runtime, user_id, "/prompt_set")

    session = await feed_command(dispatcher_runtime, user_id, prompt_text)

    expected_texts = [
        (
            "✍️ Отправь следующим сообщением новый системный промпт.\n\n"
            "Максимальная длина — 4000 символов.\n"
            "Для отмены используй /cancel."
        ),
        expected_text,
    ]
    assert sent_texts(session) == expected_texts, "the invalid prompt was accepted"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case",
    [
        (
            555000007,
            None,
            "ℹ️ У тебя уже используется стандартный системный промпт.",
        ),
        (
            555000008,
            "Персональный промпт",
            (
                "🔄 Персональный системный промпт удалён.\n"
                "Теперь используется стандартный промпт."
            ),
        ),
    ],
)
async def test_prompt_reset_handles_personal_and_standard_prompts(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    case: tuple[int, str | None, str],
) -> None:
    user_id, personal_prompt, expected_text = case
    if personal_prompt is not None:
        access_database.user_prompts[user_id] = personal_prompt

    session = await feed_command(
        dispatcher_runtime,
        user_id,
        "/prompt_reset extra",
    )

    expected_texts = [expected_text]
    assert sent_texts(session) == expected_texts, "the reset reply differs"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case",
    [
        (555000015, None),
        (555000016, "Говори как пират"),
    ],
)
async def test_prompt_reset_removes_the_personal_prompt(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    case: tuple[int, str | None],
) -> None:
    user_id, personal_prompt = case
    if personal_prompt is not None:
        access_database.user_prompts[user_id] = personal_prompt

    await feed_command(dispatcher_runtime, user_id, "/prompt_reset")

    assert user_id not in access_database.user_prompts, "a personal prompt remains"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_prompt_cancel_clears_the_input_flow(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000009
    await feed_command(dispatcher_runtime, user_id, "/prompt_set")

    session = await feed_command(dispatcher_runtime, user_id, "/cancel extra")

    expected_texts = [
        (
            "✍️ Отправь следующим сообщением новый системный промпт.\n\n"
            "Максимальная длина — 4000 символов.\n"
            "Для отмены используй /cancel."
        ),
        "❎ Ввод системного промпта отменён.",
    ]
    assert sent_texts(session) == expected_texts, "the input flow was not cancelled"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_cancel_outside_the_input_flow_says_there_is_nothing_to_cancel(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000031
    session = await feed_command(dispatcher_runtime, user_id, "/cancel")
    expected_texts = ["ℹ\ufe0f Сейчас нечего отменять."]
    assert sent_texts(session) == expected_texts, "cancel outside the flow was not told"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_prompt_cancel_deletes_the_input_messages(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000017
    await feed_command(dispatcher_runtime, user_id, "/prompt_set")

    session = await feed_command(dispatcher_runtime, user_id, "/cancel")

    expected_ids = [900, 1]
    deleted_ids = [message_id for _, message_id in deleted_messages(session)]
    assert deleted_ids == expected_ids, "the input messages were not deleted"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_prompt_during_the_input_flow_deletes_the_input_messages(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    dispatcher, bot, session = dispatcher_runtime
    user_id = 555000034
    commands = [(41, "/prompt_set"), (42, "/prompt")]
    for message_id, command in commands:
        entity = MessageEntity(type="bot_command", offset=0, length=len(command))
        message = make_message(
            message_id=message_id, user_id=user_id, text=command, entities=[entity]
        )
        await dispatcher.feed_update(bot, make_update(message=message))
    expected_ids = [900, 41]
    deleted_ids = [message_id for _, message_id in deleted_messages(session)]
    assert deleted_ids == expected_ids, "the input messages were left in the chat"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failed_operation",
    ["get_user_system_prompt", "get_system_prompt"],
)
async def test_prompt_view_reports_database_failures(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    failed_operation: str,
) -> None:
    user_id = 555000010
    access_database.scenario.failed_operation = failed_operation
    session = await feed_command(dispatcher_runtime, user_id, "/prompt")
    expected_texts = [DATABASE_ERROR]
    assert sent_texts(session) == expected_texts, "the database failure got no reply"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case",
    [
        ("get_user_system_prompt", False),
        ("delete_system_prompt", True),
    ],
)
async def test_prompt_reset_reports_database_failures(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    case: tuple[str, bool],
) -> None:
    failed_operation, has_personal_prompt = case
    user_id = 555000011
    if has_personal_prompt:
        access_database.user_prompts[user_id] = "Personal prompt"
    access_database.scenario.failed_operation = failed_operation
    session = await feed_command(dispatcher_runtime, user_id, "/prompt_reset")
    expected_texts = [DATABASE_ERROR]
    assert sent_texts(session) == expected_texts, "the database failure got no reply"


@pytest.mark.asyncio
async def test_prompt_save_reports_database_failure(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000012
    session = await feed_command(dispatcher_runtime, user_id, "/prompt_set")
    access_database.scenario.failed_operation = "set_system_prompt"
    await feed_command(dispatcher_runtime, user_id, "Новый промпт для бота №7")
    expected_texts = [
        (
            "✍️ Отправь следующим сообщением новый системный промпт.\n\n"
            "Максимальная длина — 4000 символов.\n"
            "Для отмены используй /cancel."
        ),
        DATABASE_ERROR,
    ]
    assert sent_texts(session) == expected_texts, "the failed save got no error reply"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
@pytest.mark.parametrize(
    "case",
    [
        (555000020, "/prompt"),
        (555000021, "/prompt_set"),
        (555000022, "/prompt_reset"),
    ],
)
async def test_prompt_commands_are_denied_without_access(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    case: tuple[int, str],
) -> None:
    user_id, command_text = case
    dispatcher_runtime[0].workflow_data["settings"] = replace(
        SETTINGS, ALLOW_ALL_USERS=False
    )

    session = await feed_command(dispatcher_runtime, user_id, command_text)

    expected_texts = ["⛔ У тебя нет доступа к этому боту."]
    assert sent_texts(session) == expected_texts, "a user without access was served"


async def _feed_split_prompt(
    monkeypatch: pytest.MonkeyPatch,
    runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    user_id: int,
    parts: list[tuple[int, str]],
    database: AccessDatabase | None = None,
) -> FakeTelegramSession:
    monkeypatch.setattr(aggregator_module, "MESSAGE_AGGREGATION_WINDOW", 0.05)
    dispatcher, bot, session = runtime
    await feed_command(runtime, user_id, "/prompt_set")
    if database is not None:
        database.scenario = DatabaseScenario(overtaken=True)
    await asyncio.gather(
        *(
            dispatcher.feed_update(
                bot,
                make_update(
                    message=make_message(
                        message_id=message_id, user_id=user_id, text=text
                    )
                ),
            )
            for message_id, text in parts
        )
    )
    return session


@pytest.mark.asyncio
async def test_prompt_save_keeps_no_part_of_a_split_prompt_over_the_limit(
    monkeypatch: pytest.MonkeyPatch,
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000031
    parts = [(41, "Будь краток. " * 315), (42, "Отвечай по-латыни. " * 37)]
    await _feed_split_prompt(monkeypatch, dispatcher_runtime, user_id, parts)
    expected_empty: dict[int, str] = {}
    assert access_database.user_prompts == expected_empty, "a split part was saved"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_prompt_save_rejects_a_split_prompt_over_the_limit_once(
    monkeypatch: pytest.MonkeyPatch,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000032
    parts = [(73, "Пиши без смайликов! " * 204), (74, "И без канцелярита. " * 61)]
    session = await _feed_split_prompt(monkeypatch, dispatcher_runtime, user_id, parts)
    expected_texts = [
        (
            "✍️ Отправь следующим сообщением новый системный промпт.\n\n"
            "Максимальная длина — 4000 символов.\n"
            "Для отмены используй /cancel."
        ),
        "Промпт слишком длинный. Максимум 4000 символов.",
    ]
    assert sent_texts(session) == expected_texts, "the split prompt was not rejected"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_prompt_cancel_deletes_every_part_of_a_rejected_split_prompt(
    monkeypatch: pytest.MonkeyPatch,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000033
    parts = [(108, "Зови меня капитаном. " * 195), (109, "Финал. " * 90)]
    await _feed_split_prompt(monkeypatch, dispatcher_runtime, user_id, parts)
    session = await feed_command(dispatcher_runtime, user_id, "/cancel")
    deleted_ids = {message_id for _, message_id in deleted_messages(session)}
    assert {108, 109} <= deleted_ids, "a part of the split prompt was not deleted"


@pytest.mark.asyncio
async def test_prompt_save_keeps_no_part_of_a_split_prompt_that_arrived_out_of_order(
    monkeypatch: pytest.MonkeyPatch,
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000034
    parts = [(205, "Говори как пират. " * 227), (206, "Без рифм, " * 83)]
    await _feed_split_prompt(
        monkeypatch, dispatcher_runtime, user_id, parts, access_database
    )
    expected_empty: dict[int, str] = {}
    assert access_database.user_prompts == expected_empty, "a part was saved"


@pytest.mark.asyncio
async def test_prompt_save_ignores_a_text_after_the_input_expired(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000035
    opened = datetime(2026, 4, 17, 19, 2, tzinfo=UTC)
    await feed_command(dispatcher_runtime, user_id, "/prompt_set", opened)
    late = datetime(2026, 4, 24, 8, 37, tzinfo=UTC)
    await feed_command(dispatcher_runtime, user_id, "Посоветуй фильм", late)
    expected_empty: dict[int, str] = {}
    assert access_database.user_prompts == expected_empty, "a late text was saved"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_text_after_the_input_expired_starts_with_the_expiry_notice(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000036
    opened = datetime(2026, 2, 11, 6, 15, tzinfo=UTC)
    session = await feed_command(dispatcher_runtime, user_id, "/prompt_set", opened)
    sent_before = len(sent_texts(session))
    late = datetime(2026, 2, 11, 6, 40, tzinfo=UTC)
    await feed_command(dispatcher_runtime, user_id, "Сколько весит кит?", late)
    expected = (
        "⌛ Время ввода системного промпта истекло, поэтому сообщение обработано "
        "как обычный запрос."
    )
    assert sent_texts(session)[sent_before] == expected, "the expiry was not told"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_cancel_after_the_input_expired_says_there_is_nothing_to_cancel(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000037
    opened = datetime(2026, 9, 5, 12, 48, tzinfo=UTC)
    session = await feed_command(dispatcher_runtime, user_id, "/prompt_set", opened)
    late = datetime(2026, 9, 5, 13, 30, tzinfo=UTC)
    await feed_command(dispatcher_runtime, user_id, "/cancel", late)
    expected = "ℹ\ufe0f Сейчас нечего отменять."
    assert sent_texts(session)[-1] == expected, "an expired input was cancelled"


@pytest.mark.asyncio
async def test_prompt_save_counts_the_timeout_from_the_rejected_input(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user_id = 555000038
    steps = [
        ("/prompt_set", datetime(2026, 10, 30, 17, 0, tzinfo=UTC)),
        ("x" * 4001, datetime(2026, 10, 30, 17, 9, tzinfo=UTC)),
        ("Отвечай стихами", datetime(2026, 10, 30, 17, 18, tzinfo=UTC)),
    ]
    for text, date in steps:
        await feed_command(dispatcher_runtime, user_id, text, date)
    expected = {user_id: "Отвечай стихами"}
    assert access_database.user_prompts == expected, "a rejected input did not count"
