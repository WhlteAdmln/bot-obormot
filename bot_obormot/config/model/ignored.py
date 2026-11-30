# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Settings that the bot no longer reads and the warnings they produce."""

from collections.abc import Mapping

_IGNORED_SETTINGS = {
    "ADMIN_IDS": "administrators are managed with /admin_add and /admin_remove",
}


def ignored_setting_warnings(environ: Mapping[str, str]) -> list[str]:
    """Return one warning for every ignored setting that still has a value."""
    return [
        f"{name} is ignored: {reason}."
        for name, reason in _IGNORED_SETTINGS.items()
        if environ.get(name, "").strip()
    ]
