# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Create SQLite tables and indexes."""

import aiosqlite


async def create_schema(connection: aiosqlite.Connection) -> None:
    """Create the database schema if it does not already exist."""
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
            content TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            image_kind TEXT NOT NULL DEFAULT 'separate'
                CHECK(image_kind IN ('separate', 'frames'))
        )
    """)

    await connection.execute("""
        CREATE INDEX IF NOT EXISTS idx_messages_user_id_id
        ON messages(user_id, id)
    """)

    await connection.execute("""
        CREATE TABLE IF NOT EXISTS user_settings (
            user_id INTEGER PRIMARY KEY,
            system_prompt TEXT NOT NULL
        )
    """)

    await connection.execute("""
        CREATE TABLE IF NOT EXISTS user_history_limits (
            user_id INTEGER PRIMARY KEY,
            exchange_limit INTEGER NOT NULL
                CHECK(exchange_limit >= 1)
        )
    """)

    # Regular administrators.
    # The supervisor is not stored in this table.
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            user_id INTEGER PRIMARY KEY,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Migration history.
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS app_migrations (
            name TEXT PRIMARY KEY,
            applied_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    await connection.execute("""
        CREATE TABLE IF NOT EXISTS message_media (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id INTEGER NOT NULL,
            file_path TEXT NOT NULL,
            mime_type TEXT NOT NULL DEFAULT 'image/jpeg',
            FOREIGN KEY(message_id)
                REFERENCES messages(id) ON DELETE CASCADE
        )
    """)

    await connection.execute("""
        CREATE INDEX IF NOT EXISTS idx_message_media_message_id
        ON message_media(message_id)
    """)

    await connection.execute("""
        CREATE TABLE IF NOT EXISTS blocked_users (
            user_id INTEGER PRIMARY KEY,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # The last texts the bot set in Telegram, such as its description.
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS bot_texts (
            kind TEXT PRIMARY KEY,
            text TEXT NOT NULL
        )
    """)
