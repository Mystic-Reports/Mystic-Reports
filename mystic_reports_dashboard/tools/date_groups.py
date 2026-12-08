"""The intervals of a date slot that no record falls in, as groups."""

from datetime import datetime, timedelta
from itertools import islice

from odoo.models import READ_GROUP_TIME_GRANULARITY
from odoo.tools import date_utils
from odoo.tools.misc import get_lang

# The intervals a date or datetime field is grouped by, as a selection
DATE_INTERVALS = [
    ("day", "Day"),
    ("week", "Week"),
    ("month", "Month"),
    ("quarter", "Quarter"),
    ("year", "Year"),
]

# Past this many an axis is no longer read interval by interval, and a range
# stretched by a mistyped date (a year 2999) or period would never end
MAX_INTERVALS = 1000


def time_order(ranges):
    """A sort key putting a date slot's keys in time, the group of the
    records without a date last.

    :param ranges: the intervals of the slot's date groups
        (`Slot.date_ranges`)
    """
    return lambda key: (key not in ranges, ranges.get(key, {}).get("from", ""))


def empty_date_groups(model, groupby, first, last):
    """One group per interval of ``groupby`` from the one holding ``first``
    to the one holding ``last``, labelled and bounded as ``read_group``
    labels and bounds its own, so an interval filled in is the same group as
    one found. Odoo's ``fill_temporal`` would do this, but given bounds it
    fails on a datetime field. None when they would be more than
    ``MAX_INTERVALS``.

    :param model: the model, in the timezone it groups in
    :param str groupby: a date or datetime field and its interval, as
        ``read_group`` takes it; a month without one
    :param first: the first moment, naive, in that timezone
    :param last: the last moment, likewise
    :return: list of dicts holding the group's label under ``groupby`` and
        its bounds under ``__range``
    """
    field_name, __, granularity = groupby.partition(":")
    granularity = granularity or "month"
    field = model._fields[field_name]
    shift = timedelta()
    if granularity == "week":
        # As read_group starts a week: on the first day of the language's
        first_week_day = int(get_lang(model.env).week_start) - 1
        shift = timedelta(days=first_week_day and 7 - first_week_day)

    def interval_start(moment):
        if field.type == "date" and isinstance(moment, datetime):
            moment = moment.date()
        return date_utils.start_of(moment + shift, granularity) - shift

    starts = date_utils.date_range(
        interval_start(first),
        interval_start(last),
        READ_GROUP_TIME_GRANULARITY[granularity],
    )
    rows = [
        {"__domain": [], groupby: start} for start in islice(starts, MAX_INTERVALS + 1)
    ]
    if len(rows) > MAX_INTERVALS:
        return []
    model._read_group_format_result(rows, [groupby])
    return rows
