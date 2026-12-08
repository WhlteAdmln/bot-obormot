# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Safely validate and extract frames from Telegram TGS stickers."""

import importlib
import importlib.util
import json
import logging
import tempfile
import zlib
from pathlib import Path
from types import ModuleType

from bot_obormot.errors import MediaError
from bot_obormot.services.media.animation.jpeg import image_to_bytes
from bot_obormot.services.media.animation.sampling import sample_frame_indices
from bot_obormot.services.media.texts import (
    TGS_INVALID_CONTENT,
    TGS_INVALID_FILE,
    TGS_INVALID_SIZE,
    TGS_SUPPORT_UNAVAILABLE,
    TGS_TOO_LARGE_AFTER_DECOMPRESSION,
    TGS_TOO_LARGE_OR_EMPTY,
)

logger = logging.getLogger("bot_obormot.services.media.animation.tgs")

# Telegram limits TGS file size; leave room for valid stickers.
MAX_TGS_COMPRESSED = 256 * 1024
MAX_TGS_JSON = 4 * 1024 * 1024
MAX_TGS_SIDE = 1024
_RLOTTIE_MODULE = "rlottie_python"


def tgs_support_available() -> bool:
    """Return whether the optional animated-sticker decoder is installed."""
    try:
        return importlib.util.find_spec(_RLOTTIE_MODULE) is not None
    except (ImportError, ValueError):
        return False


def log_tgs_support() -> None:
    """Warn at startup when the optional animated-sticker decoder is missing."""
    if not tgs_support_available():
        logger.warning(
            "Animated stickers use only their thumbnail: install the optional extra "
            '`pip install "bot-obormot[tgs]"` (needs a C compiler and CMake).'
        )


def _load_rlottie() -> ModuleType:
    """Import the optional decoder or raise a user-facing media error."""
    try:
        return importlib.import_module(_RLOTTIE_MODULE)
    except ImportError as error:
        msg = TGS_SUPPORT_UNAVAILABLE
        raise MediaError(msg) from error


def validate_tgs(data: bytes) -> None:
    """Validate gzip, JSON size, and canvas before passing data to rlottie."""
    if not data or len(data) > MAX_TGS_COMPRESSED:
        msg = TGS_TOO_LARGE_OR_EMPTY
        raise MediaError(msg)

    document = _decode_document(_decompress(data))

    if not _has_valid_canvas(document):
        msg = TGS_INVALID_SIZE
        raise MediaError(msg)


def _decompress(data: bytes) -> bytes:
    """Decompress one gzip stream that fits within the JSON size limit."""
    # A window size of 31 selects the gzip container.
    decompressor = zlib.decompressobj(wbits=31)

    try:
        # +1 distinguishes the exact size limit from an oversized payload
        # without decompressing the entire potentially huge stream.
        raw = decompressor.decompress(data, MAX_TGS_JSON + 1)
    except zlib.error as error:
        msg = TGS_INVALID_FILE
        raise MediaError(msg) from error

    if len(raw) > MAX_TGS_JSON or decompressor.unconsumed_tail:
        msg = TGS_TOO_LARGE_AFTER_DECOMPRESSION
        raise MediaError(msg)

    if not decompressor.eof:
        msg = TGS_INVALID_FILE
        raise MediaError(msg)

    # Reject trailing data and concatenated gzip streams.
    if decompressor.unused_data:
        msg = TGS_INVALID_FILE
        raise MediaError(msg)

    return raw


def _decode_document(raw: bytes) -> object:
    """Parse the decompressed Lottie JSON document."""
    try:
        return json.loads(raw)
    except (ValueError, RecursionError) as error:
        msg = TGS_INVALID_CONTENT
        raise MediaError(msg) from error


def _has_valid_canvas(document: object) -> bool:
    """Check that the document declares a canvas within the size limit."""
    width = document.get("w") if isinstance(document, dict) else None
    height = document.get("h") if isinstance(document, dict) else None

    return all(
        isinstance(side, int)
        and not isinstance(side, bool)
        and 0 < side <= MAX_TGS_SIDE
        for side in (width, height)
    )


def extract_tgs(data: bytes) -> list[bytes]:
    """Validate TGS and extract evenly distributed frames."""
    validate_tgs(data)

    # rlottie is a native decoder. Import it only after validation so
    # malformed and oversized data never reaches it.
    rlottie_module = _load_rlottie()
    lottie_animation_class = rlottie_module.LottieAnimation

    with tempfile.TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "sticker.tgs"
        path.write_bytes(data)

        with lottie_animation_class.from_tgs(str(path)) as animation:
            total = animation.lottie_animation_get_totalframe()

            if total <= 0:
                msg = "TGS animation has no frames"
                raise ValueError(msg)

            indices = sample_frame_indices(total)
            frames = []

            for index in indices:
                image = animation.render_pillow_frame(frame_num=index)
                frames.append(image_to_bytes(image))

            return frames
