# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Build validated settings from an environment mapping."""

from collections.abc import Mapping
from pathlib import Path
from typing import TypedDict

from bot_obormot.config.model.deprecated import effective_setting_name
from bot_obormot.config.model.readers import EnvironmentReader
from bot_obormot.config.model.schema import Settings
from bot_obormot.config.prompts import load_system_prompt_file
from bot_obormot.env_readers import get_home_dir, resolve_home_path

_LOCAL_SERVER_FILE_MB = 2000


class _TelegramSettings(TypedDict):
    """The Bot API server settings, read together since the file limit needs both."""

    TELEGRAM_API_URL: str
    TELEGRAM_API_LOCAL: bool
    TELEGRAM_MAX_FILE_MB: int


class ConfigError(ValueError):
    """Raised when one or more environment settings are invalid."""

    def __init__(self, errors: list[str]) -> None:
        """Initialize the error with every invalid setting."""
        self.errors = tuple(errors)
        super().__init__("Invalid configuration:\n" + "\n".join(errors))


class _SettingsLoader:
    """Read validated settings from one environment mapping."""

    def __init__(self, environ: Mapping[str, str]) -> None:
        self.reader = EnvironmentReader(environ)
        self.defaults = Settings()

    def _name(self, name: str) -> str:
        return effective_setting_name(name, self.reader.environ)

    def _read_token_counting(self) -> str:
        value = self.reader.read_str(
            "LLM_TOKEN_COUNTING",
            self.defaults.LLM_TOKEN_COUNTING,
            strip=True,
            lower=True,
        )

        if value not in {"auto", "llamacpp", "estimate"}:
            self.reader.errors.append(
                "LLM_TOKEN_COUNTING must be auto, llamacpp, or estimate"
            )
            return self.defaults.LLM_TOKEN_COUNTING

        return value

    def _read_database_path(self) -> str:
        value = self.reader.read_str(
            "DATABASE_PATH",
            self.defaults.DATABASE_PATH,
            strip=True,
        )

        # Relative paths resolve against the application home directory.
        return str(resolve_home_path(value, get_home_dir(self.reader.environ)))

    def _read_system_prompt_path(self) -> str:
        value = self.reader.read_str(
            "SYSTEM_PROMPT_PATH",
            "",
            strip=True,
        )

        if not value:
            return ""

        # Relative paths resolve against the application home directory.
        return str(resolve_home_path(value, get_home_dir(self.reader.environ)))

    def _read_system_prompt(self, path: str) -> str:
        if not path:
            return self.defaults.DEFAULT_SYSTEM_PROMPT

        try:
            return load_system_prompt_file(Path(path))
        except ValueError as error:
            self.reader.errors.append(f"SYSTEM_PROMPT_PATH: {error}")
            return self.defaults.DEFAULT_SYSTEM_PROMPT

    def _read_history_maximum(self) -> int:
        """Return the highest history limit that can be set."""
        return self.reader.read_int(
            "MAX_HISTORY_EXCHANGES",
            self.defaults.MAX_HISTORY_EXCHANGES,
        )

    def _read_show_reasoning(self) -> bool:
        """Return whether the draft shows the reasoning of the model."""
        return self.reader.read_bool(
            "LLM_SHOW_REASONING",
            default=self.defaults.LLM_SHOW_REASONING,
        )

    def _read_telegram_api_url(self) -> str:
        """Return the base URL of the Bot API server; empty means the cloud API."""
        return self.reader.read_url(
            "TELEGRAM_API_URL",
            self.defaults.TELEGRAM_API_URL,
            strip=True,
        )

    def _read_telegram_api_local(self) -> bool:
        """Return whether the Bot API server is local, which needs its URL."""
        local = self.reader.read_bool(
            "TELEGRAM_API_LOCAL",
            default=self.defaults.TELEGRAM_API_LOCAL,
        )
        if local and not self.reader.read_str("TELEGRAM_API_URL", "", strip=True):
            self.reader.errors.append(
                "TELEGRAM_API_LOCAL=true requires TELEGRAM_API_URL"
            )
            return self.defaults.TELEGRAM_API_LOCAL
        return local

    def _read_telegram_max_file_mb(self, *, local: bool) -> int:
        """Return the download limit in MiB; above the cloud limit it needs --local."""
        cloud = self.defaults.TELEGRAM_MAX_FILE_MB
        value = self.reader.read_int(
            "TELEGRAM_MAX_FILE_MB",
            cloud,
            maximum=_LOCAL_SERVER_FILE_MB,
        )
        if value > cloud and not local:
            self.reader.errors.append(
                f"TELEGRAM_MAX_FILE_MB above {cloud} requires TELEGRAM_API_LOCAL=true"
            )
            return cloud
        return value

    def _read_telegram(self) -> _TelegramSettings:
        """Return the Bot API server settings and the file limit they allow."""
        url = self._read_telegram_api_url()
        local = self._read_telegram_api_local()
        return _TelegramSettings(
            TELEGRAM_API_URL=url,
            TELEGRAM_API_LOCAL=local,
            TELEGRAM_MAX_FILE_MB=self._read_telegram_max_file_mb(local=local),
        )

    def load(self) -> Settings:
        """Build settings and raise one error containing all invalid values."""
        defaults = self.defaults
        system_prompt_path = self._read_system_prompt_path()
        maximum = self._read_history_maximum()

        result = Settings(
            BOT_TOKEN=self.reader.read_str(
                "BOT_TOKEN",
                defaults.BOT_TOKEN,
                strip=True,
            ),
            LOG_LEVEL=self.reader.read_log_level(defaults.LOG_LEVEL),
            SUPERVISOR_ID=self.reader.read_int(
                "SUPERVISOR_ID",
                defaults.SUPERVISOR_ID,
                required=True,
            ),
            ALLOWED_USERS=self.reader.read_ids("ALLOWED_USERS"),
            ALLOW_ALL_USERS=self.reader.read_bool(
                "ALLOW_ALL_USERS",
                default=defaults.ALLOW_ALL_USERS,
            ),
            **self._read_telegram(),
            LLM_BASE_URL=self.reader.read_url(
                "LLM_BASE_URL",
                defaults.LLM_BASE_URL,
            ),
            LLM_API_KEY=self.reader.read_str(
                "LLM_API_KEY",
                defaults.LLM_API_KEY,
            ),
            LLM_MODEL=self.reader.read_str(
                "LLM_MODEL",
                defaults.LLM_MODEL,
            ),
            LLM_TEMPERATURE=self.reader.read_float(
                "LLM_TEMPERATURE",
                defaults.LLM_TEMPERATURE,
                minimum=0.0,
            ),
            LLM_TOP_P=self.reader.read_float(
                "LLM_TOP_P",
                defaults.LLM_TOP_P,
                minimum=0.0,
                maximum=1.0,
            ),
            LLM_MAX_TOKENS=self.reader.read_int(
                "LLM_MAX_TOKENS",
                defaults.LLM_MAX_TOKENS,
            ),
            LLM_TIMEOUT=self.reader.read_int(
                "LLM_TIMEOUT",
                defaults.LLM_TIMEOUT,
            ),
            LLM_CONTEXT_SIZE=self.reader.read_optional_int("LLM_CONTEXT_SIZE"),
            LLM_TOKEN_COUNTING=self._read_token_counting(),
            LLM_MAX_CONCURRENT_GENERATIONS=self.reader.read_int(
                "LLM_MAX_CONCURRENT_GENERATIONS",
                defaults.LLM_MAX_CONCURRENT_GENERATIONS,
            ),
            LLM_SHOW_REASONING=self._read_show_reasoning(),
            DEFAULT_HISTORY_EXCHANGES=min(defaults.DEFAULT_HISTORY_EXCHANGES, maximum),
            MAX_HISTORY_EXCHANGES=maximum,
            MAX_STORED_EXCHANGES=self.reader.read_int(
                "MAX_STORED_EXCHANGES",
                defaults.MAX_STORED_EXCHANGES,
            ),
            DATABASE_PATH=self._read_database_path(),
            DEFAULT_SYSTEM_PROMPT=self._read_system_prompt(system_prompt_path),
            TRANSCRIPTION_BASE_URL=self.reader.read_url(
                self._name("TRANSCRIPTION_BASE_URL"),
                defaults.TRANSCRIPTION_BASE_URL,
                strip=True,
            ),
            TRANSCRIPTION_API_KEY=self.reader.read_str(
                self._name("TRANSCRIPTION_API_KEY"),
                defaults.TRANSCRIPTION_API_KEY,
                strip=True,
            ),
            TRANSCRIPTION_TIMEOUT=self.reader.read_int(
                self._name("TRANSCRIPTION_TIMEOUT"),
                defaults.TRANSCRIPTION_TIMEOUT,
            ),
            DOCUMENT_BASE_URL=self.reader.read_url(
                self._name("DOCUMENT_BASE_URL"),
                defaults.DOCUMENT_BASE_URL,
                strip=True,
            ),
            DOCUMENT_API_KEY=self.reader.read_str(
                self._name("DOCUMENT_API_KEY"),
                defaults.DOCUMENT_API_KEY,
                strip=True,
            ),
            DOCUMENT_TIMEOUT=self.reader.read_int(
                self._name("DOCUMENT_TIMEOUT"),
                defaults.DOCUMENT_TIMEOUT,
            ),
        )

        if self.reader.errors:
            raise ConfigError(self.reader.errors)

        return result


def load_settings(environ: Mapping[str, str]) -> Settings:
    """Build settings from an environment mapping and collect validation errors."""
    return _SettingsLoader(environ).load()
