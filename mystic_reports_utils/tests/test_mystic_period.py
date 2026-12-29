"""Mystic periods resolve against a dashboard period, or today."""

from datetime import datetime

from freezegun import freeze_time

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged

from odoo.addons.mystic_reports_utils.models.mystic_period import same_point_bounds

# A reporting day: 08:00 24.09 to 08:00 25.09, half-open
DASHBOARD = (datetime(2026, 9, 24, 8), datetime(2026, 9, 25, 8))
NOW = datetime(2026, 10, 5, 10, 30)


@tagged("post_install", "-at_install")
class TestMysticPeriod(TransactionCase):
    def _bounds(self, dashboard=DASHBOARD, now=NOW, **vals):
        period = self.env["mystic.period"].create(vals)
        return period.get_bounds(dashboard, now)

    def _example(self, **vals):
        with freeze_time(NOW):
            Period = self.env["mystic.period"].with_context(tz="UTC", lang="en_US")
            return Period.create(vals).example

    def test_before_end_counts_whole_days_ending_with_the_end_day(self):
        self.assertEqual(
            self._bounds(kind="before_end", span=7, unit="day"),
            (datetime(2026, 9, 19), datetime(2026, 9, 26)),
        )

    def test_before_end_can_stop_before_the_end_day(self):
        self.assertEqual(
            self._bounds(kind="before_end", span=7, include_anchor=False),
            (datetime(2026, 9, 18), datetime(2026, 9, 25)),
        )

    def test_before_end_takes_an_end_at_midnight_as_the_day_before(self):
        self.assertEqual(
            self._bounds(
                (datetime(2026, 9, 24), datetime(2026, 9, 25)),
                kind="before_end",
                span=7,
            ),
            (datetime(2026, 9, 18), datetime(2026, 9, 25)),
        )

    def test_before_end_never_runs_past_today(self):
        self.assertEqual(
            self._bounds(
                (datetime(2026, 10, 1), datetime(2026, 11, 1)),
                kind="before_end",
                span=7,
            ),
            (datetime(2026, 9, 29), datetime(2026, 10, 6)),
        )

    def test_before_end_counts_calendar_months(self):
        self.assertEqual(
            self._bounds(kind="before_end", span=1, unit="month"),
            (datetime(2026, 8, 26), datetime(2026, 9, 26)),
        )

    def test_before_start_ends_the_day_before_the_start(self):
        self.assertEqual(
            self._bounds(kind="before_start", span=2, unit="week"),
            (datetime(2026, 9, 10), datetime(2026, 9, 24)),
        )

    def test_previous_period_keeps_the_length_and_the_times(self):
        self.assertEqual(
            self._bounds(kind="previous"),
            (datetime(2026, 9, 23, 8), datetime(2026, 9, 24, 8)),
        )

    def test_previous_period_in_calendar_months_is_the_months_before(self):
        for dashboard, previous in [
            # A month of 31 days after one of 30
            (
                (datetime(2026, 12, 1), datetime(2027, 1, 1)),
                (datetime(2026, 11, 1), datetime(2026, 12, 1)),
            ),
            # A quarter of 90 days after one of 92, across the year
            (
                (datetime(2026, 1, 1), datetime(2026, 4, 1)),
                (datetime(2025, 10, 1), datetime(2026, 1, 1)),
            ),
            # Not on month starts: as long, as without the option
            (
                (datetime(2026, 12, 7), datetime(2026, 12, 14)),
                (datetime(2026, 11, 30), datetime(2026, 12, 7)),
            ),
        ]:
            with self.subTest(dashboard=dashboard):
                self.assertEqual(
                    self._bounds(dashboard, kind="previous", calendar_months=True),
                    previous,
                )

    def test_the_same_point_of_another_period(self):
        november = (datetime(2026, 11, 1), datetime(2026, 12, 1))
        december = (datetime(2026, 12, 1), datetime(2027, 1, 1))
        for now, compared in [
            (
                datetime(2026, 12, 10, 14),
                (datetime(2026, 11, 1), datetime(2026, 11, 10, 14)),
            ),
            # November has no 31st: all of it, and nothing of December
            (datetime(2026, 12, 31, 14), november),
            # Over, and not begun
            (datetime(2027, 1, 1), november),
            (datetime(2026, 11, 20), november),
        ]:
            with self.subTest(now=now):
                self.assertEqual(same_point_bounds(december, november, now), compared)

    def test_the_same_point_of_another_year_is_the_same_date(self):
        """29 February in one of the years moves no day after it."""

        def year(number):
            return (datetime(number, 1, 1), datetime(number + 1, 1, 1))

        for shown, compared, now, end in [
            (2028, 2027, datetime(2028, 3, 10, 14), datetime(2027, 3, 10, 14)),
            (2029, 2028, datetime(2029, 3, 10, 14), datetime(2028, 3, 10, 14)),
        ]:
            with self.subTest(shown=shown):
                self.assertEqual(
                    same_point_bounds(year(shown), year(compared), now),
                    (datetime(compared, 1, 1), end),
                )

    def test_shifted_period_keeps_the_calendar_shape(self):
        self.assertEqual(
            self._bounds(
                (datetime(2026, 10, 1), datetime(2026, 11, 1)),
                kind="shifted",
                span=1,
                unit="year",
            ),
            (datetime(2025, 10, 1), datetime(2025, 11, 1)),
        )

    def test_to_date_runs_between_day_cuts(self):
        self.assertEqual(
            self._bounds(kind="to_date", span=7, day_cut=8.0),
            (datetime(2026, 9, 29, 8), datetime(2026, 10, 6, 8)),
        )
        self.assertEqual(
            self._bounds(kind="to_date", span=7, day_cut=8.0, include_anchor=False),
            (datetime(2026, 9, 28, 8), datetime(2026, 10, 5, 8)),
        )
        # Before the cut the running day is still yesterday's
        self.assertEqual(
            self._bounds(
                now=datetime(2026, 10, 5, 6, 0), kind="to_date", span=7, day_cut=8.0
            ),
            (datetime(2026, 9, 28, 8), datetime(2026, 10, 5, 8)),
        )

    def test_to_date_without_a_cut_is_whole_days(self):
        self.assertEqual(
            self._bounds(kind="to_date", span=7, include_anchor=False),
            (datetime(2026, 9, 28), datetime(2026, 10, 5)),
        )

    def test_today_stands_in_for_a_missing_dashboard_period(self):
        self.assertEqual(
            self._bounds(dashboard=None, kind="previous"),
            (datetime(2026, 10, 4), datetime(2026, 10, 5)),
        )

    def test_example_ends_a_cut_period_at_its_cut(self):
        self.assertEqual(
            self._example(kind="to_date", span=1, day_cut=8.0, include_anchor=False),
            "For a dashboard period of today: 10/04/2026 08:00 to 10/05/2026 08:00",
        )

    def test_example_ends_whole_days_with_the_last_day_in_them(self):
        self.assertEqual(
            self._example(kind="to_date", span=7, include_anchor=False),
            "For a dashboard period of today: 09/28/2026 to 10/04/2026",
        )

    def test_name_describes_the_settings(self):
        period = self.env["mystic.period"].create(
            {"kind": "before_end", "span": 1, "unit": "week", "include_anchor": False}
        )
        self.assertEqual(period.name, "1 week before the dashboard period ends")
        period.write({"kind": "previous", "calendar_months": True})
        self.assertEqual(period.name, "Previous period, in calendar months")

    def test_length_must_be_positive(self):
        with self.assertRaises(ValidationError):
            self.env["mystic.period"].create({"kind": "before_end", "span": 0})
