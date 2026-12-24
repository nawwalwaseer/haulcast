"""Plans the whole trip by calling the other files in order.
Routes first, then weather, risk, the best route and the heatmap.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import ceil
from zoneinfo import ZoneInfo

from django.core.cache import cache

from .geo import Point, simplify
from .heatmap import HOURS, MAX_POINTS, build_heatmap, corridor_grid
from .recommend import RouteRisk, explain, rank
from .risk import Level, Risk, assess
from .routing import Route, find_routes
from .schedule import Stop, elapsed_seconds, planned_stops
from .weather import DAY, Conditions, Forecast, cell_of, forecasts_for

INTERVALS = (10, 25, 50)
MAX_CHECKPOINTS = 420
MAX_DAYS_AHEAD = 10
ROUTE_CACHE_SECONDS = 12 * 3600


class InvalidTrip(Exception):
    """The trip cannot be planned, for example the departure is in the past."""


@dataclass(frozen=True)
class Trip:
    """What the user asked for."""

    origin: Point
    destination: Point
    load_lb: float
    interval_miles: int
    departure: datetime | None = None  # None means now, no time zone means origin time
    include_rest: bool = True


@dataclass(frozen=True)
class Checkpoint:
    """One checked spot on the route, with its arrival time, weather and risk."""

    mile: float
    point: Point
    arrival: float
    conditions: Conditions
    risk: Risk
    timezone: str
    covers: tuple[float, float]


def plan_trip(trip: Trip) -> dict:
    """Main function of the app. Runs every step and returns the full answer for the page."""
    with ThreadPoolExecutor(1) as pool:
        start = pool.submit(_departure, trip)
        routes = _cached_routes(trip)
        departure, zone = start.result()
    interval, notices = _usable_interval(routes, trip.interval_miles)
    marks = [checkpoint_miles(r.total_miles, interval) for r in routes]
    places = [[r.point_at(mile) for mile in miles] for r, miles in zip(routes, marks)]

    schedules = [planned_stops(r.total_seconds) if trip.include_rest else [] for r in routes]
    travel = [elapsed_seconds(r.total_seconds, s) for r, s in zip(routes, schedules)]

    grid, spacing = corridor_grid(routes)
    on_route = [p for points in places for p in points]
    last_hour = departure + max(max(travel), HOURS * 3600)
    forecasts = forecasts_for(on_route + grid, _forecast_days(last_hour))

    checked = [
        _check_route(route, miles, points, stops, departure, forecasts, trip.load_lb)
        for route, miles, points, stops in zip(routes, marks, places, schedules)
    ]
    risks = [
        RouteRisk(miles_by_level(checkpoints), seconds)
        for checkpoints, seconds in zip(checked, travel)
    ]
    order = rank(risks)
    best = risks[order[0]]

    step = ceil(len(on_route) / (MAX_POINTS - len(grid)))
    return {
        "departure": _iso(departure, zone),
        "timezone": zone,
        "load_lb": trip.load_lb,
        "interval_miles": interval,
        "notices": notices + _route_notices(routes),
        "recommendation": {
            "route_id": None if best.blocked else _route_id(order[0]),
            "reason": explain(risks, order),
        },
        "routes": [
            _route_json(
                i, order.index(i) + 1, routes[i], risks[i], checked[i], schedules[i], departure
            )
            for i in range(len(routes))
        ],
        "heatmap": build_heatmap(
            grid + on_route[::step], spacing, forecasts, departure, trip.load_lb
        ),
    }


def checkpoint_miles(total: float, interval: int) -> list[float]:
    """The miles to check: the start, every interval, and the destination."""
    marks = [float(m) for m in range(0, ceil(total), interval)]
    return [*marks, total]


def miles_by_level(checkpoints: list[Checkpoint]) -> dict[Level, float]:
    """Add up how many miles have each risk level."""
    result = {level: 0.0 for level in Level}
    for checkpoint in checkpoints:
        start, end = checkpoint.covers
        result[checkpoint.risk.level] += end - start
    return result


def _check_route(
    route: Route,
    miles: list[float],
    points: list[Point],
    stops: list[Stop],
    departure: float,
    forecasts: dict[Point, Forecast],
    load_lb: float,
) -> list[Checkpoint]:
    """Get the arrival time, weather and risk at every checkpoint of one route."""
    checkpoints = []
    for i, (mile, point) in enumerate(zip(miles, points)):
        forecast = forecasts[cell_of(point)]
        arrival = departure + elapsed_seconds(route.seconds_at(mile), stops)
        weather = forecast.at(arrival)
        # Each checkpoint stands for the road up to halfway to its neighbours.
        start = (miles[i - 1] + mile) / 2 if i else 0.0
        end = (mile + miles[i + 1]) / 2 if i + 1 < len(miles) else mile
        checkpoints.append(
            Checkpoint(
                mile=mile,
                point=point,
                arrival=arrival,
                conditions=weather,
                risk=assess(weather.wind, weather.rain, weather.snow, load_lb),
                timezone=forecast.timezone,
                covers=(start, end),
            )
        )
    return checkpoints


def _cached_routes(trip: Trip) -> list[Route]:
    """Use the saved routes for this trip, or find them and save them for 12 hours."""
    places = (*trip.origin, *trip.destination)
    key = "routes:" + ":".join(f"{v:.4f}" for v in places) + f":{trip.load_lb:.0f}"
    routes = cache.get(key)
    if routes is None:
        routes = find_routes(trip.origin, trip.destination, trip.load_lb)
        cache.set(key, routes, ROUTE_CACHE_SECONDS)
    return routes


def _usable_interval(routes: list[Route], wanted: int) -> tuple[int, list[str]]:
    """Use a bigger gap between checkpoints when the trip is very long."""
    for interval in INTERVALS:
        count = sum(r.total_miles / interval + 2 for r in routes)
        if interval >= wanted and (count <= MAX_CHECKPOINTS or interval == INTERVALS[-1]):
            break
    if interval == wanted:
        return wanted, []
    return interval, [
        f"This trip is too long for checks every {wanted} miles, so it uses {interval} miles."
    ]


def _route_notices(routes: list[Route]) -> list[str]:
    """Tell the user when fewer than three routes were found."""
    if len(routes) >= 3:
        return []
    found = "one route" if len(routes) == 1 else "two routes"
    return [f"Only {found} could be found. The others were nearly the same road or much longer."]


def _departure(trip: Trip) -> tuple[float, str]:
    """Get the start time and time zone, and check that the time is allowed."""
    here = cell_of(trip.origin)
    zone = forecasts_for([trip.origin], days=4)[here].timezone
    now = datetime.now(UTC)
    departure = trip.departure or now
    if departure.tzinfo is None:
        departure = departure.replace(tzinfo=ZoneInfo(zone))
    if departure < now - timedelta(hours=1):
        raise InvalidTrip("The departure time is in the past.")
    if departure > now + timedelta(days=MAX_DAYS_AHEAD):
        raise InvalidTrip(f"Choose a departure within the next {MAX_DAYS_AHEAD} days.")
    return departure.timestamp(), zone


def _forecast_days(last_hour: float) -> int:
    """How many days of forecast to ask for: 4, 7, 11 or 16."""
    days = ceil((last_hour - datetime.now(UTC).timestamp()) / DAY) + 1
    return next(option for option in (4, 7, 11, 16) if days <= option or option == 16)


def _route_id(index: int) -> str:
    """Name the routes A, B and C."""
    return "ABC"[index]


def _iso(timestamp: float, zone: str) -> str:
    """Write a time as text in the local time zone."""
    return datetime.fromtimestamp(timestamp, ZoneInfo(zone)).isoformat(timespec="seconds")


def _route_json(
    index: int,
    position: int,
    route: Route,
    risk: RouteRisk,
    checkpoints: list[Checkpoint],
    stops: list[Stop],
    departure: float,
) -> dict:
    """Put one route in the shape the page needs."""
    return {
        "id": _route_id(index),
        "rank": position,
        "name": route.name,
        "miles": round(route.total_miles, 1),
        "drive_seconds": round(route.total_seconds),
        "travel_seconds": round(risk.travel_seconds),
        "arrival": _iso(checkpoints[-1].arrival, checkpoints[-1].timezone),
        "worst_level": max(c.risk.level for c in checkpoints),
        "average_risk": round(risk.average, 2),
        "miles_by_level": [round(risk.miles_by_level[level], 1) for level in Level],
        "checkpoints": [_checkpoint_json(c, departure) for c in checkpoints],
        "stops": [
            {
                "kind": stop.kind,
                "mile": round(route.mile_at(stop.drive_seconds), 1),
                "hours_from_start": round(elapsed_seconds(stop.drive_seconds, stops) / 3600, 2),
                "duration_hours": stop.duration / 3600,
            }
            for stop in stops
        ],
        "sections": _sections(route, checkpoints),
    }


def _checkpoint_json(checkpoint: Checkpoint, departure: float) -> dict:
    """Put one checkpoint in the shape the page needs."""
    weather = checkpoint.conditions
    return {
        "mile": round(checkpoint.mile, 1),
        "lon": round(checkpoint.point[1], 5),
        "lat": round(checkpoint.point[0], 5),
        "eta": _iso(checkpoint.arrival, checkpoint.timezone),
        "timezone": checkpoint.timezone,
        "hours_from_start": round((checkpoint.arrival - departure) / 3600, 3),
        "wind": round(weather.wind, 1),
        "gust": round(weather.gust, 1),
        "rain": round(weather.rain, 3),
        "snow": round(weather.snow, 2),
        "level": checkpoint.risk.level,
        "reasons": checkpoint.risk.reasons,
    }


def _sections(route: Route, checkpoints: list[Checkpoint]) -> list[dict]:
    """Cut the route line where the risk level changes, so each part gets its own color."""
    merged = []
    for checkpoint in checkpoints:
        start, end = checkpoint.covers
        if merged and merged[-1][0] == checkpoint.risk.level:
            merged[-1][2] = end
        else:
            merged.append([checkpoint.risk.level, start, end])
    return [
        {
            "level": level,
            "path": [
                [round(lon, 5), round(lat, 5)] for lat, lon in simplify(route.part(start, end))
            ],
        }
        for level, start, end in merged
    ]
