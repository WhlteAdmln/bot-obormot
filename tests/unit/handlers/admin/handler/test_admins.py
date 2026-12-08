# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the administrator management commands."""

import logging
from types import SimpleNamespace

import pytest
from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import SetMyCommands
from aiogram.types import BotCommandScopeChat, ReplyKeyboardRemove, SharedUser

from bot_obormot.handlers.admin.handler import admins, picker
from bot_obormot.services.chat.errors.texts import DATABASE_ERROR
from tests.support.dispatcher import (
    HISTORY_USER_ID,
    SUPERVISOR_ID,
    AccessDatabase,
    feed_command,
    feed_shared_user,
    sent_markups,
    sent_texts,
)
from tests.support.handler_messages import SETTINGS, FakeMessage
from tests.support.telegram import (
    FakeTelegramSession,
)


def _menu_names(session: FakeTelegramSession, chat_id: int) -> list[list[str]]:
    """Return the command names of every menu sent to the chat."""
    return [
        [command.command for command in request.commands]
        for request in session.requests
        if isinstance(request, SetMyCommands)
        and isinstance(request.scope, BotCommandScopeChat)
        and request.scope.chat_id == chat_id
    ]


@pytest.mark.asyncio
async def test_admin_add_writes_audit_record(
    caplog: pytest.LogCaptureFixture,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    actor_id = SUPERVISOR_ID
    target_id = 123456789

    with caplog.at_level(logging.INFO, logger="bot_obormot.audit"):
        await feed_command(dispatcher_runtime, actor_id, f"/admin_add {target_id}")

    expected_record = (
        f"AUDIT action=admin_add actor={actor_id} target={target_id} result=added"
    )
    assert expected_record in caplog.text, "the added administrator was not audited"


@pytest.mark.asyncio
async def test_admin_add_passes_the_target_to_the_database(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    target_id = 734120956

    await feed_command(dispatcher_runtime, SUPERVISOR_ID, f"/admin_add {target_id}")

    expected_arguments = [(target_id,)]
    actual_arguments = access_database.log.arguments("add_admin")
    assert actual_arguments == expected_arguments, "add_admin got another user"


@pytest.mark.asyncio
async def test_admin_remove_writes_not_found_result(
    caplog: pytest.LogCaptureFixture,
) -> None:
    actor_id = SETTINGS.SUPERVISOR_ID
    target_id = 123456789
    database = AccessDatabase()
    database.scenario.results["remove_admin"] = False
    message = FakeMessage(actor_id)
    command = SimpleNamespace(args=str(target_id))

    with caplog.at_level(logging.INFO, logger="bot_obormot.audit"):
        await admins.cmd_admin_remove(message, command, SETTINGS, database)

    expected_record = (
        f"AUDIT action=admin_remove actor={actor_id} "
        f"target={target_id} result=not_found"
    )
    assert expected_record in caplog.text, "the missing administrator was not audited"


@pytest.mark.asyncio
async def test_admin_remove_passes_the_target_to_the_database() -> None:
    target_id = 560089123
    database = AccessDatabase()
    database.scenario.results["remove_admin"] = False
    message = FakeMessage(SETTINGS.SUPERVISOR_ID)
    command = SimpleNamespace(args=str(target_id))

    await admins.cmd_admin_remove(message, command, SETTINGS, database)

    expected_arguments = [(target_id,)]
    actual_arguments = database.log.arguments("remove_admin")
    assert actual_arguments == expected_arguments, "remove_admin got another user"


@pytest.mark.asyncio
async def test_non_supervisor_admin_command_is_audited(
    caplog: pytest.LogCaptureFixture,
) -> None:
    actor_id = SETTINGS.SUPERVISOR_ID - 1
    message = FakeMessage(actor_id)
    database = SimpleNamespace()

    with caplog.at_level(logging.INFO, logger="bot_obormot.audit"):
        await admins.cmd_admin(message, SETTINGS, database)

    expected_record = (
        f"AUDIT action=admin_denied actor={actor_id} target=None result=denied"
    )
    assert expected_record in caplog.text, "the denied command was not audited"


@pytest.mark.asyncio
async def test_non_supervisor_admin_command_is_answered_with_a_denial() -> None:
    message = FakeMessage(SETTINGS.SUPERVISOR_ID - 17)
    database = SimpleNamespace()

    await admins.cmd_admin(message, SETTINGS, database)

    expected_answers = ["⛔ Доступ запрещён."]
    assert message.answers == expected_answers, "the denial answer differs"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "command_text",
    ["/admin", "/admins", "/admin_add 123", "/admin_remove 123"],
)
async def test_supervisor_commands_deny_non_supervisor(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    command_text: str,
) -> None:
    session = await feed_command(
        dispatcher_runtime,
        HISTORY_USER_ID + 101,
        command_text,
    )

    expected_texts = ["⛔ Доступ запрещён."]
    assert sent_texts(session) == expected_texts, "a non-supervisor was not denied"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "command_text",
    ["/admin", "/admins", "/admin_add 123", "/admin_remove 123"],
)
async def test_supervisor_commands_from_non_supervisor_add_no_admin(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    command_text: str,
) -> None:
    await feed_command(dispatcher_runtime, HISTORY_USER_ID + 202, command_text)

    expected_empty: list[tuple[int, ...]] = []
    actual_arguments = access_database.log.arguments("add_admin")
    assert actual_arguments == expected_empty, "a non-supervisor added an admin"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "command_text",
    ["/admin", "/admins", "/admin_add 123", "/admin_remove 123"],
)
async def test_supervisor_commands_from_non_supervisor_remove_no_admin(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    command_text: str,
) -> None:
    await feed_command(dispatcher_runtime, HISTORY_USER_ID + 303, command_text)

    expected_empty: list[tuple[int, ...]] = []
    actual_arguments = access_database.log.arguments("remove_admin")
    assert actual_arguments == expected_empty, "a non-supervisor removed an admin"


@pytest.mark.asyncio
async def test_admin_panel_reports_database_counts(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    access_database.admin_ids = {8003, 8001, 8002}

    session = await feed_command(dispatcher_runtime, SUPERVISOR_ID, "/admin extra")

    expected_texts = [
        (
            "🛠 Панель управления\n\n"
            f"👑 Supervisor ID: {SUPERVISOR_ID}\n"
            "👥 Обычных администраторов: 3\n"
            "🔐 Пользователей в allowlist: 0\n\n"
            "Команды управления:\n"
            "/admins — список администраторов\n"
            "/admin_add ID — добавить администратора\n"
            "/admin_remove ID — удалить администратора"
        )
    ]
    assert sent_texts(session) == expected_texts, "the admin panel text differs"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("admin_ids", "expected_text"),
    [
        (
            {8003, 8001, 8002},
            (
                f"👥 Список администраторов\n\n👑 Supervisor: {SUPERVISOR_ID}\n"
                "\nОбычные администраторы:\n• 8001\n• 8002\n• 8003"
            ),
        ),
        (
            set(),
            (
                f"👥 Список администраторов\n\n👑 Supervisor: {SUPERVISOR_ID}\n"
                "\nОбычных администраторов пока нет."
            ),
        ),
    ],
)
async def test_admins_lists_sorted_ids_or_empty_state(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    admin_ids: set[int],
    expected_text: str,
) -> None:
    access_database.admin_ids = admin_ids

    session = await feed_command(dispatcher_runtime, SUPERVISOR_ID, "/admins")

    expected_texts = [expected_text]
    assert sent_texts(session) == expected_texts, "the administrator list differs"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("command_text", "operation"),
    [("/admin", "get_admin_ids"), ("/admins", "get_admin_ids")],
)
async def test_admin_read_commands_report_database_failures(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    command_text: str,
    operation: str,
) -> None:
    access_database.scenario.failed_operation = operation
    session = await feed_command(dispatcher_runtime, SUPERVISOR_ID, command_text)
    expected_texts = [DATABASE_ERROR]
    assert sent_texts(session) == expected_texts, "the database failure got no reply"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case",
    [
        (True, "✅ Пользователь 8001 добавлен в список администраторов."),
        (False, "ℹ️ Пользователь 8001 уже является администратором."),
    ],
)
async def test_admin_add_reports_added_and_existing_users(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    case: tuple[bool, str],
) -> None:
    result, expected_text = case
    access_database.scenario.results["add_admin"] = result

    session = await feed_command(
        dispatcher_runtime,
        SUPERVISOR_ID,
        "/admin_add 8001",
    )

    expected_texts = [expected_text]
    assert sent_texts(session) == expected_texts, "the add answer differs"


@pytest.mark.asyncio
@pytest.mark.parametrize("case", [(True, 8001), (False, 8024)])
async def test_admin_add_command_passes_the_parsed_id_to_the_database(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    case: tuple[bool, int],
) -> None:
    result, user_id = case
    access_database.scenario.results["add_admin"] = result

    await feed_command(dispatcher_runtime, SUPERVISOR_ID, f"/admin_add {user_id}")

    expected_arguments = [(user_id,)]
    actual_arguments = access_database.log.arguments("add_admin")
    assert actual_arguments == expected_arguments, "add_admin got another user"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("arguments", "expected_text"),
    [
        ("", "Укажи Telegram ID пользователя.\nПример: /admin_add 123456789"),
        ("invalid", "⛔ Telegram ID должен быть целым числом."),
        ("0", "⛔ Telegram ID должен быть положительным числом."),
        ("9223372036854775808", "⛔ Telegram ID должен быть целым числом."),
        (
            str(SUPERVISOR_ID),
            "ℹ️ Этот пользователь уже является Supervisor.",
        ),
    ],
)
async def test_admin_add_rejects_invalid_arguments_and_supervisor(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    arguments: str,
    expected_text: str,
) -> None:
    session = await feed_command(
        dispatcher_runtime,
        SUPERVISOR_ID,
        f"/admin_add {arguments}".rstrip(),
    )

    expected_texts = [expected_text]
    assert sent_texts(session) == expected_texts, "the rejection answer differs"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "arguments",
    ["", "invalid", "0", "99999999999999999999", str(SUPERVISOR_ID)],
)
async def test_admin_add_with_rejected_arguments_adds_no_admin(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    arguments: str,
) -> None:
    await feed_command(
        dispatcher_runtime,
        SUPERVISOR_ID,
        f"/admin_add {arguments}".rstrip(),
    )

    expected_empty: list[tuple[int, ...]] = []
    actual_arguments = access_database.log.arguments("add_admin")
    assert actual_arguments == expected_empty, "a rejected argument added an admin"


@pytest.mark.asyncio
async def test_admin_add_refuses_a_blocked_user(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    blocked_id = 5170342
    access_database.blocked_user_ids.add(blocked_id)

    session = await feed_command(
        dispatcher_runtime,
        SUPERVISOR_ID,
        f"/admin_add {blocked_id}",
    )

    expected_text = (
        "⛔ Пользователь 5170342 заблокирован. Сначала сними блокировку: /unban 5170342"
    )
    expected_texts = [expected_text]
    assert sent_texts(session) == expected_texts, "a blocked user was not refused"


@pytest.mark.asyncio
async def test_admin_add_with_a_blocked_user_adds_no_admin(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    blocked_id = 6093817
    access_database.blocked_user_ids.add(blocked_id)

    await feed_command(dispatcher_runtime, SUPERVISOR_ID, f"/admin_add {blocked_id}")

    assert blocked_id not in access_database.admin_ids, "a blocked user became an admin"


@pytest.mark.asyncio
async def test_admin_add_reports_database_failure(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    access_database.scenario.failed_operation = "add_admin"
    session = await feed_command(dispatcher_runtime, SUPERVISOR_ID, "/admin_add 8001")
    expected_texts = [DATABASE_ERROR]
    assert sent_texts(session) == expected_texts, "the database failure got no reply"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case",
    [
        (True, "✅ Пользователь 8001 удалён из списка администраторов."),
        (False, "ℹ️ Пользователь 8001 не найден среди администраторов."),
    ],
)
async def test_admin_remove_reports_removed_and_missing_users(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    case: tuple[bool, str],
) -> None:
    result, expected_text = case
    access_database.scenario.results["remove_admin"] = result

    session = await feed_command(
        dispatcher_runtime,
        SUPERVISOR_ID,
        "/admin_remove 8001",
    )

    expected_texts = [expected_text]
    assert sent_texts(session) == expected_texts, "the remove answer differs"


@pytest.mark.asyncio
@pytest.mark.parametrize("case", [(True, 8001), (False, 8024)])
async def test_admin_remove_command_passes_the_parsed_id_to_the_database(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    case: tuple[bool, int],
) -> None:
    result, user_id = case
    access_database.scenario.results["remove_admin"] = result

    await feed_command(dispatcher_runtime, SUPERVISOR_ID, f"/admin_remove {user_id}")

    expected_arguments = [(user_id,)]
    actual_arguments = access_database.log.arguments("remove_admin")
    assert actual_arguments == expected_arguments, "remove_admin got another user"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("arguments", "expected_text"),
    [
        ("", "Укажи Telegram ID пользователя.\nПример: /admin_remove 123456789"),
        ("invalid", "⛔ Telegram ID должен быть целым числом."),
        ("0", "⛔ Telegram ID должен быть положительным числом."),
        ("18446744073709551616", "⛔ Telegram ID должен быть целым числом."),
        (str(SUPERVISOR_ID), "⛔ Нельзя удалить Supervisor."),
    ],
)
async def test_admin_remove_rejects_invalid_arguments_and_supervisor(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    arguments: str,
    expected_text: str,
) -> None:
    session = await feed_command(
        dispatcher_runtime,
        SUPERVISOR_ID,
        f"/admin_remove {arguments}".rstrip(),
    )

    expected_texts = [expected_text]
    assert sent_texts(session) == expected_texts, "the rejection answer differs"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "arguments",
    ["", "invalid", "0", "9223372036854775809", str(SUPERVISOR_ID)],
)
async def test_admin_remove_with_rejected_arguments_removes_no_admin(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    arguments: str,
) -> None:
    await feed_command(
        dispatcher_runtime,
        SUPERVISOR_ID,
        f"/admin_remove {arguments}".rstrip(),
    )

    expected_empty: list[tuple[int, ...]] = []
    actual_arguments = access_database.log.arguments("remove_admin")
    assert actual_arguments == expected_empty, "a rejected argument removed an admin"


@pytest.mark.asyncio
async def test_admin_remove_reports_database_failure(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    access_database.scenario.failed_operation = "remove_admin"
    session = await feed_command(
        dispatcher_runtime, SUPERVISOR_ID, "/admin_remove 8001"
    )
    expected_texts = [DATABASE_ERROR]
    assert sent_texts(session) == expected_texts, "the database failure got no reply"


@pytest.mark.asyncio
async def test_admin_add_shows_the_administrator_menu_to_the_new_administrator(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    target_id = 8317
    session = await feed_command(
        dispatcher_runtime, SUPERVISOR_ID, f"/admin_add {target_id}"
    )
    expected_names = [
        "start",
        "history",
        "history_limit",
        "history_clear",
        "forget_me",
        "prompt",
        "prompt_set",
        "prompt_reset",
        "cancel",
        "health",
        "ban",
        "unban",
    ]
    assert _menu_names(session, target_id) == [expected_names], (
        "the new administrator did not get the administrator menu"
    )


@pytest.mark.asyncio
async def test_admin_remove_shows_the_user_menu_to_the_removed_administrator(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    target_id = 8429
    session = await feed_command(
        dispatcher_runtime, SUPERVISOR_ID, f"/admin_remove {target_id}"
    )
    expected_names = [
        "start",
        "history",
        "history_limit",
        "history_clear",
        "forget_me",
        "prompt",
        "prompt_set",
        "prompt_reset",
        "cancel",
    ]
    assert _menu_names(session, target_id) == [expected_names], (
        "the removed administrator kept the administrator menu"
    )


@pytest.mark.asyncio
async def test_admin_add_of_an_existing_administrator_leaves_the_menu_alone(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    target_id = 8533
    access_database.scenario.results["add_admin"] = False
    session = await feed_command(
        dispatcher_runtime, SUPERVISOR_ID, f"/admin_add {target_id}"
    )
    expected_empty: list[list[str]] = []
    assert _menu_names(session, target_id) == expected_empty, (
        "an unchanged administrator got a new menu"
    )


@pytest.mark.asyncio
async def test_admin_add_answers_when_telegram_rejects_the_menu_of_the_target(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    target_id = 8641
    dispatcher_runtime[2].failures[SetMyCommands] = TelegramBadRequest(
        SetMyCommands(commands=[]), "Bad Request: chat not found"
    )
    session = await feed_command(
        dispatcher_runtime, SUPERVISOR_ID, f"/admin_add {target_id}"
    )
    expected_texts = [f"✅ Пользователь {target_id} добавлен в список администраторов."]
    assert sent_texts(session) == expected_texts, "a rejected menu hid the answer"


@pytest.mark.asyncio
async def test_admin_remove_answers_when_telegram_rejects_the_menu_of_the_target(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    target_id = 8757
    dispatcher_runtime[2].failures[SetMyCommands] = TelegramBadRequest(
        SetMyCommands(commands=[]), "Bad Request: chat not found"
    )
    session = await feed_command(
        dispatcher_runtime, SUPERVISOR_ID, f"/admin_remove {target_id}"
    )
    expected_texts = [f"✅ Пользователь {target_id} удалён из списка администраторов."]
    assert sent_texts(session) == expected_texts, "a rejected menu hid the answer"


@pytest.mark.asyncio
async def test_admin_add_without_an_id_offers_a_user_button(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    session = await feed_command(dispatcher_runtime, SUPERVISOR_ID, "/admin_add")
    expected = [picker.keyboard(picker.UserRequest.ADMIN_ADD)]
    assert sent_markups(session) == expected, "the hint offers no user button"


@pytest.mark.asyncio
async def test_admin_add_without_an_id_keeps_the_hint(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    session = await feed_command(dispatcher_runtime, SUPERVISOR_ID, "/admin_add")
    expected = ["Укажи Telegram ID пользователя.\nПример: /admin_add 123456789"]
    assert sent_texts(session) == expected, "the hint text changed"


@pytest.mark.asyncio
async def test_admin_add_with_an_invalid_id_offers_no_button(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    session = await feed_command(dispatcher_runtime, SUPERVISOR_ID, "/admin_add x7")
    expected = [None]
    assert sent_markups(session) == expected, "an invalid ID got a user button"


@pytest.mark.asyncio
async def test_shared_user_becomes_an_administrator(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user = SharedUser(user_id=73311, first_name="Ада")
    await feed_shared_user(
        dispatcher_runtime, SUPERVISOR_ID, picker.UserRequest.ADMIN_ADD, user
    )
    expected = [(73311,)]
    added = access_database.log.arguments("add_admin")
    assert added == expected, "the shared user was not added"


@pytest.mark.asyncio
async def test_shared_administrator_reply_names_the_user(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user = SharedUser(user_id=64220, first_name="Ада", last_name="Лавлейс")
    session = await feed_shared_user(
        dispatcher_runtime, SUPERVISOR_ID, picker.UserRequest.ADMIN_ADD, user
    )
    expected = [
        "✅ Пользователь Ада Лавлейс (64220) добавлен в список администраторов."
    ]
    assert sent_texts(session) == expected, "the reply does not name the shared user"


@pytest.mark.asyncio
async def test_shared_administrator_reply_removes_the_keyboard(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user = SharedUser(user_id=51007, first_name="Борис")
    session = await feed_shared_user(
        dispatcher_runtime, SUPERVISOR_ID, picker.UserRequest.ADMIN_ADD, user
    )
    expected = [ReplyKeyboardRemove()]
    assert sent_markups(session) == expected, "the reply kept the user keyboard"


@pytest.mark.asyncio
async def test_shared_administrator_is_audited(
    caplog: pytest.LogCaptureFixture,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    user = SharedUser(user_id=48113, first_name="Вера")
    with caplog.at_level(logging.INFO, logger="bot_obormot.audit"):
        await feed_shared_user(
            dispatcher_runtime, SUPERVISOR_ID, picker.UserRequest.ADMIN_ADD, user
        )
    expected = f"AUDIT action=admin_add actor={SUPERVISOR_ID} target=48113 result=added"
    assert expected in caplog.text, "the shared administrator was not audited"


@pytest.mark.asyncio
async def test_shared_blocked_user_reply_keeps_the_unban_id(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    access_database.blocked_user_ids = {39021}
    user = SharedUser(user_id=39021, first_name="Глеб")
    session = await feed_shared_user(
        dispatcher_runtime, SUPERVISOR_ID, picker.UserRequest.ADMIN_ADD, user
    )
    expected = [
        (
            "⛔ Пользователь Глеб (39021) заблокирован. "
            "Сначала сними блокировку: /unban 39021"
        )
    ]
    assert sent_texts(session) == expected, "the blocked reply lost the unban ID"


@pytest.mark.asyncio
async def test_shared_user_from_an_administrator_adds_nobody(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    actor_id = 27104
    access_database.admin_ids = {actor_id}
    user = SharedUser(user_id=27105, first_name="Дина")
    await feed_shared_user(
        dispatcher_runtime, actor_id, picker.UserRequest.ADMIN_ADD, user
    )
    expected_empty: list[tuple[int, ...]] = []
    added = access_database.log.arguments("add_admin")
    assert added == expected_empty, "a non-supervisor added an administrator"


@pytest.mark.asyncio
async def test_shared_user_from_an_administrator_is_refused_without_the_keyboard(
    access_database: AccessDatabase,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    actor_id = 18306
    access_database.admin_ids = {actor_id}
    user = SharedUser(user_id=18307, first_name="Ефим")
    session = await feed_shared_user(
        dispatcher_runtime, actor_id, picker.UserRequest.ADMIN_ADD, user
    )
    expected = [("⛔ Доступ запрещён.", ReplyKeyboardRemove())]
    replies = list(zip(sent_texts(session), sent_markups(session), strict=True))
    assert replies == expected, "a non-supervisor was not refused"
