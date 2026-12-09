# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Register application middleware and root routers."""

from aiogram import Dispatcher, F
from aiogram.enums import ChatType

from bot_obormot.app.dependencies import check_dependencies
from bot_obormot.app.description import describe_bot
from bot_obormot.app.groups import forbid_groups
from bot_obormot.handlers import admin, errors, routers, start
from bot_obormot.handlers.chat import handler as chat
from bot_obormot.handlers.chat.handler import ChatRuntime
from bot_obormot.middlewares.access import AccessMiddleware
from bot_obormot.middlewares.arrival_order import ArrivalOrderMiddleware
from bot_obormot.middlewares.prompt_expiry import PromptExpiryMiddleware
from bot_obormot.middlewares.temporary_messages import (
    TemporaryMessagesCleanupMiddleware,
)
from bot_obormot.middlewares.throttle import ThrottleMiddleware
from bot_obormot.middlewares.turn_release import TurnReleaseMiddleware
from bot_obormot.services.arrival import ArrivalOrder
from bot_obormot.services.capabilities import detect_capabilities
from bot_obormot.services.chat.aggregation import (
    MESSAGE_AGGREGATION_WINDOW,
    MediaGroupCollector,
    MessageAggregator,
)
from bot_obormot.services.chat.locks import UserLocks
from bot_obormot.services.database import Database
from bot_obormot.services.llm.client import LLMClient
from bot_obormot.services.media import MediaSlots
from bot_obormot.services.telegram.limit import FileLimit
from bot_obormot.settings import Settings, get_settings


def configure_dispatcher(
    dispatcher: Dispatcher,
    settings: Settings | None = None,
    llm_client: LLMClient | None = None,
    message_aggregator: MessageAggregator | None = None,
    database: Database | None = None,
    user_locks: UserLocks | None = None,
) -> Dispatcher:
    """Attach middleware and routers to the configured Dispatcher."""
    if settings is None:
        settings = get_settings()
    dispatcher.workflow_data["settings"] = settings
    if dispatcher.workflow_data.get("capabilities") is None:
        dispatcher.workflow_data["capabilities"] = detect_capabilities(settings)
    if llm_client is not None:
        dispatcher.workflow_data["llm_client"] = llm_client
    if message_aggregator is None:
        message_aggregator = MessageAggregator()
    dispatcher.workflow_data["message_aggregator"] = message_aggregator
    if database is not None:
        dispatcher.workflow_data["database"] = database
    if user_locks is None:
        user_locks = UserLocks()
    dispatcher.workflow_data["user_locks"] = user_locks
    # One downloader and one set of media slots per bot keep their limits
    # in the bot's event loop.
    chat_runtime = ChatRuntime(
        message_aggregator=message_aggregator,
        media_groups=MediaGroupCollector(),
        user_locks=user_locks,
        limit=FileLimit(settings.TELEGRAM_MAX_FILE_MB),
        media_slots=MediaSlots(),
        settings=settings,
    )

    # The bot works only in private chats: history and the system prompt belong
    # to the user, so a shared chat could expose them to other people. The root
    # filters drop other chats before the inner middleware counts or checks them.
    dispatcher.message.filter(F.chat.type == ChatType.PRIVATE)
    dispatcher.stopped_message_generation.filter(F.chat.type == ChatType.PRIVATE)
    # Record the arrival order before the filters run, free the turns of
    # handlers that do not keep it, then throttle, check access, clean up
    # temporary messages and close an expired prompt input, whose notice the
    # cleanup thus keeps until the next message. A stopped answer only checks
    # access.
    access = AccessMiddleware()
    dispatcher.message.outer_middleware(
        ArrivalOrderMiddleware(ArrivalOrder(MESSAGE_AGGREGATION_WINDOW))
    )
    dispatcher.message.middleware(TurnReleaseMiddleware())
    dispatcher.message.middleware(ThrottleMiddleware())
    dispatcher.message.middleware(access)
    dispatcher.message.middleware(TemporaryMessagesCleanupMiddleware())
    dispatcher.message.middleware(PromptExpiryMiddleware())
    dispatcher.stopped_message_generation.middleware(access)

    # Router order matters: the general chat router must be last.
    dispatcher.include_router(start.create_router())
    dispatcher.include_router(admin.create_router())
    dispatcher.include_router(routers.create_router())
    dispatcher.include_router(chat.create_router(chat_runtime))
    dispatcher.include_router(errors.create_router())

    dispatcher.startup.register(check_dependencies)
    dispatcher.startup.register(forbid_groups)
    dispatcher.startup.register(describe_bot)

    return dispatcher
