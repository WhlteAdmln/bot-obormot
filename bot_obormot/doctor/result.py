# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Result of one installation diagnostic check."""

from dataclasses import dataclass
from typing import Literal

CheckStatus = Literal["OK", "WARN", "FAIL"]
OK_STATUS: CheckStatus = "OK"
FAIL_STATUS: CheckStatus = "FAIL"


@dataclass(frozen=True, slots=True)
class DiagnosticCheck:
    """Describe the result of one diagnostic check."""

    name: str
    status: CheckStatus
    message: str
