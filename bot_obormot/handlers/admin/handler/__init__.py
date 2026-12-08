# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Administrator commands: health checks, admin management, and user bans."""

from aiogram import F, Router
from aiogram.filters import Command

from bot_obormot.handlers.admin.handler.admins import (
    cmd_admin,
    cmd_admin_add,
    cmd_admin_remove,
    cmd_admins,
    shared_admin_add,
)
from bot_obormot.handlers.admin.handler.bans import cmd_ban, cmd_unban, shared_ban
from bot_obormot.handlers.admin.handler.health import cmd_health
from bot_obormot.handlers.admin.handler.picker import UserRequest


def create_router() -> Router:
    """Build a router with the administrator commands."""
    router = Router()
    router.message.register(cmd_health, Command("health"))
    router.message.register(cmd_admin, Command("admin"))
    router.message.register(cmd_admins, Command("admins"))
    router.message.register(cmd_admin_add, Command("admin_add"))
    router.message.register(cmd_admin_remove, Command("admin_remove"))
    router.message.register(cmd_ban, Command("ban"))
    router.message.register(cmd_unban, Command("unban"))
    router.message.register(
        shared_admin_add,
        F.users_shared.request_id == UserRequest.ADMIN_ADD,
        F.users_shared.as_("shared"),
    )
    router.message.register(
        shared_ban,
        F.users_shared.request_id == UserRequest.BAN,
        F.users_shared.as_("shared"),
    )
    return router


__all__ = ["create_router"]
