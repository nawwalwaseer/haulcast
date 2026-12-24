"""This file says how risky the weather is.
It looks at wind, rain and snow and gives a level from Low to No Travel.
A heavy truck gets a higher level when the wind is strong.
"""

from dataclasses import dataclass
from enum import IntEnum


class Level(IntEnum):
    """The five risk levels. 0 is the safest and 4 means do not drive."""

    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        """The name of the level that the user sees, like "No Travel"."""
        return self.name.replace("_", " ").title()


# Values where Moderate, High, Severe and No Travel begin.
WIND_MPH = (25, 35, 45, 55)
RAIN_IN_PER_HOUR = (0.10, 0.25, 0.50, 1.00)
SNOW_IN_PER_HOUR = (0.5, 1.0, 2.0, 3.0)

HEAVY_LOAD_LB = 30_000
VERY_HEAVY_LOAD_LB = 40_000


@dataclass(frozen=True)
class Risk:
    """The risk level, and the reason for it, like "Wind 50 mph"."""

    level: Level
    reasons: tuple[str, ...]


def wind_level(mph: float) -> Level:
    """Find the risk level from the wind speed.
    This does not look at the load yet.
    """
    return Level(sum(mph >= start for start in WIND_MPH))


def rain_level(inches: float) -> Level:
    """Find the risk level from how much rain falls in one hour."""
    return _precipitation_level(inches, RAIN_IN_PER_HOUR)


def snow_level(inches: float) -> Level:
    """Find the risk level from how much snow falls in one hour."""
    return _precipitation_level(inches, SNOW_IN_PER_HOUR)


def _precipitation_level(inches: float, starts: tuple[float, ...]) -> Level:
    """Rain and snow work the same way, so both use this.
    It compares the amount with the limits and gives the level.
    """
    # The rules say "more than" for No Travel, so the last limit itself is still Severe.
    *lower, no_travel = starts
    if inches > no_travel:
        return Level.NO_TRAVEL
    return Level(sum(inches >= start for start in lower))


def loaded_wind_level(mph: float, load_lb: float) -> Level:
    """Find the wind level again, but now with the load.
    Over 30,000 lb, Severe wind becomes No Travel.
    Over 40,000 lb, High wind becomes Severe.
    """
    level = wind_level(mph)
    if level == Level.SEVERE and load_lb > HEAVY_LOAD_LB:
        return Level.NO_TRAVEL
    if level == Level.HIGH and load_lb > VERY_HEAVY_LOAD_LB:
        return Level.SEVERE
    return level


def assess(wind: float, rain: float, snow: float, load_lb: float) -> Risk:
    """Give the final risk for one checkpoint.
    We check wind, rain and snow. The worst one decides the level.
    """
    wind_text = f"Wind {wind:.0f} mph"
    if loaded_wind_level(wind, load_lb) > wind_level(wind):
        wind_text += f" with a {load_lb:,.0f} lb load"
    found = (
        (loaded_wind_level(wind, load_lb), wind_text),
        (rain_level(rain), f"Rain {rain:.2f} in/hr"),
        (snow_level(snow), f"Snow {snow:.1f} in/hr"),
    )
    level = max(item[0] for item in found)
    if level == Level.LOW:
        return Risk(level, ())
    return Risk(level, tuple(text for each, text in found if each == level))


def score(wind: float, rain: float, snow: float, load_lb: float) -> float:
    """Give the risk as a number from 0 to 4, like 1.5.
    The heatmap uses it so the colors change slowly and not in jumps.
    """
    values = (
        _position(wind, WIND_MPH, loaded_wind_level(wind, load_lb)),
        _position(rain, RAIN_IN_PER_HOUR, rain_level(rain)),
        _position(snow, SNOW_IN_PER_HOUR, snow_level(snow)),
    )
    return max(values)


def _position(value: float, starts: tuple[float, ...], level: Level) -> float:
    """Change one weather value into a number from 0 to 4.
    Example: wind halfway between Moderate and High gives 1.5.
    """
    if level == Level.NO_TRAVEL:
        return 4.0
    low, high = (0, *starts)[level], starts[level]
    return level + min(0.99, max(0.0, (value - low) / (high - low)))
