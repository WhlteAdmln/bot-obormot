# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the keyboard that chooses a user."""

from aiogram.types import KeyboardButtonRequestUsers, SharedUser

from bot_obormot.handlers.admin.handler.picker import (
    UserRequest,
    keyboard,
    label,
    markup,
)


def test_keyboard_asks_for_one_human_user_with_the_name() -> None:
    request = UserRequest.BAN
    expected = [
        [
            KeyboardButtonRequestUsers(
                request_id=request,
                user_is_bot=False,
                max_quantity=1,
                request_name=True,
            )
        ]
    ]
    requests = [
        [button.request_users for button in row] for row in keyboard(request).keyboard
    ]
    assert requests == expected, "the keyboard does not ask for one named human user"


def test_user_requests_have_distinct_ids() -> None:
    expected = len(UserRequest)
    assert len({int(request) for request in UserRequest}) == expected, (
        "two requests share an ID"
    )


def test_markup_offers_the_keyboard_to_a_blank_argument() -> None:
    request = UserRequest.ADMIN_ADD
    expected = keyboard(request)
    assert markup(" \t", request) == expected, "a blank argument got no keyboard"


def test_markup_offers_nothing_to_an_argument() -> None:
    assert markup("8675309", UserRequest.BAN) is None, "an argument got a keyboard"


def test_label_joins_the_first_and_last_name_with_the_id() -> None:
    user = SharedUser(user_id=731102, first_name="Ада", last_name="Лавлейс")
    expected = "Ада Лавлейс (731102)"
    assert label(user) == expected, "the label does not name the user with the ID"


def test_label_names_a_user_without_a_last_name() -> None:
    user = SharedUser(user_id=58213, first_name="Гоша")
    expected = "Гоша (58213)"
    assert label(user) == expected, "the label does not name a user without a last name"


def test_label_shows_the_id_of_a_user_without_a_name() -> None:
    user = SharedUser(user_id=9040017)
    expected = "9040017"
    assert label(user) == expected, "the label of a nameless user is not the ID"
