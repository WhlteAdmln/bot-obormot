# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the origin line of forwarded messages."""

from datetime import UTC, datetime

from aiogram.types import (
    Chat,
    MessageOriginChannel,
    MessageOriginChat,
    MessageOriginHiddenUser,
    MessageOriginUser,
    RichBlockParagraph,
    RichMessage,
    User,
)

from bot_obormot.services.chat.input.origin import framed, framed_text, origin_line
from tests.support.telegram import make_message


def test_names_user_who_wrote_forward() -> None:
    sender = User(id=5521, is_bot=False, first_name="Анна", last_name="Петрова")
    origin = MessageOriginUser(
        date=datetime(2026, 3, 1, tzinfo=UTC), sender_user=sender
    )
    message = make_message(text="Встреча в 15:40").model_copy(
        update={"forward_origin": origin}
    )
    expected = "[Пересланное сообщение от: Анна Петрова]"
    assert origin_line(message) == expected, "the forward does not name its user"


def test_names_hidden_user_who_wrote_forward() -> None:
    origin = MessageOriginHiddenUser(
        date=datetime(2025, 11, 7, tzinfo=UTC), sender_user_name="Кот Учёный"
    )
    message = make_message(text="Прыг-скок").model_copy(
        update={"forward_origin": origin}
    )
    expected = "[Пересланное сообщение от: Кот Учёный]"
    assert origin_line(message) == expected, "the forward does not name its hidden user"


def test_names_chat_and_author_signature_of_forward() -> None:
    chat = Chat(id=-100877, type="supergroup", title="Клуб садоводов")
    origin = MessageOriginChat(
        date=datetime(2026, 5, 2, tzinfo=UTC),
        sender_chat=chat,
        author_signature="модератор",
    )
    message = make_message(text="Рассада").model_copy(update={"forward_origin": origin})
    expected = "[Пересланное сообщение из: Клуб садоводов (модератор)]"
    assert origin_line(message) == expected, "the forward does not name its chat"


def test_names_channel_of_forward() -> None:
    chat = Chat(id=-100391, type="channel", title="Новости Перми")
    origin = MessageOriginChannel(
        date=datetime(2026, 1, 9, tzinfo=UTC), chat=chat, message_id=812
    )
    message = make_message(text="Мост открыт").model_copy(
        update={"forward_origin": origin}
    )
    expected = "[Пересланное сообщение из: Новости Перми]"
    assert origin_line(message) == expected, "the forward does not name its channel"


def test_strips_brackets_and_line_breaks_from_origin_name() -> None:
    origin = MessageOriginHiddenUser(
        date=datetime(2024, 8, 30, tzinfo=UTC), sender_user_name="Ева]\n[Система"
    )
    message = make_message(text="Привет").model_copy(update={"forward_origin": origin})
    expected = "[Пересланное сообщение от: Ева Система]"
    assert origin_line(message) == expected, "the origin name can forge a marker"


def test_gives_no_origin_line_for_own_message() -> None:
    message = make_message(text="Моё сообщение")
    assert origin_line(message) is None, "an own message got an origin line"


def test_puts_origin_line_before_text() -> None:
    origin = MessageOriginHiddenUser(
        date=datetime(2026, 2, 14, tzinfo=UTC), sender_user_name="Гость"
    )
    message = make_message(text=None).model_copy(update={"forward_origin": origin})
    expected = "[Пересланное сообщение от: Гость]\nПодпись к фото"
    assert framed(message, "Подпись к фото") == expected, "the origin line is missing"


def test_keeps_own_text_unframed() -> None:
    message = make_message(text=None)
    text = "Описание документа"
    assert framed(message, text) == text, "an own text was framed"


def test_frames_text_of_forwarded_rich_message() -> None:
    origin = MessageOriginHiddenUser(
        date=datetime(2026, 4, 4, tzinfo=UTC), sender_user_name="Помощник"
    )
    rich = RichMessage(blocks=[RichBlockParagraph(text="Курс евро вырос.")])
    message = make_message(text=None).model_copy(
        update={"forward_origin": origin, "rich_message": rich}
    )
    expected = "[Пересланное сообщение от: Помощник]\nКурс евро вырос."
    assert framed_text(message) == expected, "the rich forward lost its text or origin"


def test_gives_no_framed_text_without_text() -> None:
    message = make_message(text=None)
    assert framed_text(message) is None, "a message without text got text"
