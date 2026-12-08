# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Detection of the optional input kinds that the bot can handle."""

import shutil
from collections.abc import Callable
from dataclasses import dataclass

from bot_obormot.settings import Settings

_VIDEO_PROGRAMS = ("ffmpeg", "ffprobe")


@dataclass(frozen=True, slots=True)
class Capabilities:
    """Optional input kinds that the settings and the installed programs enable.

    Text, images, GIF files and stickers need nothing optional, so they have no flag;
    a sticker without its decoder is shown by its thumbnail.
    """

    audio: bool
    documents: bool
    video: bool


def detect_capabilities(
    settings: Settings,
    *,
    which: Callable[[str], str | None] = shutil.which,
) -> Capabilities:
    """Return the input kinds that the settings and the installed programs enable."""
    return Capabilities(
        audio=bool(settings.TRANSCRIPTION_BASE_URL),
        documents=bool(settings.DOCUMENT_BASE_URL),
        video=all(which(program) is not None for program in _VIDEO_PROGRAMS),
    )
