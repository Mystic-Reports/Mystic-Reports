from datetime import date, datetime

from odoo.tests import TransactionCase, tagged

from odoo.addons.mystic_reports_utils.models.period_calculator import preset_days


@tagged("post_install", "-at_install")
class TestPeriodCalculator(TransactionCase):
    def test_trailing_days_include_today(self):
        today = date(2026, 6, 15)
        self.assertEqual(
            preset_days("last_7_days", today), (date(2026, 6, 9), date(2026, 6, 16))
        )
        self.assertEqual(
            preset_days("last_14_days", today), (date(2026, 6, 2), date(2026, 6, 16))
        )

    def test_weeks_start_on_monday(self):
        sunday = date(2026, 6, 14)
        self.assertEqual(
            preset_days("this_week", sunday), (date(2026, 6, 8), date(2026, 6, 15))
        )
        self.assertEqual(
            preset_days("last_2_weeks", date(2026, 6, 15)),
            (date(2026, 6, 1), date(2026, 6, 15)),
        )

    def test_periods_across_the_new_year(self):
        cases = [
            ("this_month", date(2026, 12, 10), (date(2026, 12, 1), date(2027, 1, 1))),
            ("last_month", date(2026, 1, 10), (date(2025, 12, 1), date(2026, 1, 1))),
            ("this_quarter", date(2026, 11, 3), (date(2026, 10, 1), date(2027, 1, 1))),
            ("last_quarter", date(2026, 2, 3), (date(2025, 10, 1), date(2026, 1, 1))),
            ("last_week", date(2026, 1, 1), (date(2025, 12, 22), date(2025, 12, 29))),
        ]
        for period, today, days in cases:
            with self.subTest(period=period):
                self.assertEqual(preset_days(period, today), days)

    def test_a_custom_period_of_dates_runs_through_its_last_day(self):
        """Picked as dates, the end of a custom period is the start of its
        last day; anchoring a predefined period on it must keep that day."""
        bounds = (
            self.env["mystic.domain.builder.mixin"]
            .with_context(tz="UTC")
            ._dashboard_period_bounds(
                {
                    "period": "custom",
                    "filter_type": "date",
                    "custom_start": datetime(2026, 10, 1),
                    "custom_end": datetime(2026, 10, 10),
                }
            )
        )
        self.assertEqual(bounds, (datetime(2026, 10, 1), datetime(2026, 10, 11)))

    def test_a_custom_period_of_moments_ending_at_midnight_ends_the_day_before(
        self,
    ):
        """A predefined period anchored on it ends with the day before; a
        date field still takes the day the end falls on."""
        widget = self.env["mystic.domain.builder.mixin"].with_context(tz="UTC")
        start, end = datetime(2025, 10, 1), datetime(2025, 10, 10)
        week = self.env["mystic.period"].create({"kind": "before_end", "span": 7})

        anchor = widget._dashboard_period_bounds(
            {
                "period": "custom",
                "filter_type": "datetime",
                "custom_start": start,
                "custom_end": end,
            }
        )
        self.assertEqual(
            week.get_bounds(anchor), (datetime(2025, 10, 3), datetime(2025, 10, 10))
        )
        self.assertEqual(
            widget._get_normalized_period_bounds(
                "custom", start, end, "datetime", "date"
            ),
            (date(2025, 10, 1), date(2025, 10, 10)),
        )

    def test_a_custom_period_of_moments_keeps_its_bounds(self):
        """03:30 is there twice in Kyiv on 2026-10-25; the first one, 00:30
        UTC, must not turn into the second."""
        bounds = (
            self.env["mystic.domain.builder.mixin"]
            .with_context(tz="Europe/Kyiv")
            ._get_normalized_period_bounds(
                "custom",
                datetime(2026, 10, 25, 0, 30),
                datetime(2026, 10, 25, 9, 0),
                "datetime",
                "datetime",
            )
        )
        self.assertEqual(
            bounds, (datetime(2026, 10, 25, 0, 30), datetime(2026, 10, 25, 9, 0))
        )
