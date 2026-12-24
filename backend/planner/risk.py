"""Turns wind, rain and snow into a risk level.
Heavy trucks get a stricter level in strong wind.
"""

from dataclasses import dataclass
from enum import IntEnum


class Level(IntEnum):
    """The five risk levels, from Low to No Travel."""

    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        """The level name as shown on the page, like "No Travel"."""
        return self.name.replace("_", " ").title()


# Values where Moderate, High, Severe and No Travel begin.
WIND_MPH = (25, 35, 45, 55)
RAIN_IN_PER_HOUR = (0.10, 0.25, 0.50, 1.00)
SNOW_IN_PER_HOUR = (0.5, 1.0, 2.0, 3.0)

HEAVY_LOAD_LB = 30_000
VERY_HEAVY_LOAD_LB = 40_000


@dataclass(frozen=True)
class Risk:
    """A risk level and the weather that caused it."""

    level: Level
    reasons: tuple[str, ...]


def wind_level(mph: float) -> Level:
    """Risk level from wind only, before looking at the load."""
    return Level(sum(mph >= start for start in WIND_MPH))


def rain_level(inches: float) -> Level:
    """Risk level from rain."""
    return _precipitation_level(inches, RAIN_IN_PER_HOUR)


def snow_level(inches: float) -> Level:
    """Risk level from snow."""
    return _precipitation_level(inches, SNOW_IN_PER_HOUR)


def _precipitation_level(inches: float, starts: tuple[float, ...]) -> Level:
    """Find the level for rain or snow from its list of limits."""
    # The rules say "more than" for No Travel, so the last limit itself is still Severe.
    *lower, no_travel = starts
    if inches > no_travel:
        return Level.NO_TRAVEL
    return Level(sum(inches >= start for start in lower))


def loaded_wind_level(mph: float, load_lb: float) -> Level:
    """Wind level after the load rules. Heavy trucks can move up one level."""
    level = wind_level(mph)
    if level == Level.SEVERE and load_lb > HEAVY_LOAD_LB:
        return Level.NO_TRAVEL
    if level == Level.HIGH and load_lb > VERY_HEAVY_LOAD_LB:
        return Level.SEVERE
    return level


def assess(wind: float, rain: float, snow: float, load_lb: float) -> Risk:
    """Final risk at a checkpoint. The worst of wind, rain and snow decides it."""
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
    """Risk as a number from 0 to 4 for the heatmap. Rounding down gives the level."""
    values = (
        _position(wind, WIND_MPH, loaded_wind_level(wind, load_lb)),
        _position(rain, RAIN_IN_PER_HOUR, rain_level(rain)),
        _position(snow, SNOW_IN_PER_HOUR, snow_level(snow)),
    )
    return max(values)


def _position(value: float, starts: tuple[float, ...], level: Level) -> float:
    """Turn one weather value into a number from 0 to 4."""
    if level == Level.NO_TRAVEL:
        return 4.0
    low, high = (0, *starts)[level], starts[level]
    return level + min(0.99, max(0.0, (value - low) / (high - low)))
