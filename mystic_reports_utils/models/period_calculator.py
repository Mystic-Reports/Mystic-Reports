import logging
from datetime import datetime, timedelta

from odoo import fields

_logger = logging.getLogger(__name__)


class PeriodCalculator:
    """Utility for calculating precise date ranges from period types.

    Handles dashboard period presets with proper calendar arithmetic,
    avoiding imprecise timedelta approximations for months/quarters/years.
    """

    # flake8: noqa: C901, B950
    @staticmethod
    def get_period_dates(
        period_type, custom_start=None, custom_end=None, reference_date=None
    ):
        print("trigger this function 2")
        print(f"period_type: {period_type}")
        print(f"custom_start: {custom_start}")
        print(f"custom_end: {custom_end}")
        """Calculate start and end datetimes for a period type.

        Args:
            period_type: One of: today, yesterday, this_week, last_week, last_2_weeks,
                        this_month, last_month, this_quarter, last_quarter, this_year, custom
            custom_start: datetime for custom period start (required if period_type='custom')
            custom_end: datetime for custom period end (required if period_type='custom')
            reference_date: datetime to use as "now" (defaults to current datetime)

        Returns:
            tuple: (start_datetime, end_datetime) as timezone-aware datetimes, or None if invalid

        All calculations use inclusive ranges (start of day to end of day).
        Week boundaries follow ISO 8601 (Monday = week start).
        Quarters are calendar quarters (Q1=Jan-Mar, Q2=Apr-Jun, Q3=Jul-Sep, Q4=Oct-Dec).
        """
        if not period_type:
            return None

        now = reference_date or fields.Datetime.now()

        if period_type == "custom":
            print("trigger this function 22")
            if not custom_start or not custom_end:
                _logger.warning("Custom period requires custom_start and custom_end")
                return None
            return (custom_start, custom_end)

        # Get the date portion for day-based calculations
        today = now.date()

        if period_type == "today":
            return (
                datetime.combine(today, datetime.min.time()),
                datetime.combine(today, datetime.max.time()),
            )

        elif period_type == "yesterday":
            yesterday = today - timedelta(days=1)
            return (
                datetime.combine(yesterday, datetime.min.time()),
                datetime.combine(yesterday, datetime.max.time()),
            )

        elif period_type == "this_week":
            # ISO 8601: Monday = 0, Sunday = 6
            weekday = today.weekday()
            monday = today - timedelta(days=weekday)
            sunday = monday + timedelta(days=6)
            return (
                datetime.combine(monday, datetime.min.time()),
                datetime.combine(sunday, datetime.max.time()),
            )

        elif period_type == "last_week":
            weekday = today.weekday()
            this_monday = today - timedelta(days=weekday)
            last_monday = this_monday - timedelta(days=7)
            last_sunday = last_monday + timedelta(days=6)
            return (
                datetime.combine(last_monday, datetime.min.time()),
                datetime.combine(last_sunday, datetime.max.time()),
            )

        elif period_type == "last_2_weeks":
            weekday = today.weekday()
            this_monday = today - timedelta(days=weekday)
            two_weeks_ago_monday = this_monday - timedelta(days=14)
            last_sunday = this_monday - timedelta(days=1)
            return (
                datetime.combine(two_weeks_ago_monday, datetime.min.time()),
                datetime.combine(last_sunday, datetime.max.time()),
            )

        elif period_type == "this_month":
            first_day = today.replace(day=1)
            # Get last day of month
            if today.month == 12:
                last_day = today.replace(day=31)
            else:
                next_month = today.replace(month=today.month + 1, day=1)
                last_day = next_month - timedelta(days=1)
            return (
                datetime.combine(first_day, datetime.min.time()),
                datetime.combine(last_day, datetime.max.time()),
            )

        elif period_type == "last_month":
            first_day_this_month = today.replace(day=1)
            last_day_last_month = first_day_this_month - timedelta(days=1)
            first_day_last_month = last_day_last_month.replace(day=1)
            return (
                datetime.combine(first_day_last_month, datetime.min.time()),
                datetime.combine(last_day_last_month, datetime.max.time()),
            )

        elif period_type == "this_quarter":
            # Determine current quarter
            quarter = (today.month - 1) // 3 + 1
            first_month = (quarter - 1) * 3 + 1
            last_month = first_month + 2

            first_day = today.replace(month=first_month, day=1)

            # Last day of quarter
            if last_month == 12:
                last_day = today.replace(month=12, day=31)
            else:
                next_quarter_first = today.replace(month=last_month + 1, day=1)
                last_day = next_quarter_first - timedelta(days=1)

            return (
                datetime.combine(first_day, datetime.min.time()),
                datetime.combine(last_day, datetime.max.time()),
            )

        elif period_type == "last_quarter":
            # Determine current quarter
            current_quarter = (today.month - 1) // 3 + 1
            last_quarter = current_quarter - 1 if current_quarter > 1 else 4

            # Calculate year
            year = today.year if current_quarter > 1 else today.year - 1

            first_month = (last_quarter - 1) * 3 + 1
            last_month = first_month + 2

            first_day = datetime(year, first_month, 1).date()

            # Last day of quarter
            if last_month == 12:
                last_day = datetime(year, 12, 31).date()
            else:
                next_quarter_first = datetime(year, last_month + 1, 1).date()
                last_day = next_quarter_first - timedelta(days=1)

            return (
                datetime.combine(first_day, datetime.min.time()),
                datetime.combine(last_day, datetime.max.time()),
            )

        elif period_type == "this_year":
            first_day = today.replace(month=1, day=1)
            last_day = today.replace(month=12, day=31)
            return (
                datetime.combine(first_day, datetime.min.time()),
                datetime.combine(last_day, datetime.max.time()),
            )

        else:
            _logger.warning("Unknown period type: %s", period_type)
            return None

    @staticmethod
    def get_last_current_period_dates(
        custom_last_period=None,
        last_from_current_days=None,
        reference_date=None,
    ):
        """
        Calculate relative period dates (day-based only).

        Priority:
        1) custom_last_period (selection)
        2) last_from_current_days (manual number)

        Entry point:
            start of current day (00:00:00)

        Returns:
            (date_from, date_to) or None
        """

        # Entry point — start of today
        base_dt = reference_date or datetime.now()
        base_dt = base_dt.replace(hour=0, minute=0, second=0, microsecond=0)

        # End of today (inclusive)
        date_to = base_dt + timedelta(days=1) - timedelta(seconds=1)

        # Selector-based periods (HIGHER PRIORITY)
        PERIOD_DAYS_MAP = {
            "rel_7_days": 7,
            "rel_14_days": 14,
            "rel_30_days": 30,
            "rel_90_days": 90,
            "rel_180_days": 180,
            "rel_365_days": 365,
        }

        # Case 1: period selected in selector
        if custom_last_period in PERIOD_DAYS_MAP:
            days = PERIOD_DAYS_MAP[custom_last_period]
            date_from = base_dt - timedelta(days=days)
            return (date_from, date_to)

        # Case 2: manual number of days entered
        if last_from_current_days > 0:
            date_from = base_dt - timedelta(days=last_from_current_days)
            return (date_from, date_to)

        # Nothing provided
        _logger.warning(
            "No valid period provided: custom_last_period=%s, last_from_current_days=%s",
            custom_last_period,
            last_from_current_days,
        )
        return None