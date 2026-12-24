"""This file adds the stops a truck driver must take in the US.
After 8 hours of driving, the driver takes a 30 minute break.
After 11 hours of driving, the driver rests for 10 hours.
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
    """One stop. It can be a short break or a long rest.
    It knows when the stop starts and how long it is.
    """

    kind: str
    drive_seconds: float
    duration: int


def planned_stops(drive_seconds: float) -> list[Stop]:
    """Make a list of all the stops for this trip.
    A short trip has none. A long trip can have many.
    """
    stops = []
    for shift in range(ceil(drive_seconds / SHIFT)):
        start = shift * SHIFT
        if shift:
            stops.append(Stop("rest", start, NIGHT_REST))
        if drive_seconds > start + BREAK_AFTER:
            stops.append(Stop("break", start + BREAK_AFTER, BREAK))
    return stops


def elapsed_seconds(drive_seconds: float, stops: list[Stop]) -> float:
    """The real time since the truck left.
    It is the driving time plus all the stops taken before now.
    """
    return drive_seconds + sum(s.duration for s in stops if s.drive_seconds < drive_seconds)
