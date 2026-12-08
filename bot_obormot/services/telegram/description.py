# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Texts that list the capabilities the bot has enabled."""

from bot_obormot.services.capabilities import Capabilities
from bot_obormot.services.telegram import texts


def listing(capabilities: Capabilities) -> str:
    """Return the titled list of what the bot can handle."""
    lines = (
        (True, texts.CHAT_CAPABILITY),
        (capabilities.audio, texts.AUDIO_CAPABILITY),
        (True, texts.IMAGE_CAPABILITY),
        (capabilities.video, texts.VIDEO_CAPABILITY),
        (capabilities.video, texts.ANIMATION_CAPABILITY),
        (True, texts.ANIMATED_STICKER_CAPABILITY),
        (capabilities.documents, texts.DOCUMENT_CAPABILITY),
        (capabilities.documents, texts.SCAN_CAPABILITY),
    )
    return texts.CAPABILITIES_TITLE + "".join(
        line for enabled, line in lines if enabled
    )


def text(capabilities: Capabilities) -> str:
    """Return the description that Telegram shows in an empty chat."""
    return (texts.DESCRIPTION_INTRO + listing(capabilities)).rstrip()


def summary(capabilities: Capabilities) -> str:
    """Return the short description of the profile page and shared links."""
    kinds = (
        (True, texts.TEXT_KIND),
        (capabilities.audio, texts.AUDIO_KIND),
        (True, texts.IMAGE_KIND),
        (capabilities.video, texts.VIDEO_KIND),
        (True, texts.STICKER_KIND),
        (capabilities.documents, texts.DOCUMENT_KIND),
    )
    return texts.SUMMARY.format(
        kinds=", ".join(kind for enabled, kind in kinds if enabled)
    )
