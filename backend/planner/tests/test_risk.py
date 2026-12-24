"""Tests for the risk levels and the load rules.
The numbers come from the assessment document.
"""

from django.test import SimpleTestCase

from planner.risk import Level, assess, loaded_wind_level, rain_level, score, snow_level, wind_level

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = Level


class ThresholdTests(SimpleTestCase):
    """Check the limits for wind, rain and snow, just below and just at each one."""

    def check(self, function, expected):
        """Try each value and check that it gives the right level."""
        for value, level in expected:
            with self.subTest(value=value):
                self.assertEqual(function(value), level)

    def test_wind(self):
        """Example: 24.9 mph is Low, but 25 mph is Moderate."""
        self.check(
            wind_level,
            [
                (0, LOW),
                (24.9, LOW),
                (25, MODERATE),
                (34, MODERATE),
                (34.9, MODERATE),
                (35, HIGH),
                (44.9, HIGH),
                (45, SEVERE),
                (54.9, SEVERE),
                (55, NO_TRAVEL),
            ],
        )

    def test_rain(self):
        """Example: 1.00 inch in an hour is Severe. Anything more is No Travel."""
        self.check(
            rain_level,
            [
                (0, LOW),
                (0.099, LOW),
                (0.10, MODERATE),
                (0.249, MODERATE),
                (0.25, HIGH),
                (0.499, HIGH),
                (0.50, SEVERE),
                (1.00, SEVERE),
                (1.001, NO_TRAVEL),
            ],
        )

    def test_snow(self):
        """Example: 3.0 inches in an hour is Severe. Anything more is No Travel."""
        self.check(
            snow_level,
            [
                (0, LOW),
                (0.49, LOW),
                (0.5, MODERATE),
                (0.99, MODERATE),
                (1.0, HIGH),
                (1.99, HIGH),
                (2.0, SEVERE),
                (3.0, SEVERE),
                (3.01, NO_TRAVEL),
            ],
        )


class LoadRuleTests(SimpleTestCase):
    """Check that a heavy load makes strong wind more dangerous."""

    def test_55_mph_stops_every_load(self):
        """Wind of 55 mph is No Travel, even for an empty truck."""
        self.assertEqual(loaded_wind_level(55, 0), NO_TRAVEL)

    def test_45_to_54_mph_stops_loads_over_30000_lb(self):
        """Exactly 30,000 lb is still Severe. One pound more is No Travel."""
        self.assertEqual(loaded_wind_level(45, 30_000), SEVERE)
        self.assertEqual(loaded_wind_level(45, 30_001), NO_TRAVEL)
        self.assertEqual(loaded_wind_level(54.9, 30_001), NO_TRAVEL)

    def test_35_to_44_mph_is_severe_for_loads_over_40000_lb(self):
        """Exactly 40,000 lb is still High. One pound more is Severe."""
        self.assertEqual(loaded_wind_level(35, 40_000), HIGH)
        self.assertEqual(loaded_wind_level(35, 40_001), SEVERE)
        self.assertEqual(loaded_wind_level(44.9, 40_001), SEVERE)

    def test_load_does_not_change_calmer_wind(self):
        """Below 35 mph, the load should not change the level."""
        self.assertEqual(loaded_wind_level(34.9, 80_000), MODERATE)


class AssessTests(SimpleTestCase):
    """Check the final risk of one checkpoint."""

    def test_worst_condition_wins(self):
        """The wind is Moderate and the rain is Severe, so the answer should be Severe."""
        risk = assess(wind=26, rain=0.6, snow=0, load_lb=10_000)
        self.assertEqual(risk.level, SEVERE)
        self.assertEqual(risk.reasons, ("Rain 0.60 in/hr",))

    def test_load_is_named_when_it_raises_the_level(self):
        """If the load made the level higher, the reason should say it."""
        self.assertEqual(assess(38, 0, 0, 42_000).reasons, ("Wind 38 mph with a 42,000 lb load",))

    def test_low_risk_needs_no_reason(self):
        """When the risk is Low, there is nothing to explain."""
        self.assertEqual(assess(10, 0, 0, 42_000).reasons, ())

    def test_heatmap_score_always_agrees_with_the_level(self):
        """The heatmap and the checkpoints should always show the same level.
        We try many winds, loads, rain and snow.
        """
        for load in (10_000, 35_000, 45_000):
            for wind in range(0, 70):
                for rain, snow in ((0, 0), (0.3, 0), (0, 2.5), (1.2, 0)):
                    level = assess(wind, rain, snow, load).level
                    self.assertEqual(int(score(wind, rain, snow, load)), level)
