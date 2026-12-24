"""Tests for picking the best route.
We make small fake routes and check which one comes first.
"""

from django.test import SimpleTestCase

from planner.recommend import RouteRisk, explain, rank
from planner.risk import Level


def route(hours, low=100.0, moderate=0.0, high=0.0, severe=0.0, no_travel=0.0):
    """Make a fake route with its hours and the miles at each risk level."""
    miles = dict(zip(Level, (low, moderate, high, severe, no_travel)))
    return RouteRisk(miles, hours * 3600)


class RankTests(SimpleTestCase):
    """Check the order of the routes and the reason we show."""

    def test_fewest_severe_miles_comes_first(self):
        """The route with fewer Severe miles should win, even if it takes longer."""
        routes = [route(5, severe=20), route(9, high=80, severe=10)]
        self.assertEqual(rank(routes), [1, 0])
        self.assertEqual(
            explain(routes, rank(routes)),
            "The fastest route has 20 miles of Severe risk, and this one has 10. "
            "The recommended route takes 4 h longer.",
        )

    def test_high_miles_break_a_severe_tie(self):
        """Severe miles are the same, so the route with fewer High miles should win."""
        routes = [route(5, high=30, severe=10), route(9, moderate=90, high=20, severe=10)]
        self.assertEqual(rank(routes), [1, 0])

    def test_average_risk_breaks_a_high_tie(self):
        """Severe and High miles are the same, so the lower average risk should win."""
        routes = [route(5, moderate=60), route(6, moderate=10)]
        self.assertEqual(rank(routes), [1, 0])
        self.assertIn("higher average risk", explain(routes, rank(routes)))

    def test_a_tiny_risk_difference_is_not_worth_a_long_detour(self):
        """One route is a tiny bit safer but takes 11 hours more.
        The faster route should win.
        """
        routes = [route(11, low=530, moderate=50), route(22, low=660, moderate=25)]
        self.assertEqual(rank(routes), [0, 1])

    def test_time_decides_when_the_risk_is_the_same(self):
        """The risk is the same on all routes, so the fastest should win."""
        routes = [route(6), route(5), route(7)]
        self.assertEqual(rank(routes), [1, 0, 2])
        self.assertIn("It is the fastest route", explain(routes, rank(routes)))

    def test_no_travel_always_loses_to_a_route_that_can_be_driven(self):
        """Even a very short No Travel part should make a route lose."""
        routes = [route(5, no_travel=0.3), route(12, severe=90)]
        self.assertEqual(rank(routes), [1, 0])
        self.assertIn("The fastest route has No Travel weather", explain(routes, rank(routes)))

    def test_fastest_and_safest(self):
        """One route is the fastest and the safest. The reason should say so."""
        routes = [route(5), route(6, high=30)]
        self.assertIn("lowest weather risk", explain(routes, rank(routes)))

    def test_reason_never_calls_a_slower_route_the_fastest(self):
        """The best route is not the fastest here. The reason should be honest about it."""
        routes = [route(5, severe=25), route(5.6), route(6, moderate=5)]
        self.assertEqual(
            explain(routes, rank(routes)),
            "The fastest route has 25 miles of Severe risk, and this one has none. "
            "The recommended route takes 36 min longer.",
        )

    def test_all_routes_blocked(self):
        """Every route has No Travel weather. The reason should say that."""
        routes = [route(5, no_travel=30), route(6, no_travel=10)]
        self.assertEqual(rank(routes), [1, 0])
        self.assertIn("Every route", explain(routes, rank(routes)))

    def test_average_is_weighted_by_miles(self):
        """75 Low miles and 25 High miles should give an average of 0.5."""
        self.assertAlmostEqual(route(5, low=75, high=25).average, 0.5)
