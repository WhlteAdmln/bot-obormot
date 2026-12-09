# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the plain text of incoming messages."""

from aiogram.types import MessageEntity, RichBlockParagraph, RichMessage, User

from bot_obormot.services.telegram.message_text import message_caption, message_text
from tests.support.telegram import make_message


def test_writes_address_after_text_link() -> None:
    entity = MessageEntity(
        type="text_link", offset=13, length=6, url="https://example.com/art/42"
    )
    message = make_message(text="Прочитай эту статью", entities=[entity])
    expected = "Прочитай эту статью (https://example.com/art/42)"
    assert message_text(message) == expected, "the link address is missing"


def test_keeps_formatted_text_unescaped() -> None:
    text = "1. <b>жирный</b> & `код`"
    entities = [
        MessageEntity(type="bold", offset=3, length=13),
        MessageEntity(type="code", offset=19, length=5),
    ]
    message = make_message(text=text, entities=entities)
    assert message_text(message) == text, "the formatted text was changed"


def test_keeps_text_mention_without_address() -> None:
    user = User(id=902231, is_bot=False, first_name="Олег")
    entity = MessageEntity(type="text_mention", offset=7, length=4, user=user)
    message = make_message(text="Спроси Олег", entities=[entity])
    expected = "Спроси Олег"
    assert message_text(message) == expected, "the mention got an address"


def test_writes_address_of_link_after_emoji() -> None:
    entity = MessageEntity(type="text_link", offset=3, length=4, url="https://t.me/x")
    message = make_message(text="🎉 тут!", entities=[entity])
    expected = "🎉 тут! (https://t.me/x)"
    assert message_text(message) == expected, "the link after an emoji is misplaced"


def test_returns_text_of_rich_message() -> None:
    rich = RichMessage(blocks=[RichBlockParagraph(text="Ответ другого бота")])
    message = make_message(text=None).model_copy(update={"rich_message": rich})
    expected = "Ответ другого бота"
    assert message_text(message) == expected, "the rich message text is missing"


def test_returns_no_text_without_text() -> None:
    message = make_message(text=None)
    assert message_text(message) is None, "a message without text got text"


def test_writes_address_after_caption_link() -> None:
    entity = MessageEntity(type="text_link", offset=0, length=5, url="https://ya.ru/m")
    message = make_message(text=None).model_copy(
        update={"caption": "Карта района", "caption_entities": [entity]}
    )
    expected = "Карта (https://ya.ru/m) района"
    assert message_caption(message) == expected, "the caption link address is missing"


def test_returns_no_caption_without_caption() -> None:
    message = make_message(text="Только текст")
    assert message_caption(message) is None, "a message without caption got one"
