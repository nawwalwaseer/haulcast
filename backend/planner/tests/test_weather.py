"""Tests for the weather at the time the truck arrives.
We use a fake forecast, so no internet is needed.
"""

from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase

from planner.http import UpstreamError
from planner.weather import HOUR, Forecast, cell_of, forecasts_for


def forecast(**changes):
    """Make a small fake forecast with 3 hours. A test can change any part of it."""
    values = {
        "timezone": "America/Chicago",
        "start": 0,
        "wind": [10, 20, 40],
        "gust": [15, 25, 60],
        "rain": [0, 0.1, 0.5],
        "snow": [0, 0, 1.0],
    }
    return Forecast(**{**values, **changes})


def api_place(**_):
    """Make a fake answer from the weather service for one place."""
    hourly = {
        "time": [0, HOUR],
        "wind_speed_10m": [10, 20],
        "wind_gusts_10m": [15, 25],
        "rain": [0, 0.1],
        "showers": [0, 0.2],
        "snowfall": [0, 0],
    }
    return {"timezone": "America/Denver", "hourly": hourly}


class ForecastTests(SimpleTestCase):
    """Check the weather at an exact time."""

    def test_wind_is_interpolated_between_hours(self):
        """The wind is 20 at hour 1 and 40 at hour 2, so at hour 1.5 it should be 30."""
        self.assertEqual(forecast().at(1.5 * HOUR).wind, 30)

    def test_rain_uses_the_hour_around_the_arrival(self):
        """Rain is a total for one hour, so we use the hour the truck is in."""
        # The value at 02:00 is the total from 01:00 to 02:00.
        self.assertEqual(forecast().at(1.25 * HOUR).rain, 0.5)
        self.assertEqual(forecast().at(1 * HOUR).rain, 0.1)

    def test_outside_the_forecast_is_an_error_not_a_guess(self):
        """If there is no forecast for that time, show an error. Do not guess."""
        for moment in (-1, 2.5 * HOUR):
            with self.assertRaises(UpstreamError):
                forecast().at(moment)
        with self.assertRaises(UpstreamError):
            forecast(wind=[10, None, 40]).at(1.5 * HOUR)


class ForecastsForTests(SimpleTestCase):
    """Check how we ask the weather service for many points."""

    def setUp(self):
        """Clear the saved forecasts before each test."""
        cache.clear()

    def test_close_points_share_one_request_and_results_are_cached(self):
        """Two close points should need one request.
        Asking again should use the saved forecast.
        """
        points = [(40.001, -100.001), (40.012, -100.012)]
        with patch("planner.weather.fetch_json", return_value=api_place()) as fetch:
            found = forecasts_for(points, days=4)
            forecasts_for(points, days=4)
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(list(found), [cell_of(points[0])])
        self.assertAlmostEqual(found[cell_of(points[0])].rain[1], 0.3)

    def test_many_points_are_split_into_batches(self):
        """150 points are too many for one request, so there should be two."""
        points = [(30 + i * 0.1, -100) for i in range(150)]

        def reply(method, url, params):
            """Give one fake answer for each point in the request."""
            return [api_place() for _ in params["latitude"].split(",")]

        with patch("planner.weather.fetch_json", side_effect=reply) as fetch:
            self.assertEqual(len(forecasts_for(points, days=4)), 150)
        self.assertEqual(fetch.call_count, 2)
