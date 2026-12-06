# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the detection of the optional input kinds."""

import pytest

from bot_obormot.services.capabilities import detect_capabilities
from tests.support.settings import make_settings


@pytest.mark.parametrize(
    ("base_url", "expected"),
    [("http://10.20.30.40:8765", True), ("", False)],
)
def test_detects_audio_from_the_transcription_url(
    base_url: str, *, expected: bool
) -> None:
    settings = make_settings(TRANSCRIPTION_BASE_URL=base_url)
    capabilities = detect_capabilities(
        settings, which=lambda name: f"/opt/media/{name}", tgs_available=lambda: True
    )
    assert capabilities.audio is expected, "audio does not follow its base URL"


@pytest.mark.parametrize(
    ("base_url", "expected"),
    [("https://docs.internal.example:9443", True), ("", False)],
)
def test_detects_documents_from_the_document_url(
    base_url: str, *, expected: bool
) -> None:
    settings = make_settings(DOCUMENT_BASE_URL=base_url)
    capabilities = detect_capabilities(
        settings,
        which=lambda name: f"/usr/local/bin/{name}",
        tgs_available=lambda: True,
    )
    assert capabilities.documents is expected, "documents do not follow their base URL"


def test_detects_video_when_ffmpeg_and_ffprobe_exist() -> None:
    settings = make_settings(TRANSCRIPTION_BASE_URL="http://172.16.4.2:7000")
    capabilities = detect_capabilities(
        settings, which=lambda name: f"/snap/bin/{name}", tgs_available=lambda: False
    )
    assert capabilities.video is True, "video is off although both programs exist"


@pytest.mark.parametrize("missing", ["ffmpeg", "ffprobe"])
def test_disables_video_without_one_of_its_programs(missing: str) -> None:
    settings = make_settings(DOCUMENT_BASE_URL="http://192.168.77.3:8001")
    capabilities = detect_capabilities(
        settings,
        which=lambda name: None if name == missing else f"/opt/ff7/{name}",
        tgs_available=lambda: True,
    )
    assert capabilities.video is False, f"video is on without {missing}"


@pytest.mark.parametrize("available", [True, False])
def test_detects_animated_stickers_from_the_decoder(*, available: bool) -> None:
    settings = make_settings(LLM_MODEL="qwen3-vl-8b")
    capabilities = detect_capabilities(
        settings, which=lambda _name: None, tgs_available=lambda: available
    )
    assert capabilities.animated_stickers is available, (
        "animated stickers do not follow the decoder"
    )
