# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Reply to a message whose handling failed."""

from bot_obormot.handlers.errors.handler import create_router, handle_error

__all__ = [
    "create_router",
    "handle_error",
]
