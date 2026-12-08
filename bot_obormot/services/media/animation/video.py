# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Frame extraction from WEBM and MP4 videos through ffmpeg."""

import math
import shutil
import tempfile
from pathlib import Path

from PIL import Image

from bot_obormot.common.process import run_program
from bot_obormot.common.text import log_safe
from bot_obormot.errors import MediaError
from bot_obormot.services.media.animation.jpeg import image_to_bytes
from bot_obormot.services.media.animation.limits import (
    MAX_DIMENSION,
    MAX_DURATION,
    MAX_FRAMES,
    MAX_VIDEO_PIXELS,
    PROCESS_TIMEOUT,
)
from bot_obormot.services.media.sniff import EBML_MAGIC, FTYP_MARKER
from bot_obormot.services.media.texts import (
    UNSUPPORTED_VIDEO_FORMAT,
    VIDEO_RESOLUTION_TOO_LARGE,
)

# Minimum number of header bytes needed to see the MP4 "ftyp" marker.
_MIN_MP4_HEAD_LENGTH = 8
# The duration reported by ffprobe for streams without a known length.
_UNKNOWN_DURATION = "N/A"
# The name of the input video inside the working directory.
_INPUT_NAME = "animation.webm"
_PROGRAMS = ("ffmpeg", "ffprobe")


def video_support_available() -> bool:
    """Return whether the programs that extract video frames are on PATH."""
    return all(shutil.which(program) is not None for program in _PROGRAMS)


def _check_container(data: bytes) -> None:
    """Reject data that does not resemble a WEBM or MP4 container."""
    head = data[:12]
    is_webm = head[:4] == EBML_MAGIC
    is_mp4 = len(head) >= _MIN_MP4_HEAD_LENGTH and head[4:8] == FTYP_MARKER

    if not (is_webm or is_mp4):
        msg = UNSUPPORTED_VIDEO_FORMAT
        raise MediaError(msg)


def _probe_dimensions(working_directory: Path) -> tuple[int, int]:
    """Determine first-stream dimensions without enabling network protocols."""
    result = run_program(
        "ffprobe",
        [
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "csv=s=x:p=0",
            _INPUT_NAME,
        ],
        capture_output=True,
        timeout=PROCESS_TIMEOUT,
        cwd=working_directory,
        narrow_path=True,
    )

    if result.returncode != 0:
        msg = f"ffprobe error: {log_safe(result.stderr.decode(errors='replace'), 300)}"
        raise RuntimeError(msg)

    lines = result.stdout.decode(errors="replace").strip().splitlines()

    try:
        width, height = (int(part) for part in lines[0].split("x", 1))
    except (IndexError, ValueError) as error:
        msg = "Cannot determine video dimensions"
        raise ValueError(msg) from error

    if width <= 0 or height <= 0:
        msg = "Invalid video dimensions"
        raise ValueError(msg)

    return width, height


def _probe_duration(working_directory: Path) -> float:
    """Determine and validate the video duration without enabling network access."""
    probe = run_program(
        "ffprobe",
        [
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            _INPUT_NAME,
        ],
        capture_output=True,
        timeout=PROCESS_TIMEOUT,
        cwd=working_directory,
        narrow_path=True,
    )

    if probe.returncode != 0:
        msg = f"ffprobe error: {log_safe(probe.stderr.decode(errors='replace'), 300)}"
        raise RuntimeError(msg)

    duration_text = probe.stdout.decode().strip()

    if not duration_text or duration_text == _UNKNOWN_DURATION:
        msg = "Cannot determine video duration"
        raise ValueError(msg)

    duration = float(duration_text)

    if not math.isfinite(duration) or duration <= 0:
        msg = "Invalid video duration"
        raise ValueError(msg)

    return duration


def _write_filter_script(working_directory: Path, duration: float) -> None:
    """Write the ffmpeg filter script that bounds frame count and size."""
    fps = MAX_FRAMES / min(duration, MAX_DURATION)
    filter_path = working_directory / "video_filter.txt"
    filter_path.write_text(
        f"fps={fps},"
        f"scale={MAX_DIMENSION}:{MAX_DIMENSION}:"
        "force_original_aspect_ratio=decrease,"
        f"trim=duration={MAX_DURATION},"
        f"trim=end_frame={MAX_FRAMES}",
        encoding="utf-8",
    )


def _run_ffmpeg(working_directory: Path) -> None:
    """Extract bounded PNG frames of the probed stream with resource limits."""
    result = run_program(
        "ffmpeg",
        [
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-protocol_whitelist",
            "file",
            "-max_alloc",
            "1073741824",
            "-max_pixels",
            str(MAX_VIDEO_PIXELS),
            "-threads",
            "1",
            "-i",
            _INPUT_NAME,
            "-map",
            "0:v:0",
            "-filter_script:v",
            "video_filter.txt",
            "-y",
            "frame_%02d.png",
        ],
        capture_output=True,
        timeout=PROCESS_TIMEOUT,
        cwd=working_directory,
        narrow_path=True,
    )

    if result.returncode != 0:
        msg = f"ffmpeg error: {log_safe(result.stderr.decode(errors='replace'), 300)}"
        raise RuntimeError(msg)


def _read_frames(working_directory: Path) -> list[bytes]:
    """Read the extracted PNG frames as JPEG bytes."""
    files = sorted(working_directory.glob("frame_*.png"))

    if not files:
        msg = "No frames extracted from video"
        raise ValueError(msg)

    frames = []

    for file in files:
        with Image.open(file) as image:
            frames.append(image_to_bytes(image))

    return frames


def extract_video(data: bytes) -> list[bytes]:
    """Extract a limited number of frames from a WEBM or MP4 video."""
    _check_container(data)

    with tempfile.TemporaryDirectory() as temp_dir:
        working_directory = Path(temp_dir)
        (working_directory / _INPUT_NAME).write_bytes(data)

        duration = _probe_duration(working_directory)
        width, height = _probe_dimensions(working_directory)

        if width * height > MAX_VIDEO_PIXELS:
            msg = VIDEO_RESOLUTION_TOO_LARGE
            raise MediaError(msg)

        _write_filter_script(working_directory, duration)
        _run_ffmpeg(working_directory)
        return _read_frames(working_directory)
