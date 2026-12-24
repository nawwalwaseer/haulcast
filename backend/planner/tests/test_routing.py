from itertools import pairwise
from unittest.mock import patch

from django.test import SimpleTestCase

from planner import routing
from planner.geo import miles_between, simplify
from planner.routing import Route, backtrack_share, find_routes, pick_distinct, tidy_road_name


def line(points, hours):
    """A route through the given corners, with a point about every mile."""
    path = [points[0]]
    for a, b in pairwise(points):
        steps = max(1, round(miles_between(a, b)))
        path += [
            (a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps)
            for i in range(1, steps + 1)
        ]
    miles = [0.0]
    for a, b in pairwise(path):
        miles.append(miles[-1] + miles_between(a, b))
    return Route(path, miles, [m / miles[-1] * hours * 3600 for m in miles], {"I-80": miles[-1]})


START, END = (40.0, -100.0), (40.0, -96.0)
STRAIGHT = line([START, END], 4)
NORTH = line([START, (41.0, -98.0), END], 5)
SOUTH = line([START, (39.0, -98.0), END], 5.5)


class PickDistinctTests(SimpleTestCase):
    def test_keeps_different_roads_fastest_first(self):
        self.assertEqual(pick_distinct([SOUTH, STRAIGHT, NORTH]), [STRAIGHT, NORTH, SOUTH])

    def test_drops_the_same_road(self):
        copy = line([START, END], 4.1)
        self.assertEqual(pick_distinct([STRAIGHT, copy, NORTH]), [STRAIGHT, NORTH])

    def test_drops_routes_that_take_far_too_long(self):
        self.assertEqual(pick_distinct([STRAIGHT, line([START, (43, -98), END], 7)]), [STRAIGHT])

    def test_drops_routes_that_turn_back(self):
        spur = line([START, (40.0, -98.0), (40.5, -98.0), (40.0, -98.0), END], 5)
        self.assertGreater(backtrack_share(spur), 0.05)
        self.assertEqual(backtrack_share(NORTH), 0)
        self.assertEqual(pick_distinct([STRAIGHT, spur]), [STRAIGHT])


class FindRoutesTests(SimpleTestCase):
    def test_adds_detours_until_there_are_three_routes(self):
        with (
            patch.object(routing, "_direct_routes", return_value=[STRAIGHT]),
            patch.object(routing, "_try_truck_route", side_effect=[NORTH, SOUTH]) as detour,
        ):
            self.assertEqual(len(find_routes(START, END, 40_000)), 3)
        self.assertEqual(detour.call_count, 2)

    def test_searches_wider_when_detours_fail(self):
        with (
            patch.object(routing, "_direct_routes", return_value=[STRAIGHT]),
            patch.object(routing, "_try_truck_route", side_effect=[None, STRAIGHT, NORTH, SOUTH]),
        ):
            self.assertEqual(find_routes(START, END, 40_000), [STRAIGHT, NORTH, SOUTH])

    def test_a_slow_route_is_better_than_no_choice(self):
        slow = line([START, (42.5, -98), END], 9)
        with (
            patch.object(routing, "_direct_routes", return_value=[STRAIGHT]),
            patch.object(routing, "_try_truck_route", return_value=slow),
        ):
            self.assertEqual(find_routes(START, END, 40_000), [STRAIGHT, slow])

    def test_long_trips_are_split_into_connected_parts(self):
        coast = [(34.0, -118.0), (40.0, -74.0)]
        with patch.object(routing, "_osrm_path", return_value=line(coast, 40).points):
            parts = routing._split_long_trip(coast)
        self.assertGreater(len(parts), 2)
        for before, after in pairwise(parts):
            self.assertEqual(
                (before[-1]["lat"], before[-1]["lon"]), (after[0]["lat"], after[0]["lon"])
            )
        for part in parts:
            stops = [(s["lat"], s["lon"]) for s in part]
            length = sum(miles_between(a, b) for a, b in pairwise(stops))
            self.assertLessEqual(length, routing.MAX_REQUEST_MILES)
            self.assertEqual((part[0]["type"], part[-1]["type"]), ("break", "break"))


class RouteTests(SimpleTestCase):
    def test_time_and_position_along_the_route(self):
        half = STRAIGHT.total_miles / 2
        self.assertAlmostEqual(STRAIGHT.seconds_at(half), 2 * 3600, delta=5)
        self.assertAlmostEqual(STRAIGHT.point_at(half)[1], -98.0, places=2)

    def test_part_meets_the_next_part(self):
        self.assertEqual(STRAIGHT.part(0, 50)[-1], STRAIGHT.part(50, 90)[0])

    def test_simplify_keeps_corners(self):
        self.assertEqual(len(simplify(NORTH.points)), 3)

    def test_road_names_ignore_direction(self):
        self.assertEqual(tidy_road_name("I 80 West"), "I-80")
        self.assertEqual(tidy_road_name("US 36"), "US-36")
        self.assertEqual(tidy_road_name("West Commerce Street"), "West Commerce Street")
