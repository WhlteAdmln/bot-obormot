# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the default media prompts."""

from types import SimpleNamespace

import pytest
from aiogram.types import MessageEntity

from bot_obormot.services.media.prompts import get_media_prompt
from bot_obormot.services.media.texts import (
    ANIMATION_MEDIA_PROMPT,
    IMAGE_MEDIA_PROMPT,
    STICKER_FRAME_MEDIA_PROMPT,
    STICKER_MEDIA_PROMPT,
)
from tests.support.media import make_message


@pytest.mark.parametrize(
    ("is_animated", "is_video"),
    [(True, False), (False, True)],
)
def test_get_media_prompt_says_that_only_one_frame_of_a_moving_sticker_is_sent(
    *,
    is_animated: bool,
    is_video: bool,
) -> None:
    message = make_message(
        sticker=SimpleNamespace(
            file_id="frame-only-664",
            is_animated=is_animated,
            is_video=is_video,
        ),
    )
    actual = get_media_prompt(message, "image")
    assert actual == STICKER_FRAME_MEDIA_PROMPT, "the single frame was not mentioned"


def test_get_media_prompt_keeps_the_sticker_prompt_for_a_static_sticker() -> None:
    message = make_message(
        sticker=SimpleNamespace(
            file_id="static-pear-41",
            is_animated=False,
            is_video=False,
        ),
    )
    actual = get_media_prompt(message, "image")
    assert actual == STICKER_MEDIA_PROMPT, "a static sticker got another prompt"


def test_get_media_prompt_gives_the_image_prompt_for_a_photo() -> None:
    message = make_message(photo=[SimpleNamespace(file_id="sunset-photo-12")])
    actual = get_media_prompt(message, "image")
    assert actual == IMAGE_MEDIA_PROMPT, "a photo got another prompt"


def test_get_media_prompt_takes_the_caption_of_the_message() -> None:
    caption = "Что за порода у этой собаки?"
    message = make_message(
        photo=[SimpleNamespace(file_id="dog-photo-88")], caption=caption
    )
    actual = get_media_prompt(message, "image")
    assert actual == caption, "the caption was not used as the prompt"


def test_get_media_prompt_gives_the_animation_prompt_for_a_gif() -> None:
    message = make_message(
        document=SimpleNamespace(file_id="spinning-globe-5", file_name="globe.gif")
    )
    actual = get_media_prompt(message, "gif")
    assert actual == ANIMATION_MEDIA_PROMPT, "a gif got another prompt"


def test_get_media_prompt_writes_address_of_caption_link() -> None:
    entity = MessageEntity(
        type="text_link", offset=7, length=5, url="https://shop.ru/9"
    )
    message = make_message(caption="Что за товар?", caption_entities=[entity])
    expected = "Что за товар (https://shop.ru/9)?"
    assert get_media_prompt(message, "image") == expected, "the caption lost its link"
