# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Repeat of Telegram requests that flood control rejected."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.exceptions import TelegramRetryAfter
from aiogram.methods import SendChatAction, SendMessageDraft, SendRichMessageDraft
from typing_extensions import override

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiogram import Bot
    from aiogram.client.session.middlewares.base import NextRequestMiddlewareType
    from aiogram.methods import Response, TelegramMethod
    from aiogram.methods.base import TelegramType

logger = logging.getLogger("bot_obormot.services.telegram")

MAX_REPEATS = 2
MAX_WAIT_SECONDS = 30
UNREPEATED_METHODS = (SendChatAction, SendMessageDraft, SendRichMessageDraft)


class FloodControlMiddleware(BaseRequestMiddleware):
    """Wait out Telegram flood control and send the rejected request again.

    A flood control answer (HTTP 429) means that Telegram did not execute the
    request, so a repeat cannot duplicate a message. The repeats are limited in
    number and in total wait, and drafts and chat actions are not repeated, since
    the next one replaces a skipped one.
    """

    def __init__(
        self, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
    ) -> None:
        """Remember how to wait between the attempts."""
        self._sleep = sleep

    @override
    async def __call__(
        self,
        make_request: NextRequestMiddlewareType[TelegramType],
        bot: Bot,
        method: TelegramMethod[TelegramType],
    ) -> Response[TelegramType]:
        """Send the request and repeat it after flood control within the limits."""
        waited = 0
        for _ in range(MAX_REPEATS):
            try:
                return await make_request(bot, method)
            except TelegramRetryAfter as error:
                waited += error.retry_after
                if isinstance(method, UNREPEATED_METHODS) or waited > MAX_WAIT_SECONDS:
                    raise
                logger.warning(
                    "Telegram flood control delays %s by %d seconds",
                    method.__api_method__,
                    error.retry_after,
                )
                await self._sleep(error.retry_after)
        return await make_request(bot, method)
