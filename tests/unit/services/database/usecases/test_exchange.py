# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for usecases exchange."""

import asyncio
import threading
from collections.abc import Iterable
from pathlib import Path

import aiosqlite
import pytest

from bot_obormot.errors import DatabaseError, MediaError
from bot_obormot.services.database import Database
from bot_obormot.services.database.usecases import exchange as exchange_usecase
from bot_obormot.services.media.texts import MEDIA_FILE_NOT_SAVED
from tests.support.cancelled_commit import cancel_during_commit
from tests.support.database_usecases import USER_ID


async def _reject_assistant_messages(test_db: Database) -> None:
    """Make the database refuse to store assistant messages."""
    await test_db.connection.execute(
        """
        CREATE TRIGGER reject_assistant_message
        BEFORE INSERT ON messages
        WHEN NEW.role = 'assistant'
        BEGIN
            SELECT RAISE(ABORT, 'blocked for test');
        END;
        """
    )
    await test_db.connection.commit()


async def _fail_exchange_with_media(test_db: Database) -> None:
    """Try to save an exchange with an image that the database rejects."""
    await _reject_assistant_messages(test_db)
    with pytest.raises(DatabaseError, match="Could not save message exchange"):
        await test_db.add_exchange(
            USER_ID,
            "Вопрос с картинкой",
            "Ответ про картинку",
            media=[b"image-bytes"],
        )


async def _fail_exchange_inside_transaction(test_db: Database) -> None:
    """Try to save an exchange while a foreign transaction is open."""
    await test_db.connection.execute("BEGIN")
    with pytest.raises(DatabaseError, match="Could not save message exchange"):
        await test_db.add_exchange(USER_ID, "Чужая транзакция?", "Да, чужая.")


async def _fail_exchange_and_rollback(
    test_db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Try to save a rejected exchange while the rollback fails too."""
    await _reject_assistant_messages(test_db)
    original_rollback = test_db.connection.rollback

    async def fail_rollback() -> None:
        msg = "rollback failed"
        raise aiosqlite.OperationalError(msg)

    with monkeypatch.context() as patcher:
        patcher.setattr(test_db.connection, "rollback", fail_rollback)
        with pytest.raises(DatabaseError, match="Could not save message exchange"):
            await test_db.add_exchange(USER_ID, "Откат сломан?", "Похоже, да.")

    await original_rollback()


async def _fail_image_save_and_cleanup(
    test_db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Try to save an exchange while image saving and removal fail."""

    def fail_save_image(_image_path: Path, _image_data: bytes) -> None:
        msg = "disk full"
        raise OSError(msg)

    def fail_delete_image(_image_path: Path) -> None:
        msg = "permission denied"
        raise OSError(msg)

    monkeypatch.setattr(exchange_usecase, "save_image", fail_save_image)
    monkeypatch.setattr(exchange_usecase, "delete_image", fail_delete_image)

    with pytest.raises(MediaError, match=MEDIA_FILE_NOT_SAVED):
        await test_db.add_exchange(
            USER_ID,
            "Сохрани фото",
            "Не вышло",
            media=[b"png-bytes"],
        )


async def _cancel_exchange_during_commit(
    test_db: Database, monkeypatch: pytest.MonkeyPatch
) -> "asyncio.Task[None]":
    """Cancel an exchange with an image while it waits for the commit."""
    return await cancel_during_commit(
        test_db.connection,
        monkeypatch,
        test_db.add_exchange(
            USER_ID,
            "Отменишь на лету?",
            "Попробуй",
            media=[b"half-written-jpeg"],
        ),
    )


async def _cancel_exchange_during_begin(
    test_db: Database, monkeypatch: pytest.MonkeyPatch
) -> "asyncio.Task[None]":
    """Cancel an exchange while it waits for BEGIN IMMEDIATE, then drain the queue."""
    started = asyncio.Event()
    original = test_db.connection.execute

    async def signal_begin(
        sql: str, parameters: Iterable[object] | None = None
    ) -> aiosqlite.Cursor:
        started.set()
        return await original(sql, parameters)

    with monkeypatch.context() as patcher:
        patcher.setattr(test_db.connection, "execute", signal_begin)
        task = asyncio.create_task(
            test_db.add_exchange(USER_ID, "Успеешь начать?", "Едва ли")
        )
        await asyncio.wait_for(started.wait(), 1)
        task.cancel()
        await asyncio.wait_for(asyncio.wait([task]), 1)
    await asyncio.wait_for(test_db.connection.execute("SELECT 1"), 1)
    return task


async def _cancel_exchange_during_image_save(
    test_db: Database, monkeypatch: pytest.MonkeyPatch
) -> "asyncio.Task[None]":
    """Cancel an exchange while its image is written, then let the write finish."""
    started = threading.Event()
    release = threading.Event()
    written = threading.Event()
    original = exchange_usecase.save_image

    def blocked_save(image_path: Path, image_data: bytes) -> None:
        started.set()
        release.wait(timeout=5)
        original(image_path, image_data)
        written.set()

    monkeypatch.setattr(exchange_usecase, "save_image", blocked_save)
    task = asyncio.create_task(
        test_db.add_exchange(
            USER_ID,
            "Сохранишь до отмены?",
            "Не уверен",
            media=[b"slow-jpeg-bytes"],
        )
    )
    await asyncio.to_thread(started.wait, 1)
    task.cancel()
    await asyncio.wait({task}, timeout=0.05)
    release.set()
    await asyncio.wait_for(asyncio.wait([task]), 1)
    await asyncio.to_thread(written.wait, 1)
    return task


@pytest.mark.asyncio
async def test_add_exchange_rolls_back_messages(test_db: Database) -> None:
    await _fail_exchange_with_media(test_db)
    cursor = await test_db.connection.execute(
        "SELECT COUNT(*) AS total FROM messages WHERE user_id = ?",
        (USER_ID,),
    )
    expected_total = 0
    row = await cursor.fetchone()
    assert row["total"] == expected_total, "the messages were not rolled back"


@pytest.mark.asyncio
async def test_add_exchange_rolls_back_media_rows(test_db: Database) -> None:
    await _fail_exchange_with_media(test_db)
    cursor = await test_db.connection.execute(
        "SELECT COUNT(*) AS total FROM message_media"
    )
    expected_total = 0
    row = await cursor.fetchone()
    assert row["total"] == expected_total, "the media rows were not rolled back"


@pytest.mark.asyncio
async def test_add_exchange_removes_saved_images_after_rollback(
    test_db: Database,
) -> None:
    await _fail_exchange_with_media(test_db)
    expected_empty: list[Path] = []
    images = list(test_db.images_dir.iterdir())
    assert images == expected_empty, "the saved images were not removed"


@pytest.mark.asyncio
async def test_add_exchange_keeps_database_healthy_after_rollback(
    test_db: Database,
) -> None:
    await _fail_exchange_with_media(test_db)
    healthy = await test_db.health_check()
    assert healthy is True, "the database is unhealthy after a rollback"


@pytest.mark.asyncio
async def test_add_exchange_does_not_rollback_transaction_it_did_not_start(
    test_db: Database,
) -> None:
    await _fail_exchange_inside_transaction(test_db)
    in_transaction = test_db.connection.in_transaction
    assert in_transaction is True, "the foreign transaction was rolled back"


@pytest.mark.asyncio
async def test_add_exchange_leaves_no_history_inside_foreign_transaction(
    test_db: Database,
) -> None:
    await _fail_exchange_inside_transaction(test_db)
    await test_db.connection.rollback()
    expected_empty: list[object] = []
    history = await test_db.get_history(USER_ID)
    assert history == expected_empty, "a failed exchange left history"


@pytest.mark.asyncio
async def test_add_exchange_handles_rollback_failure(
    test_db: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _fail_exchange_and_rollback(test_db, monkeypatch)
    in_transaction = test_db.connection.in_transaction
    assert in_transaction is False, "a transaction is still open"


@pytest.mark.asyncio
async def test_add_exchange_leaves_no_history_after_rollback_failure(
    test_db: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _fail_exchange_and_rollback(test_db, monkeypatch)
    expected_empty: list[object] = []
    history = await test_db.get_history(USER_ID)
    assert history == expected_empty, "a failed exchange left history"


@pytest.mark.asyncio
async def test_add_exchange_closes_transaction_after_image_failures(
    test_db: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _fail_image_save_and_cleanup(test_db, monkeypatch)
    in_transaction = test_db.connection.in_transaction
    assert in_transaction is False, "a transaction is still open"


@pytest.mark.asyncio
async def test_add_exchange_leaves_no_history_after_image_failures(
    test_db: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _fail_image_save_and_cleanup(test_db, monkeypatch)
    expected_empty: list[object] = []
    history = await test_db.get_history(USER_ID)
    assert history == expected_empty, "a failed exchange left history"


@pytest.mark.asyncio
async def test_add_exchange_leaves_no_images_after_image_failures(
    test_db: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _fail_image_save_and_cleanup(test_db, monkeypatch)
    expected_empty: list[Path] = []
    images = list(test_db.images_dir.iterdir())
    assert images == expected_empty, "an image file was left behind"


@pytest.mark.asyncio
async def test_add_exchange_stores_the_image_name_relative_to_the_images_dir(
    test_db: Database,
) -> None:
    await test_db.add_exchange(USER_ID, "Глянь", "Гляжу", media=[b"jpeg-bytes"])
    cursor = await test_db.connection.execute("SELECT file_path FROM message_media")
    stored = (await cursor.fetchone())["file_path"]
    expected = next(test_db.images_dir.iterdir()).name
    assert stored == expected, "the image is not stored by its name"


@pytest.mark.asyncio
async def test_add_exchange_rolls_back_the_transaction_after_cancellation(
    test_db: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _cancel_exchange_during_commit(test_db, monkeypatch)
    in_transaction = test_db.connection.in_transaction
    assert in_transaction is False, "a cancelled exchange left a transaction open"


@pytest.mark.asyncio
async def test_add_exchange_removes_saved_images_after_cancellation(
    test_db: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _cancel_exchange_during_commit(test_db, monkeypatch)
    expected_empty: list[Path] = []
    images = list(test_db.images_dir.iterdir())
    assert images == expected_empty, "a cancelled exchange left an image file"


@pytest.mark.asyncio
async def test_add_exchange_propagates_the_cancellation(
    test_db: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _cancel_exchange_during_commit(test_db, monkeypatch)
    cancelled = task.cancelled()
    assert cancelled is True, "the cancellation of an exchange was swallowed"


@pytest.mark.asyncio
async def test_add_exchange_closes_the_transaction_after_cancellation_during_begin(
    test_db: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _cancel_exchange_during_begin(test_db, monkeypatch)
    in_transaction = test_db.connection.in_transaction
    assert in_transaction is False, "a cancelled BEGIN left a transaction open"


@pytest.mark.asyncio
async def test_add_exchange_propagates_the_cancellation_during_begin(
    test_db: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _cancel_exchange_during_begin(test_db, monkeypatch)
    cancelled = task.cancelled()
    assert cancelled is True, "the cancellation during BEGIN was swallowed"


@pytest.mark.asyncio
async def test_add_exchange_removes_an_image_written_after_cancellation(
    test_db: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _cancel_exchange_during_image_save(test_db, monkeypatch)
    expected_empty: list[Path] = []
    images = list(test_db.images_dir.iterdir())
    assert images == expected_empty, "an image written after cancellation stayed"


@pytest.mark.asyncio
async def test_add_exchange_propagates_the_cancellation_during_image_save(
    test_db: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _cancel_exchange_during_image_save(test_db, monkeypatch)
    cancelled = task.cancelled()
    assert cancelled is True, "the cancellation during the image save was swallowed"
