"""Gets the weather forecast for points on the map.
Then it gives the weather at the time the truck gets there.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from math import ceil

from django.core.cache import cache

from .geo import Point
from .http import UpstreamError, fetch_json

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
HOURLY = "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall"
CELL_DEGREES = 0.05
BATCH = 100
CACHE_SECONDS = 45 * 60
HOUR = 3600
DAY = 24 * HOUR

BUSY = "The weather service is busy. Please try again in a minute."
OUT_OF_RANGE = (
    "The weather forecast does not reach the end of this trip. Choose an earlier departure."
)


@dataclass(frozen=True)
class Conditions:
    """The weather at one place and time."""

    wind: float
    gust: float
    rain: float
    snow: float


@dataclass
class Forecast:
    """The hourly forecast for one place."""

    timezone: str
    start: int
    wind: list[float | None]
    gust: list[float | None]
    rain: list[float | None]
    snow: list[float | None]

    def at(self, timestamp: float) -> Conditions:
        """Weather at a given time. Wind is worked out between the two nearest hours."""
        position = (timestamp - self.start) / HOUR
        after = ceil(position)
        before = max(0, after - 1) if after > position else after
        if position < 0 or after >= len(self.wind):
            raise UpstreamError(OUT_OF_RANGE)
        needed = (
            self.wind[before],
            self.wind[after],
            self.gust[before],
            self.gust[after],
            self.rain[after],
            self.snow[after],
        )
        if None in needed:
            raise UpstreamError(OUT_OF_RANGE)
        wind1, wind2, gust1, gust2, rain, snow = needed
        share = position - before
        return Conditions(
            wind=wind1 + (wind2 - wind1) * share,
            gust=gust1 + (gust2 - gust1) * share,
            # Rain and snow are totals for the hour that ends at each step.
            rain=rain,
            snow=snow,
        )


def cell_of(point: Point) -> Point:
    """Round a point to about 2 miles, so nearby points share one forecast."""
    return tuple(round(round(value / CELL_DEGREES) * CELL_DEGREES, 2) for value in point)


def forecasts_for(points: list[Point], days: int) -> dict[Point, Forecast]:
    """Get forecasts for all the points. Saved ones are used first."""
    cells = list(dict.fromkeys(cell_of(p) for p in points))
    keys = {cell: f"forecast:{days}:{cell[0]}:{cell[1]}" for cell in cells}
    cached = cache.get_many(keys.values())
    found = {cell: cached[key] for cell, key in keys.items() if key in cached}
    missing = [cell for cell in cells if cell not in found]
    batches = [missing[i : i + BATCH] for i in range(0, len(missing), BATCH)]
    if batches:
        with ThreadPoolExecutor(3) as pool:
            for batch in pool.map(lambda cells: _fetch(cells, days), batches):
                found.update(batch)
                cache.set_many({keys[c]: f for c, f in batch.items()}, CACHE_SECONDS)
    return found


def _fetch(cells: list[Point], days: int) -> dict[Point, Forecast]:
    """Ask the weather service for one group of points."""
    params = {
        "latitude": ",".join(str(c[0]) for c in cells),
        "longitude": ",".join(str(c[1]) for c in cells),
        "hourly": HOURLY,
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timeformat": "unixtime",
        "timezone": "auto",
        "past_days": 1,
        "forecast_days": days,
    }
    try:
        data = fetch_json("GET", FORECAST_URL, params=params)
    except UpstreamError as error:
        raise UpstreamError(BUSY) from error
    places = data if isinstance(data, list) else [data]
    if len(places) != len(cells) or "hourly" not in places[0]:
        raise UpstreamError(BUSY)
    return {cell: _parse(place) for cell, place in zip(cells, places)}


def _parse(place: dict) -> Forecast:
    """Turn the answer for one place into a Forecast."""
    hourly = place["hourly"]
    rain = [
        None if a is None or b is None else a + b for a, b in zip(hourly["rain"], hourly["showers"])
    ]
    return Forecast(
        timezone=place["timezone"],
        start=hourly["time"][0],
        wind=hourly["wind_speed_10m"],
        gust=hourly["wind_gusts_10m"],
        rain=rain,
        snow=hourly["snowfall"],
    )
