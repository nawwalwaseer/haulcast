"""Tests for the driver breaks and rest."""

from django.test import SimpleTestCase

from planner.schedule import HOUR, elapsed_seconds, planned_stops


class ScheduleTests(SimpleTestCase):
    """Check the total trip time after we add the stops."""

    def elapsed(self, hours):
        """Give the driving hours and get the total hours with all the stops."""
        return elapsed_seconds(hours * HOUR, planned_stops(hours * HOUR)) / HOUR

    def test_short_drive_has_no_stops(self):
        """8 hours of driving needs no stop."""
        self.assertEqual(self.elapsed(8), 8)

    def test_break_after_eight_hours(self):
        """10 hours of driving has one 30 minute break, so it takes 10.5 hours."""
        self.assertEqual(self.elapsed(10), 10.5)

    def test_night_rest_after_eleven_hours(self):
        """11 hours of driving has only the break. 12 hours also needs the 10 hour rest."""
        self.assertEqual(self.elapsed(11), 11.5)
        self.assertEqual(self.elapsed(12), 22.5)

    def test_second_shift_needs_its_own_break(self):
        """After the long rest, the driver starts again and needs a new break later."""
        self.assertEqual(self.elapsed(20), 31)
        self.assertEqual([s.kind for s in planned_stops(23 * HOUR)], ["break", "rest"] * 2)

    def test_stops_only_delay_the_road_after_them(self):
        """A break at hour 8 should not change the time at hour 7."""
        stops = planned_stops(20 * HOUR)
        self.assertEqual(elapsed_seconds(7 * HOUR, stops), 7 * HOUR)
        self.assertEqual(elapsed_seconds(9 * HOUR, stops), 9.5 * HOUR)
