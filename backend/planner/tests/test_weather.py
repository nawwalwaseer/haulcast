from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase

from planner.http import UpstreamError
from planner.weather import HOUR, Forecast, cell_of, forecasts_for


def forecast(**changes):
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
    def test_wind_is_interpolated_between_hours(self):
        self.assertEqual(forecast().at(1.5 * HOUR).wind, 30)

    def test_rain_uses_the_hour_around_the_arrival(self):
        # The value at 02:00 is the total from 01:00 to 02:00.
        self.assertEqual(forecast().at(1.25 * HOUR).rain, 0.5)
        self.assertEqual(forecast().at(1 * HOUR).rain, 0.1)

    def test_outside_the_forecast_is_an_error_not_a_guess(self):
        for moment in (-1, 2.5 * HOUR):
            with self.assertRaises(UpstreamError):
                forecast().at(moment)
        with self.assertRaises(UpstreamError):
            forecast(wind=[10, None, 40]).at(1.5 * HOUR)


class ForecastsForTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_close_points_share_one_request_and_results_are_cached(self):
        points = [(40.001, -100.001), (40.012, -100.012)]
        with patch("planner.weather.fetch_json", return_value=api_place()) as fetch:
            found = forecasts_for(points, days=4)
            forecasts_for(points, days=4)
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(list(found), [cell_of(points[0])])
        self.assertAlmostEqual(found[cell_of(points[0])].rain[1], 0.3)

    def test_many_points_are_split_into_batches(self):
        points = [(30 + i * 0.1, -100) for i in range(150)]

        def reply(method, url, params):
            return [api_place() for _ in params["latitude"].split(",")]

        with patch("planner.weather.fetch_json", side_effect=reply) as fetch:
            self.assertEqual(len(forecasts_for(points, days=4)), 150)
        self.assertEqual(fetch.call_count, 2)
