"""Adds the breaks and rest a truck driver needs under US rules.
A 30 minute break after 8 hours of driving, and 10 hours of rest after 11.
"""

from dataclasses import dataclass
from math import ceil

HOUR = 3600
SHIFT = 11 * HOUR
NIGHT_REST = 10 * HOUR
BREAK_AFTER = 8 * HOUR
BREAK = HOUR // 2


@dataclass(frozen=True)
class Stop:
    """One break or rest: when it starts and how long it is."""

    kind: str
    drive_seconds: float
    duration: int


def planned_stops(drive_seconds: float) -> list[Stop]:
    """List every break and rest needed for this much driving."""
    stops = []
    for shift in range(ceil(drive_seconds / SHIFT)):
        start = shift * SHIFT
        if shift:
            stops.append(Stop("rest", start, NIGHT_REST))
        if drive_seconds > start + BREAK_AFTER:
            stops.append(Stop("break", start + BREAK_AFTER, BREAK))
    return stops


def elapsed_seconds(drive_seconds: float, stops: list[Stop]) -> float:
    """Total time since the start: driving time plus the stops so far."""
    return drive_seconds + sum(s.duration for s in stops if s.drive_seconds < drive_seconds)
