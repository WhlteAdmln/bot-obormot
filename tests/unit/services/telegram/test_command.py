# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for bot command detection."""

from aiogram.types import MessageEntity

from bot_obormot.services.telegram.command import is_command
from tests.support.telegram import make_message


def test_recognizes_a_command_entity_at_the_start() -> None:
    text = "/history_limit 12"
    entity = MessageEntity(type="bot_command", offset=0, length=14)
    message = make_message(text=text, entities=[entity])
    assert is_command(message) is True, "a leading command entity was not recognized"


def test_rejects_slash_text_without_a_command_entity() -> None:
    text = "/etc/hosts что это?"
    message = make_message(text=text)
    assert is_command(message) is False, "slash text without an entity was a command"


def test_rejects_a_command_entity_after_the_start() -> None:
    text = "Нажми /prompt_set потом"
    entity = MessageEntity(type="bot_command", offset=6, length=11)
    message = make_message(text=text, entities=[entity])
    assert is_command(message) is False, "a command in the middle counted as a command"


def test_rejects_another_entity_at_the_start() -> None:
    text = "/srv/backup.tar"
    entity = MessageEntity(type="code", offset=0, length=15)
    message = make_message(text=text, entities=[entity])
    assert is_command(message) is False, "a code entity counted as a command"
