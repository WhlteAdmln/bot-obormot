# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Preparation of still images for the multimodal LLM request."""

import base64
import io

from PIL import Image, ImageOps

from bot_obormot.errors import MediaError
from bot_obormot.services.media.limits import MAX_IMAGE_DIMENSION, MAX_IMAGE_PIXELS
from bot_obormot.services.media.texts import IMAGE_RESOLUTION_TOO_LARGE

_TRANSPARENCY_KEY = "transparency"


def prepare_image(image_data: bytes) -> str:
    """Convert an image to Base64-encoded JPEG."""
    try:
        return _encode(image_data)
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        msg = IMAGE_RESOLUTION_TOO_LARGE
        raise MediaError(msg) from error


def _encode(image_data: bytes) -> str:
    """Encode an image within the resolution limit as a JPEG data URL."""
    with Image.open(io.BytesIO(image_data)) as source:
        width, height = source.size

        if width * height > MAX_IMAGE_PIXELS:
            msg = IMAGE_RESOLUTION_TOO_LARGE
            raise MediaError(msg)

        source.thumbnail((MAX_IMAGE_DIMENSION, MAX_IMAGE_DIMENSION))
        image = ImageOps.exif_transpose(source)

        if image.mode in {"RGBA", "LA"} or _TRANSPARENCY_KEY in image.info:
            image = image.convert("RGBA")
            background = Image.new("RGB", image.size, "white")
            background.paste(
                image,
                mask=image.getchannel("A"),
            )
            image = background
        else:
            image = image.convert("RGB")

        output = io.BytesIO()
        image.save(output, format="JPEG", quality=85, optimize=True)

    encoded = base64.b64encode(output.getvalue()).decode("ascii")

    return f"data:image/jpeg;base64,{encoded}"
