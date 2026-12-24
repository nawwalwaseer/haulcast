"""This file finds up to three different truck routes.
The route service often gives only one or two.
So we also ask for routes that go a bit to the side.
"""

import logging
import re
from bisect import bisect_left, bisect_right
from collections import defaultdict
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from itertools import pairwise
from threading import Semaphore

from .geo import (
    Point,
    decode_polyline,
    heading,
    interpolate,
    miles_between,
    offset_midpoint,
)
from .http import UpstreamError, fetch_json

log = logging.getLogger(__name__)

VALHALLA_URL = "https://valhalla1.openstreetmap.de/route"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving/"

ROUTES_WANTED = 3
EMPTY_TRUCK_LB = 33_000
LB_PER_TON = 2204.62
MAX_REQUEST_MILES = 900
PIN_EVERY_MILES = 280
PIN_CLEARANCE_MILES = 30
DETOUR_ROUNDS = ((0.12, -0.12), (0.24, -0.24), (0.06, -0.06), (0.5, -0.5))
MAX_TIME_RATIO = 1.6
LAST_RESORT_TIME_RATIO = 3.5
OVERLAP_LIMITS = (0.7, 0.85, 0.95)
MAX_BACKTRACK = 0.03
HIGHWAYS = {"min_road_class": "trunk"}

BUSY = "The routing service is busy. Please try again in a minute."
NO_ROUTE = "No truck route was found between these places."
valhalla_slots = Semaphore(3)


@dataclass
class Route:
    """One route on the map.
    For every point, it knows the miles and the driving time from the start.
    """

    points: list[Point]
    miles: list[float]
    seconds: list[float]
    road_miles: dict[str, float] = field(default_factory=dict)

    @property
    def total_miles(self) -> float:
        """How long the whole route is, in miles."""
        return self.miles[-1]

    @property
    def total_seconds(self) -> float:
        """How long the drive takes, in seconds. Breaks are not counted here."""
        return self.seconds[-1]

    @property
    def name(self) -> str:
        """Name the route after its biggest roads, like "I-80, I-76"."""
        roads = sorted(self.road_miles, key=self.road_miles.get, reverse=True)
        main = [r for r in roads if self.road_miles[r] >= self.total_miles * 0.08]
        return ", ".join((main or roads)[:3]) or "Local roads"

    def point_at(self, mile: float) -> Point:
        """Give a mile and get the place on the map."""
        return (
            interpolate(self.miles, [p[0] for p in self.points], mile),
            interpolate(self.miles, [p[1] for p in self.points], mile),
        )

    def seconds_at(self, mile: float) -> float:
        """Give a mile and get the driving time to reach it."""
        return interpolate(self.miles, self.seconds, mile)

    def mile_at(self, seconds: float) -> float:
        """Give a driving time and get the mile the truck is at."""
        return interpolate(self.seconds, self.miles, seconds)

    def part(self, start: float, end: float) -> list[Point]:
        """Cut out one piece of the route, from one mile to another."""
        first, last = bisect_right(self.miles, start), bisect_left(self.miles, end)
        return [self.point_at(start), *self.points[first:last], self.point_at(end)]

    def sample(self, count: int = 400) -> list[Point]:
        """Pick points along the route, all the same distance apart."""
        lats = [p[0] for p in self.points]
        lons = [p[1] for p in self.points]
        step = self.total_miles / count
        return [
            (interpolate(self.miles, lats, i * step), interpolate(self.miles, lons, i * step))
            for i in range(count + 1)
        ]


def find_routes(origin: Point, destination: Point, load_lb: float) -> list[Route]:
    """The main function in this file. It gives up to three routes, fastest first.
    It asks for the normal routes and for routes that go to the side.
    If we still have less than three, it tries points at other distances.
    """
    rounds = [[offset_midpoint(origin, destination, f) for f in pair] for pair in DETOUR_ROUNDS]
    with ThreadPoolExecutor(3) as pool:

        def detours(vias: list[Point]) -> list[Future]:
            """Ask for one route through each side point, all at the same time."""
            return [
                pool.submit(_try_truck_route, [origin, via, destination], load_lb) for via in vias
            ]

        # The router alone rarely finds three routes, so the first detours start right away.
        started = detours(rounds.pop(0))
        routes = _direct_routes(origin, destination, load_lb)
        routes += [r for r in (f.result() for f in started) if r]
        chosen = pick_distinct(routes)
        while len(chosen) < ROUTES_WANTED and rounds:
            started = detours(rounds.pop(0))
            routes += [r for r in (f.result() for f in started) if r]
            chosen = pick_distinct(routes)
    if len(chosen) < ROUTES_WANTED:
        chosen = pick_distinct(routes, LAST_RESORT_TIME_RATIO)
    return chosen


def pick_distinct(routes: list[Route], time_ratio: float = MAX_TIME_RATIO) -> list[Route]:
    """Choose the fastest routes that are really different.
    Skip a route if it is much too long or uses almost the same roads.
    """
    if not routes:
        return []
    ranked = sorted(routes, key=lambda r: r.total_seconds)
    limit = ranked[0].total_seconds * time_ratio
    ranked = [ranked[0]] + [
        r for r in ranked[1:] if r.total_seconds <= limit and backtrack_share(r) <= MAX_BACKTRACK
    ]
    chosen = [ranked[0]]
    for max_overlap in OVERLAP_LIMITS:
        for route in ranked:
            if len(chosen) == ROUTES_WANTED:
                break
            if route not in chosen and all(overlap(route, c) <= max_overlap for c in chosen):
                chosen.append(route)
    return sorted(chosen, key=lambda r: r.total_seconds)


def overlap(route: Route, other: Route) -> float:
    """Check how much two routes share the same road.
    0 means nothing is shared. 1 means they are the same.
    """
    size = min(0.1, max(0.004, other.total_miles / 6000))
    near = set()
    for lat, lon in other.sample():
        row, col = round(lat / size), round(lon / size)
        near.update((row + i, col + j) for i in (-1, 0, 1) for j in (-1, 0, 1))
    points = route.sample()
    return sum((round(lat / size), round(lon / size)) in near for lat, lon in points) / len(points)


def backtrack_share(route: Route) -> float:
    """Check how much a route turns around and uses the same road again.
    A good route should almost never do this.
    """
    count = 1000
    step = route.total_miles / count
    close = max(0.05, step / 2)
    size = close / 50
    seen, repeated = defaultdict(list), 0
    for i, point in enumerate(route.sample(count)):
        row, col = round(point[0] / size), round(point[1] / size)
        nearby = (j for a in (-1, 0, 1) for b in (-1, 0, 1) for j in seen[(row + a, col + b)])
        if any(i - j > 4 for j in nearby):
            repeated += 1
        seen[(row, col)].append(i)
    return repeated / count


def _direct_routes(origin: Point, destination: Point, load_lb: float) -> list[Route]:
    """Ask for the normal routes from start to end, with no side points."""
    if miles_between(origin, destination) > MAX_REQUEST_MILES:
        return [_truck_route([origin, destination], load_lb)]
    stops = [_stop(origin), _stop(destination)]
    data = _valhalla(stops, load_lb, alternates=ROUTES_WANTED - 1)
    trips = [data["trip"]] + [a["trip"] for a in data.get("alternates", [])]
    return [_parse_trips([trip]) for trip in trips]


def _try_truck_route(points: list[Point], load_lb: float) -> Route | None:
    """Try to get a route to the side.
    If it does not work, skip it, so the rest of the plan still runs.
    """
    try:
        return _truck_route(points, load_lb)
    except UpstreamError as error:
        log.info("Skipped a detour: %s", error)
        return None


def _truck_route(points: list[Point], load_lb: float) -> Route:
    """Get one truck route that goes through the given points.
    If the trip is very long, ask for it in parts and join them.
    """
    stops = [_stop(points[0])]
    stops += [_stop(p, type="through", search_filter=HIGHWAYS) for p in points[1:-1]]
    stops += [_stop(points[-1])]
    length = sum(miles_between(a, b) for a, b in pairwise(points))
    if length <= MAX_REQUEST_MILES:
        return _parse_trips([_valhalla(stops, load_lb)["trip"]])

    # The truck route service has a length limit, so long trips are sent in parts.
    requests = _split_long_trip(points)
    with ThreadPoolExecutor(3) as pool:
        parts = list(pool.map(lambda part: _valhalla(part, load_lb), requests))
    return _parse_trips([part["trip"] for part in parts])


def _stop(point: Point, **options) -> dict:
    """Write one point in the way the route service wants it."""
    return {"lat": point[0], "lon": point[1], "type": "break", **options}


def _split_long_trip(points: list[Point]) -> list[list[dict]]:
    """Cut a very long trip into smaller parts.
    We get a car route first and take some points from it.
    The truck route follows these points, so all parts stay on the same roads.
    """
    path = _osrm_path(points)
    pins, last = [], path[0]
    for here, ahead in pairwise(path):
        if miles_between(last, here) < PIN_EVERY_MILES:
            continue
        if any(miles_between(here, p) < PIN_CLEARANCE_MILES for p in points):
            continue
        direction = round(heading(here, ahead))
        pins.append(_stop(here, heading=direction, heading_tolerance=45, search_filter=HIGHWAYS))
        last = here

    stops = [_stop(points[0]), *pins, _stop(points[-1])]
    parts, length = [[stops[0]]], 0.0
    for before, stop in pairwise(stops):
        gap = miles_between((before["lat"], before["lon"]), (stop["lat"], stop["lon"]))
        if length + gap > MAX_REQUEST_MILES:
            parts.append([before])
            length = 0.0
        parts[-1].append(stop)
        length += gap
    for part in parts:
        for i in range(1, len(part) - 1):
            part[i] = {**part[i], "type": "through"}
    return parts


def _osrm_path(points: list[Point]) -> list[Point]:
    """Get a car route from another service.
    We only use it as a guide for very long trips.
    """
    coordinates = ";".join(f"{lon:.5f},{lat:.5f}" for lat, lon in points)
    params = {"overview": "full", "geometries": "polyline6", "continue_straight": "true"}
    try:
        data = fetch_json("GET", OSRM_URL + coordinates, params=params)
    except UpstreamError as error:
        raise UpstreamError(BUSY) from error
    if not data.get("routes"):
        raise UpstreamError(NO_ROUTE)
    return decode_polyline(data["routes"][0]["geometry"])


def _valhalla(stops: list[dict], load_lb: float, alternates: int = 0) -> dict:
    """Ask the truck route service for a route.
    We send the full weight too, which is the empty truck plus the load.
    """
    body = {
        "locations": stops,
        "costing": "truck",
        "costing_options": {"truck": {"weight": round((load_lb + EMPTY_TRUCK_LB) / LB_PER_TON, 1)}},
        "alternates": alternates,
        "units": "miles",
        "directions_type": "maneuvers",
    }
    try:
        with valhalla_slots:
            data = fetch_json("POST", VALHALLA_URL, json=body, timeout=25)
    except UpstreamError as error:
        raise UpstreamError(BUSY) from error
    if "trip" not in data:
        log.info("Valhalla: %s", data.get("error"))
        raise UpstreamError(NO_ROUTE)
    return data


def _parse_trips(trips: list[dict]) -> Route:
    """Turn the answer from the service into one Route.
    We add up the miles and the time, point by point.
    """
    points, miles, seconds = [], [0.0], [0.0]
    roads = defaultdict(float)
    for trip in trips:
        for leg in trip["legs"]:
            shape = decode_polyline(leg["shape"])
            if not points:
                points.append(shape[0])
            for step in leg["maneuvers"]:
                part = shape[step["begin_shape_index"] : step["end_shape_index"] + 1]
                if len(part) < 2:
                    continue
                gaps = [miles_between(a, b) for a, b in pairwise(part)]
                total = sum(gaps) or 1
                for gap, point in zip(gaps, part[1:]):
                    points.append(point)
                    miles.append(miles[-1] + step["length"] * gap / total)
                    seconds.append(seconds[-1] + step["time"] * gap / total)
                for road in step.get("street_names", [])[:1]:
                    roads[tidy_road_name(road)] += step["length"]
    return Route(points, miles, seconds, dict(roads))


def tidy_road_name(name: str) -> str:
    """Make road names short. "I 80 West" becomes "I-80".
    This way both directions count as the same road.
    """
    name = re.sub(r"^(I|US|[A-Z]{2}) (\d+\w?)( (North|South|East|West))?$", r"\1-\2", name)
    return name.strip()
