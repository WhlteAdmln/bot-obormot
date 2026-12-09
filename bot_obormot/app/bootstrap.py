# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Create the Telegram Bot/Dispatcher and start the application."""

import logging
import os
from collections.abc import Mapping
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import PRODUCTION, TelegramAPIServer

from bot_obormot.app.lifecycle import run_application
from bot_obormot.app.logging_setup import configure_logging
from bot_obormot.app.routers import configure_dispatcher
from bot_obormot.config.token import is_valid_bot_token
from bot_obormot.env_readers import load_env_file
from bot_obormot.middlewares.correlation_id import CorrelationIdMiddleware
from bot_obormot.services.chat.aggregation import MessageAggregator
from bot_obormot.services.chat.locks import UserLocks
from bot_obormot.services.database import Database
from bot_obormot.services.llm.client import LLMClient
from bot_obormot.services.media.animation.tgs import log_tgs_support
from bot_obormot.services.media.safety import configure_pillow_limits
from bot_obormot.services.telegram.flood_control import FloodControlMiddleware
from bot_obormot.settings import (
    ConfigError,
    Settings,
    deprecated_setting_warnings,
    ignored_setting_warnings,
    load_settings,
)

logger = logging.getLogger("bot_obormot.main")


def log_access_mode(settings: Settings) -> None:
    """Log who can access the bot."""
    if settings.ALLOW_ALL_USERS:
        logger.warning("ACCESS MODE: open to everyone (ALLOW_ALL_USERS=true)")
    elif settings.ALLOWED_USERS:
        logger.info("ACCESS MODE: allowlist, %d users", len(settings.ALLOWED_USERS))
    else:
        logger.warning(
            "ACCESS MODE: only supervisor and administrators (ALLOWED_USERS is empty)"
        )


def log_ignored_settings(environ: Mapping[str, str]) -> None:
    """Warn about every setting that is still set but no longer read."""
    for warning in ignored_setting_warnings(environ):
        logger.warning(warning)


def log_deprecated_settings(environ: Mapping[str, str]) -> None:
    """Warn about every deprecated setting that is still set."""
    for warning in deprecated_setting_warnings(environ):
        logger.warning(warning)


def _telegram_server(settings: Settings) -> TelegramAPIServer:
    """Return the cloud Bot API or the configured Bot API server."""
    if not settings.TELEGRAM_API_URL:
        return PRODUCTION
    return TelegramAPIServer.from_base(
        settings.TELEGRAM_API_URL, is_local=settings.TELEGRAM_API_LOCAL
    )


def create_bot(settings: Settings) -> Bot:
    """Create a Telegram Bot that waits out flood control after validating its token."""
    if not is_valid_bot_token(settings.BOT_TOKEN):
        raise ConfigError(["BOT_TOKEN has an invalid format. Check .env"])
    session = AiohttpSession(api=_telegram_server(settings))
    session.middleware(FloodControlMiddleware())
    return Bot(token=settings.BOT_TOKEN, session=session)


def create_dispatcher(
    settings: Settings,
    llm_client: LLMClient,
    message_aggregator: MessageAggregator,
    database: Database,
    user_locks: UserLocks,
) -> Dispatcher:
    """Create a Dispatcher and attach middleware and routers."""
    dispatcher = Dispatcher()
    dispatcher.update.outer_middleware(CorrelationIdMiddleware())
    return configure_dispatcher(
        dispatcher, settings, llm_client, message_aggregator, database, user_locks
    )


async def main(env_file: Path | None = None) -> None:
    """Run the application entry point."""
    os.umask(0o077)

    load_env_file(env_file)
    settings = load_settings(os.environ)

    configure_logging(settings)
    configure_pillow_limits()
    log_tgs_support()
    log_ignored_settings(os.environ)
    log_deprecated_settings(os.environ)
    log_access_mode(settings)

    bot = create_bot(settings)
    llm_client = LLMClient(settings)
    message_aggregator = MessageAggregator()
    database = Database(settings)
    user_locks = UserLocks()
    dispatcher = create_dispatcher(
        settings, llm_client, message_aggregator, database, user_locks
    )
    await run_application(bot, dispatcher, llm_client, database)
