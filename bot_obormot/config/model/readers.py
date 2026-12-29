# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Typed environment readers that collect validation errors."""

import re
from collections.abc import Mapping
from urllib.parse import urlsplit

from bot_obormot.env_readers import (
    get_bool,
    get_float,
    get_int,
    get_log_level,
    get_optional_int,
    parse_ids,
)

# http.client refuses to request a URL or a host containing C0 controls, space
# or DEL (CVE-2019-9740), so a base URL with one of them is never requestable.
_DISALLOWED_URL_CHARACTERS = re.compile(r"[\x00-\x20\x7f]")


def _is_http_url(value: str) -> bool:
    """Return whether the value is an http or https URL with a host."""
    try:
        parts = urlsplit(value)
    except ValueError:
        return False
    return parts.scheme in {"http", "https"} and bool(parts.hostname)


class EnvironmentReader:
    """Read typed values from one environment mapping and collect the errors."""

    def __init__(self, environ: Mapping[str, str]) -> None:
        """Copy the mapping and start with no errors."""
        self.environ = dict(environ)
        self.errors: list[str] = []

    def read_str(
        self,
        name: str,
        default: str,
        *,
        strip: bool = False,
        lower: bool = False,
    ) -> str:
        """Return a string value, optionally stripped and lowercased.

        A missing or blank value takes the default.
        """
        value = self.environ.get(name, "")
        value = value if value.strip() else default
        if strip:
            value = value.strip()
        return value.lower() if lower else value

    def read_url(self, name: str, default: str, *, strip: bool = False) -> str:
        """Return a base URL without trailing slashes or the default after an error.

        An empty URL is kept, since it disables the feature that uses it.
        """
        value = self.read_str(name, default, strip=strip).rstrip("/")
        if value and not _is_http_url(value):
            self.errors.append(
                f"Setting {name} must be an http or https URL with a host."
                f" Got: {value!r}"
            )
            return default
        if value and _DISALLOWED_URL_CHARACTERS.search(value):
            self.errors.append(
                f"Setting {name} must not contain spaces or control characters."
                f" Got: {value!r}"
            )
            return default
        return value

    def read_log_level(self, default: str) -> str:
        """Return the logging level or the default after recording an error."""
        try:
            return get_log_level(environ=self.environ)
        except ValueError as error:
            self.errors.append(str(error))
            return default

    def read_bool(self, name: str, *, default: bool) -> bool:
        """Return a boolean value or the default after recording an error."""
        try:
            return get_bool(
                name,
                default=default,
                environ=self.environ,
            )
        except ValueError as error:
            self.errors.append(str(error))
            return default

    def read_int(
        self,
        name: str,
        default: int,
        *,
        minimum: int = 1,
        maximum: int | None = None,
        required: bool = False,
    ) -> int:
        """Return an integer value or the default after recording an error."""
        raw_default = "" if required else str(default)
        try:
            return get_int(
                name,
                raw_default,
                minimum,
                maximum=maximum,
                environ=self.environ,
            )
        except ValueError as error:
            self.errors.append(str(error))
            return default

    def read_optional_int(self, name: str) -> int | None:
        """Return an optional integer or None after recording an error."""
        try:
            return get_optional_int(
                name,
                environ=self.environ,
            )
        except ValueError as error:
            self.errors.append(str(error))
            return None

    def read_float(
        self,
        name: str,
        default: float,
        *,
        minimum: float | None = None,
        maximum: float | None = None,
    ) -> float:
        """Return a float value or the default after recording an error."""
        try:
            return get_float(
                name,
                str(default),
                minimum=minimum,
                maximum=maximum,
                environ=self.environ,
            )
        except ValueError as error:
            self.errors.append(str(error))
            return default

    def read_ids(self, name: str) -> set[int]:
        """Return a set of Telegram IDs or an empty set after recording an error."""
        try:
            return parse_ids(name, environ=self.environ)
        except ValueError as error:
            self.errors.append(str(error))
            return set()
