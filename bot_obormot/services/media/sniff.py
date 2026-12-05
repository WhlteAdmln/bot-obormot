# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Detect the actual media type from the content signature."""

from bot_obormot.errors import MediaError
from bot_obormot.services.media.texts import (
    HEIC_NOT_SUPPORTED,
    MEDIA_TYPE_MISMATCH,
    UNSUPPORTED_OR_DAMAGED_MEDIA_FILE,
)

GZIP_MAGIC = b"\x1f\x8b"
EBML_MAGIC = b"\x1a\x45\xdf\xa3"
FTYP_MARKER = b"ftyp"
JPEG_MAGIC = b"\xff\xd8\xff"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
RIFF_MAGIC = b"RIFF"
WEBP_MARKER = b"WEBP"
BMP_MAGIC = b"BM"
VIDEO_TYPES = {"webm", "mp4", "video"}
AVIF_BRANDS = frozenset({b"avif", b"avis"})
HEIF_CONTAINER_BRANDS = frozenset({b"mif1", b"msf1"})
HEIC_BRANDS = frozenset({b"heic", b"heix", b"heim", b"heis", b"hevc", b"hevx"})
# Length of the ISO BMFF header (size + "ftyp" + brand) and of the RIFF header.
_MIN_HEADER_LENGTH = 12
# Offset of the compatible brands after the major brand and the minor version.
_COMPATIBLE_BRANDS_OFFSET = 16
_BRAND_LENGTH = 4
_PREFIX_MEDIA_TYPES = (
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
    # TGS is gzip-compressed JSON. validate_tgs performs full stream validation.
    (GZIP_MAGIC, "tgs"),
    (EBML_MAGIC, "webm"),
)


def sniff_media_type(data: bytes) -> str | None:
    """Detect a supported media type from the leading signature, refusing HEIC."""
    for signature, media_type in _PREFIX_MEDIA_TYPES:
        if data.startswith(signature):
            return media_type

    # ISO Base Media File Format: ftyp box + four-byte major brand.
    if len(data) >= _MIN_HEADER_LENGTH and data[4:8] == FTYP_MARKER:
        return _iso_media_type(data)

    is_image = (
        data[:3] == JPEG_MAGIC  # JPEG
        or data[:8] == PNG_MAGIC  # PNG
        or (
            len(data) >= _MIN_HEADER_LENGTH
            and data[:4] == RIFF_MAGIC
            and data[8:12] == WEBP_MARKER
        )
        or data[:2] == BMP_MAGIC  # BMP
        or data[:4] in {b"II*\x00", b"MM\x00*"}  # TIFF
    )

    return "image" if is_image else None


def _compatible_brands(data: bytes) -> frozenset[bytes]:
    """Read the compatible brands of the ftyp box that opens the file."""
    end = min(int.from_bytes(data[:4], "big"), len(data))
    return frozenset(
        data[offset : offset + _BRAND_LENGTH]
        for offset in range(
            _COMPATIBLE_BRANDS_OFFSET, end - _BRAND_LENGTH + 1, _BRAND_LENGTH
        )
    )


def _iso_media_type(data: bytes) -> str:
    """Tell an AVIF image and a HEIC image from a video by the ftyp brands."""
    major = data[8:12]
    if major in AVIF_BRANDS or (
        major in HEIF_CONTAINER_BRANDS and AVIF_BRANDS & _compatible_brands(data)
    ):
        return "image"
    if major in HEIC_BRANDS | HEIF_CONTAINER_BRANDS:
        msg = HEIC_NOT_SUPPORTED
        raise MediaError(msg)
    return "mp4"


def verify_declared_type(data: bytes, declared: str) -> None:
    """Reject a file whose signature does not match its declared media type."""
    actual = sniff_media_type(data)

    if actual is None:
        msg = UNSUPPORTED_OR_DAMAGED_MEDIA_FILE
        raise MediaError(msg)

    same_video_family = declared in VIDEO_TYPES and actual in VIDEO_TYPES

    if actual != declared and not same_video_family:
        msg = MEDIA_TYPE_MISMATCH
        raise MediaError(msg)
