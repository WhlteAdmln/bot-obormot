# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Arrival order of the messages of each user."""

from bot_obormot.services.arrival.turn import ArrivalTurn


class ArrivalOrder:
    """Hand out turns in the order the messages of each user arrive.

    Only unreleased turns are kept, so a user without unfinished messages
    takes no memory.
    """

    def __init__(self, timeout: float) -> None:
        """Start without turns; every wait for a turn is bounded by the timeout."""
        self._timeout = timeout
        self._turns: dict[int, list[ArrivalTurn]] = {}

    def enter(self, user_id: int) -> ArrivalTurn:
        """Return a turn behind every unreleased turn of the user."""
        turns = self._turns.setdefault(user_id, [])
        turn = ArrivalTurn(
            tuple(turns), self._timeout, lambda gone: self._leave(user_id, gone)
        )
        turns.append(turn)
        return turn

    def _leave(self, user_id: int, turn: ArrivalTurn) -> None:
        turns = self._turns[user_id]
        turns.remove(turn)
        if not turns:
            del self._turns[user_id]
