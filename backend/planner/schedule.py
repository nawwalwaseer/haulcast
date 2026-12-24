"""US hours-of-service rules for a rested driver with property-carrying cargo.

The driver may drive 11 hours, then needs 10 hours off duty. A 30 minute break is
needed after 8 hours of driving.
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
    kind: str
    drive_seconds: float
    duration: int


def planned_stops(drive_seconds: float) -> list[Stop]:
    stops = []
    for shift in range(ceil(drive_seconds / SHIFT)):
        start = shift * SHIFT
        if shift:
            stops.append(Stop("rest", start, NIGHT_REST))
        if drive_seconds > start + BREAK_AFTER:
            stops.append(Stop("break", start + BREAK_AFTER, BREAK))
    return stops


def elapsed_seconds(drive_seconds: float, stops: list[Stop]) -> float:
    """Time since departure when the truck has driven for the given time."""
    return drive_seconds + sum(s.duration for s in stops if s.drive_seconds < drive_seconds)
