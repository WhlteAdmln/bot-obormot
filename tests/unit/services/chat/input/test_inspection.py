# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for input inspection."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from aiogram.types import (
    MessageEntity,
    RichBlockParagraph,
    RichMessage,
    Video,
    VideoQuality,
)

from bot_obormot.services.chat.input import inspection as inspection_module
from bot_obormot.services.telegram.limit import FileLimit
from tests.support.message_input import make_message


def no_media(_message: object) -> tuple[object, ...]:
    """No media."""
    return None, None


def no_audio(_message: object) -> tuple[object, ...]:
    """No audio."""
    return None, None


@pytest.mark.parametrize(
    ("attribute", "expected"),
    [
        ("has_text", True),
        ("has_content", True),
        ("has_media", False),
        ("has_audio", False),
        ("has_document", False),
    ],
)
def test_inspect_message_marks_plain_text(attribute: str, expected: object) -> None:
    text = "Привет, как дела?"
    info = inspection_module.inspect_message(
        make_message(text=text),
        limit=FileLimit(20),
        media_info_getter=no_media,
        audio_info_getter=no_audio,
    )
    assert getattr(info, attribute) is expected, f"plain text has a wrong {attribute}"


@pytest.mark.parametrize("attribute", ["has_text", "has_content"])
def test_inspect_message_ignores_commands(attribute: str) -> None:
    text = "/start"
    entity = MessageEntity(type="bot_command", offset=0, length=6)
    info = inspection_module.inspect_message(
        make_message(text=text, entities=[entity]),
        limit=FileLimit(20),
        media_info_getter=no_media,
        audio_info_getter=no_audio,
    )
    assert getattr(info, attribute) is False, f"a command counts as {attribute}"


def test_inspect_message_counts_slash_text_without_a_command_as_text() -> None:
    text = "/etc/hosts что это?"
    info = inspection_module.inspect_message(
        make_message(text=text),
        limit=FileLimit(20),
        media_info_getter=no_media,
        audio_info_getter=no_audio,
    )
    assert info.has_text is True, "slash text without a command was not counted as text"


@pytest.mark.parametrize(
    ("attribute", "expected"),
    [
        ("file_id", "document-image-id"),
        ("media_type", "image"),
        ("has_media", True),
        ("has_document", False),
    ],
)
def test_inspect_message_routes_image_documents_to_media(
    attribute: str, expected: object
) -> None:
    file_id = "document-image-id"
    document = SimpleNamespace(
        file_id=file_id,
        file_name="picture.bin",
        mime_type="image/png",
    )
    info = inspection_module.inspect_message(
        make_message(document=document, text=None),
        limit=FileLimit(20),
        media_info_getter=no_media,
        audio_info_getter=no_audio,
    )
    assert getattr(info, attribute) == expected, (
        f"an image document has a wrong {attribute}"
    )


@pytest.mark.parametrize("file_name", ["photo.avif", "photo.heic", "photo.heif"])
def test_inspect_message_routes_extension_only_images_to_media(
    file_name: str,
) -> None:
    document = SimpleNamespace(
        file_id="document-id",
        file_name=file_name,
        mime_type="application/octet-stream",
    )
    info = inspection_module.inspect_message(
        make_message(document=document, text=None),
        limit=FileLimit(20),
        media_info_getter=no_media,
        audio_info_getter=no_audio,
    )
    expected = "image"
    assert info.media_type == expected, (
        "a document without an image MIME type was not routed to media"
    )


@pytest.mark.parametrize(
    ("attribute", "expected"),
    [
        ("file_id", None),
        ("has_media", False),
        ("has_document", True),
    ],
)
def test_inspect_message_keeps_non_image_documents_as_documents(
    attribute: str, expected: object
) -> None:
    document = SimpleNamespace(
        file_id="document-id",
        file_name="report.pdf",
        mime_type="application/pdf",
    )
    info = inspection_module.inspect_message(
        make_message(document=document, text=None),
        limit=FileLimit(20),
        media_info_getter=no_media,
        audio_info_getter=no_audio,
    )
    assert getattr(info, attribute) == expected, (
        f"a non-image document has a wrong {attribute}"
    )


@pytest.mark.parametrize(
    ("attribute", "expected"),
    [("has_rich_text", True), ("has_content", True), ("has_text", False)],
)
def test_inspect_message_marks_rich_message_apart_from_text(
    attribute: str, expected: object
) -> None:
    rich = RichMessage(blocks=[RichBlockParagraph(text="Сводка ассистента")])
    info = inspection_module.inspect_message(
        make_message(text=None, rich_message=rich),
        limit=FileLimit(20),
        media_info_getter=no_media,
        audio_info_getter=no_audio,
    )
    assert getattr(info, attribute) is expected, (
        f"a rich message has a wrong {attribute}"
    )


def test_inspect_message_takes_the_video_quality_that_fits_the_limit() -> None:
    quality = VideoQuality(
        file_id="phone-360p",
        file_unique_id="unique-phone-360p",
        width=640,
        height=360,
        codec="h264",
        file_size=2_904_117,
    )
    video = Video(
        file_id="camera-original",
        file_unique_id="unique-camera-original",
        width=1920,
        height=1080,
        duration=41,
        file_size=9_437_185,
        qualities=[quality],
    )
    info = inspection_module.inspect_message(
        make_message(text=None, video=video),
        limit=FileLimit(3),
        audio_info_getter=no_audio,
    )
    expected = "phone-360p"
    assert info.file_id == expected, "the quality within the limit was not taken"
