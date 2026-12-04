# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""The place of one message in the arrival order of its user."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

ORDER_FLAG = "arrival_order"

logger = logging.getLogger("bot_obormot.services.arrival.turn")


class ArrivalTurn:
    """Place of one message among the unfinished messages of its user.

    The turn comes once every earlier message of the user has released its
    own turn, so a message that overtook an earlier one on its way can wait
    for it.
    """

    def __init__(
        self,
        earlier: tuple[ArrivalTurn, ...],
        timeout: float,
        leave: Callable[[ArrivalTurn], None],
    ) -> None:
        """Remember the earlier turns, the bound of the wait and the exit."""
        self._earlier = earlier
        self._timeout = timeout
        self._leave = leave
        self._gone = asyncio.Event()

    async def wait(self) -> None:
        """Wait until every earlier turn is released or the timeout expires."""
        try:
            await asyncio.wait_for(
                asyncio.gather(*(turn.released() for turn in self._earlier)),
                timeout=self._timeout,
            )
        except TimeoutError:
            logger.warning(
                "Arrival turn went ahead after waiting %.1fs for earlier messages",
                self._timeout,
            )

    async def released(self) -> None:
        """Return once the turn is released."""
        await self._gone.wait()

    def release(self) -> None:
        """Let the later messages of the user go ahead; repeated calls do nothing."""
        if self._gone.is_set():
            return
        self._gone.set()
        self._leave(self)
