# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Fake monotonic clock with readings chosen by the test."""


class FakeClock:
    """Return the given readings in turn and repeat the last one.

    A reading that is an exception is raised instead of returned.
    """

    def __init__(self, *readings: float | Exception) -> None:
        """Remember the readings to return."""
        self._readings = list(readings)

    def monotonic(self) -> float:
        """Return the next reading or raise it when it is an exception."""
        reading = (
            self._readings.pop(0) if len(self._readings) > 1 else self._readings[0]
        )
        if isinstance(reading, Exception):
            raise reading
        return reading


class FakeSleep:
    """Record the delays of a replaced asyncio.sleep without waiting."""

    def __init__(self) -> None:
        """Start with no recorded delays."""
        self.delays: list[float] = []

    async def __call__(self, delay: float) -> None:
        """Record the delay and return at once."""
        self.delays.append(delay)
