"""Distance and map math for the whole app.
It works out how far apart points are and cleans up route lines.
"""

from bisect import bisect_right
from math import asin, atan2, cos, degrees, hypot, radians, sin, sqrt

EARTH_MILES = 3958.8

Point = tuple[float, float]  # (lat, lon)


def miles_between(a: Point, b: Point) -> float:
    """Distance in miles between two points on the earth."""
    lat1, lat2 = radians(a[0]), radians(b[0])
    dlat, dlon = lat2 - lat1, radians(b[1] - a[1])
    h = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 2 * EARTH_MILES * asin(min(1.0, sqrt(h)))


def heading(a: Point, b: Point) -> float:
    """Compass direction from one point to another, from 0 to 360 degrees."""
    lat1, lat2, dlon = radians(a[0]), radians(b[0]), radians(b[1] - a[1])
    y = sin(dlon) * cos(lat2)
    x = cos(lat1) * sin(lat2) - sin(lat1) * cos(lat2) * cos(dlon)
    return degrees(atan2(y, x)) % 360


def offset_midpoint(a: Point, b: Point, fraction: float) -> Point:
    """A point to the side of the middle of the trip, used to ask for a different route."""
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    scale = cos(radians(mid[0]))
    dlat, dlon = b[0] - a[0], (b[1] - a[1]) * scale
    return mid[0] + dlon * fraction, mid[1] - dlat * fraction / scale


def decode_polyline(encoded: str, precision: int = 6) -> list[Point]:
    """Turn the short text we get for a route line into a list of map points."""
    factor = 10**precision
    points, index, lat, lon = [], 0, 0, 0
    while index < len(encoded):
        deltas = []
        for _ in range(2):
            shift = result = 0
            while True:
                byte = ord(encoded[index]) - 63
                index += 1
                result |= (byte & 0x1F) << shift
                shift += 5
                if byte < 0x20:
                    break
            deltas.append(~(result >> 1) if result & 1 else result >> 1)
        lat += deltas[0]
        lon += deltas[1]
        points.append((lat / factor, lon / factor))
    return points


def interpolate(xs: list[float], ys: list[float], x: float) -> float:
    """Find the value at x when we only know the values before and after it."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = bisect_right(xs, x)
    span = xs[i] - xs[i - 1]
    return ys[i - 1] + (ys[i] - ys[i - 1]) * ((x - xs[i - 1]) / span if span else 0)


def simplify(points: list[Point], tolerance: float = 0.0006) -> list[Point]:
    """Drop points that barely change the shape of a line, so the map draws faster."""
    if len(points) < 3:
        return points
    keep = {0, len(points) - 1}
    stack = [(0, len(points) - 1)]
    while stack:
        start, end = stack.pop()
        (y1, x1), (y2, x2) = points[start], points[end]
        dy, dx = y2 - y1, x2 - x1
        length = hypot(dx, dy)
        farthest, distance = 0, tolerance
        for i in range(start + 1, end):
            y, x = points[i]
            d = abs(dx * (y - y1) - dy * (x - x1)) / length if length else hypot(x - x1, y - y1)
            if d > distance:
                farthest, distance = i, d
        if farthest:
            keep.add(farthest)
            stack += [(start, farthest), (farthest, end)]
    return [points[i] for i in sorted(keep)]
