from django.test import SimpleTestCase

from planner.schedule import HOUR, elapsed_seconds, planned_stops


class ScheduleTests(SimpleTestCase):
    def elapsed(self, hours):
        return elapsed_seconds(hours * HOUR, planned_stops(hours * HOUR)) / HOUR

    def test_short_drive_has_no_stops(self):
        self.assertEqual(self.elapsed(8), 8)

    def test_break_after_eight_hours(self):
        self.assertEqual(self.elapsed(10), 10.5)

    def test_night_rest_after_eleven_hours(self):
        self.assertEqual(self.elapsed(11), 11.5)
        self.assertEqual(self.elapsed(12), 22.5)

    def test_second_shift_needs_its_own_break(self):
        self.assertEqual(self.elapsed(20), 31)
        self.assertEqual([s.kind for s in planned_stops(23 * HOUR)], ["break", "rest"] * 2)

    def test_stops_only_delay_the_road_after_them(self):
        stops = planned_stops(20 * HOUR)
        self.assertEqual(elapsed_seconds(7 * HOUR, stops), 7 * HOUR)
        self.assertEqual(elapsed_seconds(9 * HOUR, stops), 9.5 * HOUR)
