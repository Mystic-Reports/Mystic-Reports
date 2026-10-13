"""The dashboard period presets as calendar arithmetic."""

from dateutil.relativedelta import relativedelta

from odoo.tools import date_utils


def preset_days(period, today):
    """The days of a preset period around ``today``: the first day and the
    day after the last, or ``None`` for a period that is no preset. Weeks
    start on Monday, quarters are calendar quarters."""
    day = relativedelta(days=1)
    week = date_utils.start_of(today, "week")
    month = date_utils.start_of(today, "month")
    quarter = date_utils.start_of(today, "quarter")
    year = date_utils.start_of(today, "year")
    return {
        "today": (today, today + day),
        "yesterday": (today - day, today),
        "last_7_days": (today - relativedelta(days=6), today + day),
        "last_14_days": (today - relativedelta(days=13), today + day),
        "this_week": (week, week + relativedelta(weeks=1)),
        "last_week": (week - relativedelta(weeks=1), week),
        "last_2_weeks": (week - relativedelta(weeks=2), week),
        "this_month": (month, month + relativedelta(months=1)),
        "last_month": (month - relativedelta(months=1), month),
        "this_quarter": (quarter, quarter + relativedelta(months=3)),
        "last_quarter": (quarter - relativedelta(months=3), quarter),
        "this_year": (year, year + relativedelta(years=1)),
    }.get(period)
