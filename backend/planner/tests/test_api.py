from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase

from planner.http import UpstreamError
from planner.service import checkpoint_miles
from planner.weather import DAY, HOUR, Forecast

from .test_routing import NORTH, SOUTH, STRAIGHT

TRIP = {
    "origin": {"lat": 40.0, "lon": -100.0},
    "destination": {"lat": 40.0, "lon": -96.0},
    "load_lb": 42_000,
    "interval_miles": 25,
}


def forecasts(wind_at):
    """Fake weather service: wind_at(cell) gives a constant wind for each place."""
    start = int(datetime.now(UTC).timestamp() // HOUR * HOUR) - DAY

    def load(points, days):
        from planner.weather import cell_of

        hours = 24 * (days + 1)
        return {
            cell_of(p): Forecast(
                "America/Chicago",
                start,
                [wind_at(p)] * hours,
                [0] * hours,
                [0] * hours,
                [0] * hours,
            )
            for p in points
        }

    return load


class PlanTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def plan(self, wind_at=lambda p: 10, **changes):
        with (
            patch("planner.service.find_routes", return_value=[STRAIGHT, NORTH, SOUTH]),
            patch("planner.service.forecasts_for", side_effect=forecasts(wind_at)),
        ):
            return self.client.post(
                "/api/plan", {**TRIP, **changes}, content_type="application/json"
            )

    def test_calm_weather_recommends_the_fastest_route(self):
        data = self.plan().json()
        self.assertEqual(data["recommendation"]["route_id"], "A")
        self.assertEqual([r["rank"] for r in data["routes"]], [1, 2, 3])
        self.assertEqual(len(data["heatmap"]["risk"][0]), 49)

    def test_wind_on_the_fastest_route_moves_the_recommendation(self):
        data = self.plan(lambda p: 38 if -99 < p[1] < -97 and abs(p[0] - 40) < 0.2 else 10).json()
        self.assertEqual(data["recommendation"]["route_id"], "B")
        self.assertEqual(data["routes"][0]["worst_level"], 3)

    def test_same_wind_is_only_high_for_a_light_load(self):
        data = self.plan(lambda p: 38, load_lb=20_000).json()
        self.assertEqual(data["routes"][0]["worst_level"], 2)

    def test_storm_everywhere_recommends_no_route(self):
        data = self.plan(lambda p: 60).json()
        self.assertIsNone(data["recommendation"]["route_id"])

    def test_miles_by_level_add_up_to_the_route(self):
        for route in self.plan(lambda p: 30 if p[1] < -98 else 10).json()["routes"]:
            self.assertAlmostEqual(sum(route["miles_by_level"]), route["miles"], delta=0.3)

    def test_departure_without_a_zone_is_local_to_the_origin(self):
        tomorrow = (datetime.now(UTC) + timedelta(days=1)).strftime("%Y-%m-%dT08:00")
        self.assertRegex(self.plan(departure=tomorrow).json()["departure"], r"T08:00:00-0[56]:00$")

    def test_bad_input_is_explained(self):
        past = (datetime.now(UTC) - timedelta(days=3)).strftime("%Y-%m-%dT08:00")
        far = (datetime.now(UTC) + timedelta(days=30)).strftime("%Y-%m-%dT08:00")
        for changes, message in (
            ({"departure": past}, "in the past"),
            ({"departure": far}, "within the next 10 days"),
            ({"departure": "soon"}, "date and time"),
            ({"interval_miles": 7}, "Interval miles"),
            ({"load_lb": -5}, "Load lb"),
            ({"destination": TRIP["origin"]}, "at least a mile apart"),
        ):
            with self.subTest(changes=changes):
                response = self.plan(**changes)
                self.assertEqual(response.status_code, 400)
                self.assertIn(message, response.json()["error"])

    def test_a_busy_service_gives_a_clear_error(self):
        with patch("planner.service.find_routes", side_effect=UpstreamError("Busy, try again.")):
            response = self.client.post("/api/plan", TRIP, content_type="application/json")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"error": "Busy, try again."})

    def test_checkpoints_include_both_ends(self):
        self.assertEqual(checkpoint_miles(60, 25), [0, 25, 50, 60])
        self.assertEqual(checkpoint_miles(50, 25), [0, 25, 50])


class PlacesTests(SimpleTestCase):
    def test_short_searches_do_not_call_the_service(self):
        with patch("planner.places.fetch_json") as fetch:
            self.assertEqual(self.client.get("/api/places?q=c").json(), {"places": []})
        fetch.assert_not_called()
