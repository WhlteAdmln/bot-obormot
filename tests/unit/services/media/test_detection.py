# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for media detection."""

import logging
from types import SimpleNamespace

import pytest
from aiogram.types import Video, VideoQuality

from bot_obormot.services import media
from bot_obormot.services.media import detection
from bot_obormot.services.media.detection import get_media_info
from bot_obormot.services.telegram.limit import FileLimit
from tests.support.media import make_message


def _video(file_size: int | None, qualities: list[VideoQuality] | None) -> Video:
    return Video(
        file_id="original-video-4k",
        file_unique_id="unique-original-91",
        width=3840,
        height=2160,
        duration=95,
        file_size=file_size,
        qualities=qualities,
    )


def _quality(file_id: str, codec: str, file_size: int | None) -> VideoQuality:
    return VideoQuality(
        file_id=file_id,
        file_unique_id=f"unique-{file_id}",
        width=1280,
        height=720,
        codec=codec,
        file_size=file_size,
    )


def test_get_media_info_prefers_photo_and_uses_largest_photo() -> None:
    message = make_message(
        photo=[SimpleNamespace(file_id="thumb-81"), SimpleNamespace(file_id="full-4k")],
    )
    expected = ("full-4k", "image")
    assert media.get_media_info(message, limit=FileLimit(20)) == expected, (
        "the largest photo was not used"
    )


def test_get_media_info_classifies_an_animated_sticker_as_tgs() -> None:
    message = make_message(
        sticker=SimpleNamespace(
            file_id="tgs-id",
            is_animated=True,
            is_video=False,
            thumbnail=None,
        ),
    )
    expected = ("tgs-id", "tgs")
    assert media.get_media_info(message, limit=FileLimit(20)) == expected, (
        "an animated sticker is not tgs"
    )


def test_get_media_info_classifies_a_video_sticker_as_webm() -> None:
    message = make_message(
        sticker=SimpleNamespace(
            file_id="webm-id",
            is_animated=False,
            is_video=True,
            thumbnail=None,
        ),
    )
    expected = ("webm-id", "webm")
    assert media.get_media_info(message, limit=FileLimit(20)) == expected, (
        "a video sticker is not webm"
    )


def test_get_media_info_takes_an_animated_sticker_thumbnail_without_rlottie() -> None:
    message = make_message(
        sticker=SimpleNamespace(
            file_id="lottie-cat-52",
            is_animated=True,
            is_video=False,
            thumbnail=SimpleNamespace(file_id="lottie-cat-thumb-52"),
        ),
    )
    expected = ("lottie-cat-thumb-52", "image")
    actual = get_media_info(message, limit=FileLimit(20), tgs_available=lambda: False)
    assert actual == expected, "the thumbnail of an animated sticker was not taken"


def test_get_media_info_takes_the_thumbnail_of_a_video_sticker_without_ffmpeg() -> None:
    message = make_message(
        sticker=SimpleNamespace(
            file_id="webm-duck-18",
            is_animated=False,
            is_video=True,
            thumbnail=SimpleNamespace(file_id="webm-duck-thumb-18"),
        ),
    )
    expected = ("webm-duck-thumb-18", "image")
    actual = get_media_info(message, limit=FileLimit(20), video_available=lambda: False)
    assert actual == expected, "the thumbnail of a video sticker was not taken"


def test_get_media_info_keeps_an_animated_sticker_when_rlottie_is_installed() -> None:
    message = make_message(
        sticker=SimpleNamespace(
            file_id="lottie-owl-7",
            is_animated=True,
            is_video=False,
            thumbnail=SimpleNamespace(file_id="lottie-owl-thumb-7"),
        ),
    )
    expected = ("lottie-owl-7", "tgs")
    actual = get_media_info(message, limit=FileLimit(20), tgs_available=lambda: True)
    assert actual == expected, "an animated sticker was replaced by its thumbnail"


def test_get_media_info_keeps_a_video_sticker_when_ffmpeg_is_installed() -> None:
    message = make_message(
        sticker=SimpleNamespace(
            file_id="webm-fox-305",
            is_animated=False,
            is_video=True,
            thumbnail=SimpleNamespace(file_id="webm-fox-thumb-305"),
        ),
    )
    expected = ("webm-fox-305", "webm")
    actual = get_media_info(message, limit=FileLimit(20), video_available=lambda: True)
    assert actual == expected, "a video sticker was replaced by its thumbnail"


def test_get_media_info_keeps_an_animated_sticker_without_a_thumbnail() -> None:
    message = make_message(
        sticker=SimpleNamespace(
            file_id="lottie-bare-930",
            is_animated=True,
            is_video=False,
            thumbnail=None,
        ),
    )
    expected = ("lottie-bare-930", "tgs")
    actual = get_media_info(message, limit=FileLimit(20), tgs_available=lambda: False)
    assert actual == expected, "an animated sticker without a thumbnail lost its file"


def test_get_media_info_classifies_a_gif_document_by_its_name() -> None:
    message = make_message(
        document=SimpleNamespace(
            file_id="gif-id",
            file_name="IMAGE.GIF",
            mime_type="application/octet-stream",
        ),
    )
    expected = ("gif-id", "gif")
    assert media.get_media_info(message, limit=FileLimit(20)) == expected, (
        "a gif document is not gif"
    )


def test_get_media_info_classifies_video_documents_by_mime_type() -> None:
    message = make_message(
        document=SimpleNamespace(
            file_id="video-id",
            file_name="clip.bin",
            mime_type="video/mp4",
        ),
    )
    expected = ("video-id", "mp4")
    assert media.get_media_info(message, limit=FileLimit(20)) == expected, (
        "a video mime type is not mp4"
    )


def test_get_media_info_classifies_a_gif_animation_as_gif() -> None:
    message = make_message(
        animation=SimpleNamespace(
            file_id="gif-animation-73",
            file_name="dancing cat.gif",
            mime_type="image/gif",
        ),
    )
    expected = ("gif-animation-73", "gif")
    assert media.get_media_info(message, limit=FileLimit(20)) == expected, (
        "a gif animation is not gif"
    )


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        (
            make_message(photo=[SimpleNamespace(file_id="photo-id")]),
            ("photo-id", "image"),
        ),
        (
            make_message(
                animation=SimpleNamespace(
                    file_id="animation-id",
                    file_name=None,
                    mime_type=None,
                ),
            ),
            ("animation-id", "mp4"),
        ),
        (
            make_message(
                video=SimpleNamespace(
                    file_id="video-id",
                    file_size=1_250_000,
                    qualities=None,
                ),
            ),
            ("video-id", "mp4"),
        ),
        (
            make_message(
                sticker=SimpleNamespace(
                    file_id="animated-id",
                    is_animated=True,
                    is_video=False,
                    thumbnail=None,
                ),
            ),
            ("animated-id", "tgs"),
        ),
        (
            make_message(
                sticker=SimpleNamespace(
                    file_id="video-sticker-id",
                    is_animated=False,
                    is_video=True,
                    thumbnail=None,
                ),
            ),
            ("video-sticker-id", "webm"),
        ),
        (
            make_message(
                sticker=SimpleNamespace(
                    file_id="static-sticker-id",
                    is_animated=False,
                    is_video=False,
                ),
            ),
            ("static-sticker-id", "image"),
        ),
        (
            make_message(
                document=SimpleNamespace(
                    file_id="gif-name",
                    file_name="IMAGE.GIF",
                    mime_type="application/octet-stream",
                ),
            ),
            ("gif-name", "gif"),
        ),
        (
            make_message(
                document=SimpleNamespace(
                    file_id="gif-mime",
                    file_name="image.bin",
                    mime_type="IMAGE/GIF",
                ),
            ),
            ("gif-mime", "gif"),
        ),
        (
            make_message(
                document=SimpleNamespace(
                    file_id="webm-name",
                    file_name="clip.WEBM",
                    mime_type=None,
                ),
            ),
            ("webm-name", "webm"),
        ),
        (
            make_message(
                document=SimpleNamespace(
                    file_id="webm-mime",
                    file_name="clip.bin",
                    mime_type="video/webm",
                ),
            ),
            ("webm-mime", "webm"),
        ),
        (
            make_message(
                document=SimpleNamespace(
                    file_id="mp4-name",
                    file_name="clip.MP4",
                    mime_type=None,
                ),
            ),
            ("mp4-name", "mp4"),
        ),
        (
            make_message(
                document=SimpleNamespace(
                    file_id="mp4-mime",
                    file_name="clip.bin",
                    mime_type="video/mp4",
                ),
            ),
            ("mp4-mime", "mp4"),
        ),
        (
            make_message(
                document=SimpleNamespace(
                    file_id="unknown-id",
                    file_name="report.pdf",
                    mime_type="application/pdf",
                ),
            ),
            (None, None),
        ),
        (make_message(), (None, None)),
    ],
)
def test_get_media_info_detects_message_media(
    message: SimpleNamespace,
    expected: tuple[str | None, str | None],
) -> None:
    assert get_media_info(message, limit=FileLimit(20)) == expected, (
        "the media was misdetected"
    )


def test_get_media_info_takes_the_largest_quality_that_fits_the_limit() -> None:
    qualities = [
        _quality("h264-480p", "h264", 4_812_337),
        _quality("h264-720p", "h264", 20 * 1024 * 1024 - 1_024),
        _quality("h264-1080p", "h264", 20 * 1024 * 1024 + 77),
    ]
    message = make_message(video=_video(48_000_000, qualities))
    expected = ("h264-720p", "mp4")
    assert get_media_info(message, limit=FileLimit(20)) == expected, (
        "the best fitting quality was missed"
    )


def test_get_media_info_prefers_an_h264_quality_over_a_larger_one() -> None:
    qualities = [
        _quality("hevc-1080p", "h265", 15_000_000),
        _quality("avc-720p", "h264", 9_300_421),
    ]
    message = make_message(video=_video(61_440_000, qualities))
    expected = ("avc-720p", "mp4")
    assert get_media_info(message, limit=FileLimit(20)) == expected, (
        "the h264 quality was not preferred"
    )


def test_get_media_info_skips_a_quality_of_unknown_size() -> None:
    qualities = [
        _quality("mystery-1080p", "h264", None),
        _quality("known-360p", "h264", 3_100_000),
    ]
    message = make_message(video=_video(33_554_432, qualities))
    expected = ("known-360p", "mp4")
    assert get_media_info(message, limit=FileLimit(20)) == expected, (
        "a quality of unknown size was taken"
    )


@pytest.mark.parametrize(
    "qualities",
    [None, [_quality("too-big-720p", "h264", 20 * 1024 * 1024 + 5)]],
)
def test_get_media_info_keeps_a_large_video_without_a_fitting_quality(
    qualities: list[VideoQuality] | None,
) -> None:
    message = make_message(video=_video(27_000_000, qualities))
    expected = ("original-video-4k", "mp4")
    assert get_media_info(message, limit=FileLimit(20)) == expected, (
        "a large video lost its own file"
    )


@pytest.mark.parametrize("file_size", [20 * 1024 * 1024, None])
def test_get_media_info_keeps_a_video_that_is_not_known_to_exceed_the_limit(
    file_size: int | None,
) -> None:
    qualities = [_quality("small-240p", "h264", 812_000)]
    message = make_message(video=_video(file_size, qualities))
    expected = ("original-video-4k", "mp4")
    assert get_media_info(message, limit=FileLimit(20)) == expected, (
        "a fitting video was replaced"
    )


def test_get_media_info_keeps_a_large_video_under_a_larger_limit() -> None:
    qualities = [_quality("mobile-480p", "h264", 6_118_904)]
    message = make_message(video=_video(48_000_000, qualities))
    expected = ("original-video-4k", "mp4")
    actual = get_media_info(message, limit=FileLimit(100))
    assert actual == expected, "a video under the configured limit was replaced"


def test_get_media_info_logs_the_smaller_quality_it_takes(
    caplog: pytest.LogCaptureFixture,
) -> None:
    qualities = [_quality("lite-540p", "h264", 7_654_321)]
    message = make_message(video=_video(52_428_800, qualities))
    with caplog.at_level(logging.INFO, logger=detection.logger.name):
        get_media_info(message, limit=FileLimit(20))
    expected = ["INFO"]
    actual = [record.levelname for record in caplog.records]
    assert actual == expected, "the smaller quality was not logged"
