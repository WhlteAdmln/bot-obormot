# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Bot text operations of the database facade."""

from bot_obormot.services.database.decorators import handle_database_errors
from bot_obormot.services.database.facade.core import DatabaseCore
from bot_obormot.services.database.repositories import (
    bot_texts as bot_texts_repository,
)


class BotTextOperations(DatabaseCore):
    """The texts the bot set in Telegram, to tell them from the owner's texts."""

    @handle_database_errors
    async def get_bot_text(self, kind: str) -> str | None:
        """Return the last text of the kind that the bot set, if any."""
        return await bot_texts_repository.get_text(self._conn, kind)

    @handle_database_errors
    async def set_bot_text(self, kind: str, text: str) -> None:
        """Record the text of the kind that the bot set."""
        await bot_texts_repository.set_text(self._conn, kind, text)


__all__ = ["BotTextOperations"]
