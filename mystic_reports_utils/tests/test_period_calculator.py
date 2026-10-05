from datetime import date, datetime, time

from odoo.tests import TransactionCase, tagged

from odoo.addons.mystic_reports_utils.models.period_calculator import PeriodCalculator


@tagged("post_install", "-at_install")
class TestPeriodCalculator(TransactionCase):
    def test_last_2_weeks_uses_two_previous_calendar_weeks(self):
        start, end = PeriodCalculator.get_period_dates(
            "last_2_weeks",
            reference_date=datetime(2026, 6, 15, 10, 30),
        )

        self.assertEqual(start, datetime(2026, 6, 1, 0, 0))
        self.assertEqual(end, datetime.combine(date(2026, 6, 14), time.max))

    def test_last_7_days_includes_reference_day(self):
        start, end = PeriodCalculator.get_period_dates(
            "last_7_days",
            reference_date=datetime(2026, 6, 15, 10, 30),
        )

        self.assertEqual(start, datetime(2026, 6, 9, 0, 0))
        self.assertEqual(end, datetime.combine(date(2026, 6, 15), time.max))

    def test_last_14_days_includes_reference_day(self):
        start, end = PeriodCalculator.get_period_dates(
            "last_14_days",
            reference_date=datetime(2026, 6, 15, 10, 30),
        )

        self.assertEqual(start, datetime(2026, 6, 2, 0, 0))
        self.assertEqual(end, datetime.combine(date(2026, 6, 15), time.max))
