"""This file gets the weather colors ready for the map.
It picks points near the roads.
Then it finds the risk at each point, for every hour of the next 48 hours.
"""

from math import cos, floor, radians

from .geo import Point, miles_between
from .risk import score
from .routing import Route
from .weather import HOUR, Forecast, cell_of

HOURS = 48
MAX_GRID_POINTS = 80
MAX_POINTS = 260
MILES_PER_DEGREE = 69.0


def corridor_grid(routes: list[Route]) -> tuple[list[Point], float]:
    """Pick points around the routes, all the same distance apart.
    If there are too many points, make the gap bigger and try again.
    """
    path = [p for route in routes for p in route.sample(100)]
    spacing = max(3.0, max(r.total_miles for r in routes) / 30)
    while True:
        grid = _grid_near(path, spacing)
        if len(grid) <= MAX_GRID_POINTS:
            return grid, spacing
        spacing *= 1.15


def _grid_near(path: list[Point], spacing: float) -> list[Point]:
    """Make a grid of points, like squares on paper.
    Keep only the points that are close to the road.
    """
    middle = sum(p[0] for p in path) / len(path)
    dlat = spacing / MILES_PER_DEGREE
    dlon = dlat / cos(radians(middle))
    slots = {
        (floor(lat / dlat) + i, floor(lon / dlon) + j)
        for lat, lon in path
        for i in (-1, 0, 1, 2)
        for j in (-1, 0, 1, 2)
    }
    grid = [(row * dlat, col * dlon) for row, col in sorted(slots)]
    reach = spacing * 1.2 / MILES_PER_DEGREE
    return [
        g
        for g in grid
        if any(abs(g[0] - p[0]) <= reach and miles_between(g, p) <= spacing * 1.2 for p in path)
    ]


def build_heatmap(
    points: list[Point],
    spacing: float,
    forecasts: dict[Point, Forecast],
    departure: float,
    load_lb: float,
) -> dict:
    """For each point, save the risk, wind, rain and snow for every hour.
    The page uses these numbers to draw the colors.
    """
    cells = list(dict.fromkeys(cell_of(p) for p in points))
    result = {
        "hours": HOURS,
        "spacing_miles": round(spacing, 1),
        "points": [[cell[1], cell[0]] for cell in cells],
        "risk": [],
        "wind": [],
        "rain": [],
        "snow": [],
    }
    for cell in cells:
        hourly = [forecasts[cell].at(departure + h * HOUR) for h in range(HOURS + 1)]
        result["risk"].append([round(score(c.wind, c.rain, c.snow, load_lb), 2) for c in hourly])
        result["wind"].append([round(c.wind, 1) for c in hourly])
        result["rain"].append([round(c.rain, 3) for c in hourly])
        result["snow"].append([round(c.snow, 2) for c in hourly])
    return result
