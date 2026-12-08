# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Reply keyboard that lets an administrator choose a user from their chats."""

from enum import IntEnum

from aiogram.types import (
    KeyboardButton,
    KeyboardButtonRequestUsers,
    ReplyKeyboardMarkup,
    SharedUser,
)

from bot_obormot.handlers.admin import texts


class UserRequest(IntEnum):
    """Command whose button asked Telegram to share a user, as the request ID."""

    ADMIN_ADD = 1
    BAN = 2


def keyboard(request: UserRequest) -> ReplyKeyboardMarkup:
    """Build a keyboard with one button that shares one named human user."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text=texts.USER_PICK_BUTTON,
                    request_users=KeyboardButtonRequestUsers(
                        request_id=request,
                        user_is_bot=False,
                        max_quantity=1,
                        request_name=True,
                    ),
                )
            ]
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def markup(argument: str | None, request: UserRequest) -> ReplyKeyboardMarkup | None:
    """Offer the keyboard to a command that came without an argument."""
    return None if (argument or "").strip() else keyboard(request)


def label(user: SharedUser) -> str:
    """Name a shared user with the Telegram ID, or give the ID alone."""
    name = " ".join(part for part in (user.first_name, user.last_name) if part)
    return f"{name} ({user.user_id})" if name else str(user.user_id)
