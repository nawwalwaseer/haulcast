"""Risk levels and load rules."""

from dataclasses import dataclass
from enum import IntEnum


class Level(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        return self.name.replace("_", " ").title()


# Values where Moderate, High, Severe and No Travel begin.
WIND_MPH = (25, 35, 45, 55)
RAIN_IN_PER_HOUR = (0.10, 0.25, 0.50, 1.00)
SNOW_IN_PER_HOUR = (0.5, 1.0, 2.0, 3.0)

HEAVY_LOAD_LB = 30_000
VERY_HEAVY_LOAD_LB = 40_000


@dataclass(frozen=True)
class Risk:
    level: Level
    reasons: tuple[str, ...]


def wind_level(mph: float) -> Level:
    return Level(sum(mph >= start for start in WIND_MPH))


def rain_level(inches: float) -> Level:
    return _precipitation_level(inches, RAIN_IN_PER_HOUR)


def snow_level(inches: float) -> Level:
    return _precipitation_level(inches, SNOW_IN_PER_HOUR)


def _precipitation_level(inches: float, starts: tuple[float, ...]) -> Level:
    # The rules say "more than" for No Travel, so the last limit itself is still Severe.
    *lower, no_travel = starts
    if inches > no_travel:
        return Level.NO_TRAVEL
    return Level(sum(inches >= start for start in lower))


def loaded_wind_level(mph: float, load_lb: float) -> Level:
    """Wind level after the load rules: heavy trucks get a stricter level."""
    level = wind_level(mph)
    if level == Level.SEVERE and load_lb > HEAVY_LOAD_LB:
        return Level.NO_TRAVEL
    if level == Level.HIGH and load_lb > VERY_HEAVY_LOAD_LB:
        return Level.SEVERE
    return level


def assess(wind: float, rain: float, snow: float, load_lb: float) -> Risk:
    """The worst single condition decides the level of a checkpoint."""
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
    """Risk as a smooth 0-4 number for the heatmap. Rounding down gives the level."""
    values = (
        _position(wind, WIND_MPH, loaded_wind_level(wind, load_lb)),
        _position(rain, RAIN_IN_PER_HOUR, rain_level(rain)),
        _position(snow, SNOW_IN_PER_HOUR, snow_level(snow)),
    )
    return max(values)


def _position(value: float, starts: tuple[float, ...], level: Level) -> float:
    if level == Level.NO_TRAVEL:
        return 4.0
    low, high = (0, *starts)[level], starts[level]
    return level + min(0.99, max(0.0, (value - low) / (high - low)))
