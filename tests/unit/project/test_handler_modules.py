# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for project handler modules."""

from bot_obormot.fsm.keys import PROMPT_FLOW_KEY, TEMPORARY_MESSAGES_KEY
from bot_obormot.fsm.states import PromptStates
from bot_obormot.handlers.admin import handler as admin_handler
from bot_obormot.handlers.history import basic as history_basic
from bot_obormot.handlers.history import limits as history_limits
from bot_obormot.handlers.start import handler as start_handler
from bot_obormot.middlewares import access as access_middleware
from bot_obormot.middlewares.temporary_messages import (
    TemporaryMessagesCleanupMiddleware,
)


def test_defines_the_waiting_for_prompt_state() -> None:
    assert PromptStates.waiting_for_prompt is not None, "prompt state is missing"


def test_names_the_prompt_flow_key() -> None:
    expected_prompt_flow_key = "prompt_flow_message_ids"
    assert expected_prompt_flow_key == PROMPT_FLOW_KEY, "prompt flow key changed"


def test_names_the_temporary_messages_key() -> None:
    expected_temporary_messages_key = "temporary_message_ids"
    assert expected_temporary_messages_key == TEMPORARY_MESSAGES_KEY, (
        "temporary messages key changed"
    )


def test_loads_the_cleanup_middleware_from_its_canonical_module() -> None:
    expected_module = "bot_obormot.middlewares.temporary_messages.middleware"
    assert expected_module == TemporaryMessagesCleanupMiddleware.__module__, (
        "middleware is defined in an unexpected module"
    )


def test_settings_migrated_modules_do_not_import_legacy_config() -> None:
    modules = (
        admin_handler,
        history_basic,
        history_limits,
        start_handler,
        access_middleware,
    )

    legacy_module = "config"
    assert all(legacy_module not in vars(module) for module in modules), (
        "a migrated module still imports the legacy config"
    )
