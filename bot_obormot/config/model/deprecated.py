# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Deprecated setting names, their replacements and the warnings they produce."""

from collections.abc import Mapping

# Each deprecated name fills the settings that replaced it while they are unset.
_DEPRECATED_SETTINGS: dict[str, tuple[str, ...]] = {
    "AUDIODOC_URL": ("TRANSCRIPTION_BASE_URL", "DOCUMENT_BASE_URL"),
    "AUDIODOC_AUDIO_KEY": ("TRANSCRIPTION_API_KEY",),
    "AUDIODOC_DOCUMENT_KEY": ("DOCUMENT_API_KEY",),
    "AUDIODOC_AUDIO_TIMEOUT": ("TRANSCRIPTION_TIMEOUT",),
    "AUDIODOC_DOCUMENT_TIMEOUT": ("DOCUMENT_TIMEOUT",),
}

DEPRECATED_SETTING_NAMES = frozenset(_DEPRECATED_SETTINGS)

_REPLACED_BY = {
    new_name: old_name
    for old_name, new_names in _DEPRECATED_SETTINGS.items()
    for new_name in new_names
}


def effective_setting_name(name: str, environ: Mapping[str, str]) -> str:
    """Return the name to read: the deprecated one when only it is set."""
    old_name = _REPLACED_BY.get(name)
    if old_name is not None and name not in environ and old_name in environ:
        return old_name
    return name


def deprecated_setting_warnings(environ: Mapping[str, str]) -> list[str]:
    """Return one warning for every deprecated setting that still has a value."""
    return [
        f"{name} is deprecated: use {' and '.join(new_names)} instead."
        for name, new_names in _DEPRECATED_SETTINGS.items()
        if environ.get(name, "").strip()
    ]
