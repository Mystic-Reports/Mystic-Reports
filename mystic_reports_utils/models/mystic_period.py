"""Periods defined relative to the dashboard period, or to today."""

from datetime import datetime, time, timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, exceptions, fields, models
from odoo.tools import format_date

ONE_DAY = timedelta(days=1)
# Period bounds are half-open; domains want the last instant inside
TICK = timedelta(microseconds=1)


def previous_bounds(bounds, calendar_months=False):
    """The period just before ``bounds``, as long, both half-open.

    :param calendar_months: measure a period from the first of a month to the
        first of a month in months, not in days: November comes before
        December, the quarter before a quarter
    """
    start, end = bounds
    if calendar_months and all(
        value.day == 1 and value.time() == time.min for value in bounds
    ):
        months = (end.year - start.year) * 12 + end.month - start.month
        return (start - relativedelta(months=months), start)
    return (start - (end - start), start)


def same_point_bounds(bounds, compared, now):
    """What to compare a period still running with: ``compared``, cut as far
    from its start as ``now`` is from the start of ``bounds``, so a month ten
    days old is not measured against a whole one. Whole years apart, it is cut
    at the same date: as many days on is another date once a 29 February is
    between. A period over, or not begun, is compared with all of
    ``compared``. All half-open.

    :param now: the current moment, in the bounds' timezone
    """
    start, end = bounds
    if not start <= now < end:
        return compared
    compared_start, compared_end = compared
    years = relativedelta(years=start.year - compared_start.year)
    if years and compared_start + years == start:
        point = now - years
    else:
        point = compared_start + (now - start)
    return (compared_start, min(compared_end, point))


class MysticPeriod(models.Model):
    _name = "mystic.period"
    _description = "Mystic Period"
    _order = "name, id"

    name = fields.Char(compute="_compute_name", store=True, readonly=False)
    kind = fields.Selection(
        [
            ("before_end", "Before the dashboard period ends"),
            ("before_start", "Before the dashboard period starts"),
            ("previous", "Previous period"),
            ("shifted", "Dashboard period shifted back"),
            ("to_date", "Up to today"),
        ],
        required=True,
        default="before_end",
        help="Where the period sits. The three dashboard-relative kinds count "
        "from the dashboard period a viewer has chosen; without one (an "
        "export, a preview) today stands in for it.",
    )
    span = fields.Integer(
        default=7,
        help="How long the period is. The previous period is as long as the "
        "dashboard period itself.",
    )
    unit = fields.Selection(
        [
            ("day", "Days"),
            ("week", "Weeks"),
            ("month", "Months"),
            ("year", "Years"),
        ],
        required=True,
        default="day",
    )
    calendar_months = fields.Boolean(
        string="In calendar months",
        help="A dashboard period from the first of a month to the first of a "
        "month is preceded by as many whole months: November before December, "
        "the quarter before a quarter. Any other is preceded by a period as "
        "long.",
    )
    include_anchor = fields.Boolean(
        string="Include the last day",
        default=True,
        help="Count the day the dashboard period ends (or today) as the last "
        "day of this period; otherwise the period stops before it.",
    )
    day_cut = fields.Float(
        string="Day starts at",
        default=0.0,
        help="Time of day a day begins at: 08:00 makes a day run from 08:00 "
        "to 08:00, as a daily report does.",
    )
    example = fields.Char(
        compute="_compute_example",
        help="What this period covers right now, for a dashboard period of today",
    )

    @api.constrains("kind", "span")
    def _check_length(self):
        for period in self:
            if period.kind != "previous" and period.span < 1:
                raise exceptions.ValidationError(
                    self.env._("A period must be at least one unit long.")
                )

    @api.constrains("day_cut")
    def _check_day_cut(self):
        for period in self:
            if not 0 <= period.day_cut < 24:
                raise exceptions.ValidationError(
                    self.env._("The day must start at a time of day.")
                )

    @api.depends("kind", "span", "unit", "calendar_months", "include_anchor", "day_cut")
    def _compute_name(self):
        for period in self:
            period.name = period._describe()

    def _unit_name(self):
        names = {
            "day": (self.env._("day"), self.env._("days")),
            "week": (self.env._("week"), self.env._("weeks")),
            "month": (self.env._("month"), self.env._("months")),
            "year": (self.env._("year"), self.env._("years")),
        }
        return names[self.unit][self.span != 1]

    def _describe(self):
        self.ensure_one()
        span = f"{self.span} {self._unit_name()}"
        if self.kind == "before_end":
            if self.include_anchor:
                return self.env._("%s ending with the dashboard period", span)
            return self.env._("%s before the dashboard period ends", span)
        if self.kind == "before_start":
            return self.env._("%s before the dashboard period", span)
        if self.kind == "previous":
            if self.calendar_months:
                return self.env._("Previous period, in calendar months")
            return self.env._("Previous period")
        if self.kind == "shifted":
            return self.env._("Dashboard period %s earlier", span)
        tail = "" if self.include_anchor else self.env._(" to yesterday")
        if self.day_cut:
            tail += self.env._(" (days from %s)", self._format_cut())
        return self.env._("Last %s", span) + tail

    def _format_cut(self):
        hours = int(self.day_cut)
        return f"{hours:02d}:{round((self.day_cut - hours) * 60):02d}"

    @api.depends("kind", "span", "unit", "calendar_months", "include_anchor", "day_cut")
    def _compute_example(self):
        now = fields.Datetime.context_timestamp(self, fields.Datetime.now()).replace(
            tzinfo=None
        )
        for period in self:
            if period.kind != "previous" and period.span < 1:
                period.example = False
                continue
            start, end = period._format_bounds(*period.get_bounds(None, now))
            period.example = self.env._(
                "For a dashboard period of today: %(start)s to %(end)s",
                start=start,
                end=end,
            )

    def _format_bounds(self, start, end):
        """Half-open bounds as the dashboard shows them: whole days by the
        first and the last day in them, a period cut at a time of day by the
        moments it starts and ends, as a daily report runs "08:00 to 08:00"."""
        if start.time() == end.time() == time.min:
            return format_date(self.env, start), format_date(self.env, end - TICK)
        return tuple(
            f"{format_date(self.env, value)} {value.strftime('%H:%M')}"
            for value in (start, end)
        )

    def _length_delta(self):
        self.ensure_one()
        if self.unit == "week":
            return timedelta(weeks=self.span)
        if self.unit == "month":
            return relativedelta(months=self.span)
        if self.unit == "year":
            return relativedelta(years=self.span)
        return timedelta(days=self.span)

    def get_bounds(self, anchor_bounds=None, now=None):
        """The period as a half-open ``(start, end)`` of naive datetimes in
        the user's timezone.

        :param anchor_bounds: the period it counts from (a dashboard's),
            half-open, in the same form; ``None`` when there is none, in
            which case today stands in
        :param now: the current moment in the user's timezone
        """
        self.ensure_one()
        if now is None:
            now = fields.Datetime.context_timestamp(
                self, fields.Datetime.now()
            ).replace(tzinfo=None)
        today = datetime.combine(now.date(), time.min)
        if not anchor_bounds:
            anchor_bounds = (today, today + ONE_DAY)
        start, end = anchor_bounds

        if self.kind == "previous":
            return previous_bounds(anchor_bounds, self.calendar_months)
        span = self._length_delta()
        if self.kind == "shifted":
            return (start - span, end - span)
        if self.kind == "before_start":
            day = datetime.combine(start.date(), time.min)
            return (day - span, day)
        if self.kind == "before_end":
            # The end is exclusive, so a period ending at midnight ends with
            # the day before; and no day runs past today
            last_day = datetime.combine((end - TICK).date(), time.min)
            if not self.include_anchor:
                last_day -= ONE_DAY
            last_day = min(last_day, today)
            return (last_day + ONE_DAY - span, last_day + ONE_DAY)
        # to_date: the current day begins at the latest cut not after now
        day_start = today + timedelta(hours=self.day_cut)
        if day_start > now:
            day_start -= ONE_DAY
        end = day_start + ONE_DAY if self.include_anchor else day_start
        return (end - span, end)
