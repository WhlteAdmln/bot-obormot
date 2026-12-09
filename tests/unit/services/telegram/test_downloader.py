# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for telegram downloader."""

import asyncio
import logging

import aiohttp
import pytest
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.methods import GetFile

from bot_obormot.errors import AppError
from bot_obormot.services.telegram.constants import MAX_CONCURRENT_DOWNLOADS
from bot_obormot.services.telegram.downloader import TelegramDownloader
from bot_obormot.services.telegram.limit import FileLimit
from tests.support.telegram_downloads import FakeDownloadBot, make_message


async def _failure(
    bot: FakeDownloadBot, file_id: str, limit: FileLimit
) -> tuple[str, str]:
    try:
        await TelegramDownloader(limit)(make_message(bot), file_id)
    except AppError as error:
        return error.code, str(error)
    return "", ""


async def _concurrency_trace(count: int, data: bytes) -> tuple[int, int, list[bytes]]:
    bot = FakeDownloadBot(file_size=len(data), data=data, hold=True)
    downloader = TelegramDownloader(FileLimit(1))
    tasks = [
        asyncio.create_task(downloader(make_message(bot), f"file-{index}"))
        for index in range(count)
    ]
    await asyncio.wait_for(bot.wait_for_active(MAX_CONCURRENT_DOWNLOADS), timeout=1)
    active = bot.activity.current
    bot.release.set()
    results = await asyncio.gather(*tasks)
    return active, bot.activity.peak, results


@pytest.mark.parametrize(
    "data",
    [b"\x00\xff\x7f", bytearray(b"\x00\xff\x7f"), memoryview(b"\x00\xff\x7f")],
)
@pytest.mark.asyncio
async def test_downloader_accepts_any_buffer_protocol_payload(data: object) -> None:
    bot = FakeDownloadBot(file_size=3, data=data)
    result = await TelegramDownloader(FileLimit(2))(make_message(bot), "buffer")
    expected = b"\x00\xff\x7f"
    assert result == expected, "every bytes-like payload must be stored"


@pytest.mark.asyncio
async def test_returns_the_file_bytes() -> None:
    bot = FakeDownloadBot(file_size=15, data=b"hello, telegram")
    result = await TelegramDownloader(FileLimit(20))(make_message(bot), "file-id")
    expected = b"hello, telegram"
    assert result == expected, "the downloaded bytes are wrong"


@pytest.mark.asyncio
async def test_downloads_the_path_telegram_reported() -> None:
    bot = FakeDownloadBot(file_size=13, data=b"hello, telegram")
    await TelegramDownloader(FileLimit(11))(make_message(bot), "AgACAgIAAxkBAAI")
    expected = ["files/AgACAgIAAxkBAAI"]
    assert bot.download_calls == expected, "the wrong file path was downloaded"


@pytest.mark.asyncio
async def test_accepts_a_file_of_exactly_the_maximum_size() -> None:
    size = 20 * 1024 * 1024
    bot = FakeDownloadBot(file_size=size, data=b"z" * size)
    result = await TelegramDownloader(FileLimit(20))(make_message(bot), "edge")
    assert len(result) == size, "a file at the limit must be kept"


@pytest.mark.asyncio
async def test_accepts_a_file_over_20_mb_under_a_larger_limit() -> None:
    size = 20 * 1024 * 1024 + 9
    bot = FakeDownloadBot(file_size=size, data=b"q" * size)
    result = await TelegramDownloader(FileLimit(64))(make_message(bot), "big-local")
    assert len(result) == size, "a file under the configured limit was refused"


@pytest.mark.asyncio
async def test_names_the_configured_limit_when_a_file_is_too_large() -> None:
    bot = FakeDownloadBot(file_size=350 * 1024 * 1024 + 1)
    expected = ("media_error", "Файл слишком большой (максимум 350 МБ).")
    assert await _failure(bot, "huge-local", FileLimit(350)) == expected, (
        "the error does not name the configured limit"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("file_size", "expected"),
    [
        (20 * 1024 * 1024 + 1, "Файл слишком большой (максимум 20 МБ)."),
        (2**63, "Файл слишком большой (максимум 20 МБ)."),
        (None, "Не удалось определить размер файла."),
        (0, "Не удалось определить размер файла."),
        (-1, "Не удалось определить размер файла."),
        (True, "Не удалось определить размер файла."),
        ("10", "Не удалось определить размер файла."),
        (3.5, "Не удалось определить размер файла."),
    ],
    ids=["one-over", "huge", "unknown", "zero", "negative", "bool", "string", "float"],
)
async def test_rejects_a_bad_reported_size(file_size: object, expected: str) -> None:
    bot = FakeDownloadBot(file_size=file_size)
    failure = ("media_error", expected)
    assert await _failure(bot, "reported", FileLimit(20)) == failure, (
        "the size must be rejected"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "file_size",
    [20 * 1024 * 1024 + 1, None, 0],
    ids=["oversized", "unknown", "zero"],
)
async def test_does_not_download_a_file_with_a_bad_reported_size(
    file_size: object,
) -> None:
    bot = FakeDownloadBot(file_size=file_size)
    await _failure(bot, "never-fetched", FileLimit(20))
    expected_empty: list[object] = []
    assert bot.download_calls == expected_empty, "a refused file was downloaded"


@pytest.mark.asyncio
async def test_rejects_a_download_larger_than_the_reported_size() -> None:
    bot = FakeDownloadBot(file_size=10, data=b"x" * (3 * 1024 * 1024 + 1))
    expected = ("media_error", "Файл слишком большой (максимум 3 МБ).")
    assert await _failure(bot, "liar", FileLimit(3)) == expected, (
        "the oversized body must be refused"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (
            TelegramBadRequest(GetFile(file_id="big"), "Bad Request: file is too big"),
            (
                "telegram_file_too_big",
                "Telegram cannot download this file because it is too large",
            ),
        ),
        (
            TelegramBadRequest(GetFile(file_id="gone"), "Bad Request: invalid file_id"),
            ("telegram_error", "Could not download file from Telegram"),
        ),
        (
            TelegramAPIError(GetFile(file_id="down"), "Internal Server Error"),
            ("telegram_error", "Could not download file from Telegram"),
        ),
    ],
    ids=["too-big", "bad-request", "api-error"],
)
async def test_translates_a_telegram_failure(
    error: Exception, expected: tuple[str, str]
) -> None:
    bot = FakeDownloadBot(error=error)
    assert await _failure(bot, "broken", FileLimit(4)) == expected, (
        "the failure is not translated"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error",
    [
        aiohttp.ClientConnectionError("Connection reset by peer"),
        aiohttp.ClientPayloadError("Response payload is not completed"),
        TimeoutError(),
    ],
    ids=["connection", "payload", "timeout"],
)
async def test_translates_a_network_failure_of_the_download(error: Exception) -> None:
    bot = FakeDownloadBot(file_size=7, download_error=error)
    expected = ("telegram_error", "Could not download file from Telegram")
    assert await _failure(bot, "slow-link", FileLimit(9)) == expected, (
        "the failure is not translated"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error",
    [
        FileNotFoundError(
            2,
            "No such file or directory",
            "/var/lib/telegram-bot-api/files/documents/file_3.pdf",
        ),
        PermissionError(13, "Permission denied", "/srv/bot-api/videos/file_0.mp4"),
    ],
    ids=["missing", "denied"],
)
async def test_translates_an_unreadable_file_of_a_local_server(
    error: Exception,
) -> None:
    bot = FakeDownloadBot(file_size=11, download_error=error)
    expected = ("telegram_error", "Could not download file from Telegram")
    assert await _failure(bot, "local-disk", FileLimit(1500)) == expected, (
        "the failure is not translated"
    )


@pytest.mark.asyncio
async def test_logs_the_path_of_an_unreadable_file_of_a_local_server(
    caplog: pytest.LogCaptureFixture,
) -> None:
    path = "/var/lib/telegram-bot-api/files/documents/отчёт 1.pdf"
    error = FileNotFoundError(2, "No such file or directory", path)
    bot = FakeDownloadBot(file_size=5, download_error=error)
    with caplog.at_level(logging.ERROR, logger="bot_obormot.services.media"):
        await _failure(bot, "lost-on-disk", FileLimit(800))
    logged = any(path in record.getMessage() for record in caplog.records)
    assert logged, "the unreadable path was not logged"


@pytest.mark.asyncio
async def test_queues_downloads_over_the_limit_and_finishes_them() -> None:
    count = MAX_CONCURRENT_DOWNLOADS + 2
    data = b"\xd0\x81\x00PK"
    trace = await _concurrency_trace(count, data)
    expected = (MAX_CONCURRENT_DOWNLOADS, MAX_CONCURRENT_DOWNLOADS, [data] * count)
    assert trace == expected, "the downloads were not limited or a download was lost"


def test_limits_downloads_again_in_a_second_event_loop() -> None:
    count = MAX_CONCURRENT_DOWNLOADS + 3
    data = b"\r\n\x1b[0m"
    asyncio.run(_concurrency_trace(count, data))
    trace = asyncio.run(_concurrency_trace(count, data))
    expected = (MAX_CONCURRENT_DOWNLOADS, MAX_CONCURRENT_DOWNLOADS, [data] * count)
    assert trace == expected, "a second event loop could not wait for a free slot"
