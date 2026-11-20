"""A period of a record's own, and the arithmetic of periods."""

import logging
from datetime import datetime, time, timedelta

import pytz

from odoo import api, exceptions, fields, models

from .period_calculator import preset_days

_logger = logging.getLogger(__name__)


class MysticPeriodMixin(models.AbstractModel):
    """A period of the record's own: which period its records are filtered
    by. Applying it to a date field is for the model that has one
    (`mystic.domain.builder.mixin`).

    A model shown inside something with a period of its own (a dashboard)
    may follow that one instead (`_period_config`) and count a Mystic period
    from it (`_period_anchor_bounds`).

    Every period becomes half-open bounds ``[start, end)`` of naive datetimes
    in the user's timezone first; a domain then compares a field with them as
    its type needs (``_field_bounds``).
    """

    _name = "mystic.period.mixin"
    _description = "Mystic Period Mixin"

    period_type = fields.Selection(
        [
            ("today", "Today"),
            ("yesterday", "Yesterday"),
            ("last_7_days", "Last 7 Days"),
            ("last_14_days", "Last 14 Days"),
            ("this_week", "This Week"),
            ("last_week", "Last Week"),
            ("last_2_weeks", "Last 2 Weeks"),
            ("this_month", "This Month"),
            ("last_month", "Last Month"),
            ("this_quarter", "This Quarter"),
            ("last_quarter", "Last Quarter"),
            ("this_year", "This Year"),
            ("fixed_start", "Fixed Start Date"),
            ("custom", "Custom Period"),
            ("mystic_period", "Mystic Period"),
        ],
        default="this_month",
        index=True,
    )
    mystic_period_id = fields.Many2one(
        "mystic.period",
        ondelete="restrict",
        help="A period relative to the dashboard period, or to today",
    )
    fixed_start_date = fields.Date()
    custom_start_date = fields.Datetime()
    custom_end_date = fields.Datetime()

    @api.constrains("period_type", "mystic_period_id")
    def _check_mystic_period(self):
        for record in self:
            if record.period_type == "mystic_period" and not record.mystic_period_id:
                raise exceptions.ValidationError(
                    self.env._("Choose the Mystic period to show.")
                )

    def _period_config(self):
        """The period this record's records are filtered by: its own.

        :return: dict with keys period, period_id, custom_start, custom_end,
            filter_type ('date' or 'datetime'); ``period_id`` is ``None`` for
            a period of one's own, whose Mystic period is ``mystic_period_id``
        """
        return {
            "period": self.period_type,
            "period_id": None,
            "custom_start": self.custom_start_date,
            "custom_end": self.custom_end_date,
            # A period of one's own is picked as moments
            "filter_type": "datetime",
        }

    def _period_values(self):
        """This record's own period, as values another record takes it with
        (a multi-source widget's sources)."""
        self.ensure_one()
        return {
            "period_type": self.period_type,
            "mystic_period_id": self.mystic_period_id.id,
            "fixed_start_date": self.fixed_start_date,
            "custom_start_date": self.custom_start_date,
            "custom_end_date": self.custom_end_date,
        }

    def _period_anchor_bounds(self):
        """What a Mystic period of one's own counts from, as half-open
        bounds in the user's timezone; ``None`` for today."""
        return None

    def _period_bounds(self):
        """The period this record's records are filtered by, as half-open
        bounds in the user's timezone, or ``None`` without one."""
        config = self._period_config()
        if config["period"] == "fixed_start" and self.fixed_start_date:
            # From the start of that day up to now
            now = self._utc_to_user_datetime(fields.Datetime.now())
            return (
                datetime.combine(self.fixed_start_date, datetime.min.time()),
                now + timedelta(microseconds=1),
            )
        if config["period"] == "mystic_period" and config["period_id"] is None:
            if not self.mystic_period_id:
                return None
            return self.mystic_period_id.get_bounds(self._period_anchor_bounds())
        return self._period_local_bounds(
            config["period"],
            config["custom_start"],
            config["custom_end"],
            config["filter_type"],
            config["period_id"],
        )

    def _period_name(self, config):
        """The name of a period: a preset's or a Mystic period's, empty for a
        range of dates.

        :param config: a period as `_period_config` returns it
        """
        if not config or not config.get("period"):
            return ""
        if config["period"] == "mystic_period":
            period = (
                self._predefined_period(config["period_id"])
                if config["period_id"]
                else self.mystic_period_id
            )
            return period.name or ""
        if config["period"] in ("custom", "fixed_start"):
            return ""
        labels = dict(self._fields["period_type"]._description_selection(self.env))
        return labels.get(config["period"], "")

    def _period_local_bounds(
        self,
        period_type,
        custom_start=None,
        custom_end=None,
        filter_type="datetime",
        period_id=None,
    ):
        """A period as half-open bounds in the user's timezone, or ``None``.

        :param custom_start: start of a custom period, in UTC
        :param custom_end: end of a custom period, in UTC; picked as a
            moment it closes the period, so one at midnight ends it with the
            day before, and picked as a date (``filter_type`` ``date``) the
            whole day is in the period
        :param period_id: the ``mystic.period`` a ``mystic_period`` names
        """
        if period_type == "mystic_period":
            period = self._predefined_period(period_id)
            return period.get_bounds(None) if period else None
        if period_type == "custom":
            if not custom_start or not custom_end:
                return None
            start = self._utc_to_user_datetime(custom_start)
            end = self._utc_to_user_datetime(custom_end)
            if filter_type == "date":
                return (
                    datetime.combine(start.date(), time.min),
                    datetime.combine(end.date() + timedelta(days=1), time.min),
                )
            return start, end
        today = fields.Datetime.context_timestamp(self, fields.Datetime.now()).date()
        days = preset_days(period_type, today)
        if not days:
            return None
        return tuple(datetime.combine(day, time.min) for day in days)

    def _field_bounds(self, bounds, field_type):
        """Half-open local bounds as the inclusive ones a domain on a field
        of ``field_type`` compares with: dates, or datetimes in UTC."""
        start, end = bounds
        end -= timedelta(microseconds=1)
        if field_type == "date":
            return start.date(), end.date()
        return self._user_datetime_to_utc(start), self._user_datetime_to_utc(end)

    def _get_normalized_period_bounds(
        self,
        period_type,
        custom_start,
        custom_end,
        filter_type,
        field_type,
        period_id=None,
    ):
        """Return period bounds ready for a domain, or ``None`` if invalid."""
        if (
            period_type == "custom"
            and filter_type == "datetime"
            and custom_start
            and custom_end
        ):
            # The moments picked, the end included: for a datetime field as
            # they are, in UTC, since a way through the user's timezone would
            # move a bound in the hour repeated when the clocks go back; for a
            # date field the days they fall on
            if field_type == "datetime":
                return custom_start, custom_end
            return (
                self._utc_to_user_datetime(custom_start).date(),
                self._utc_to_user_datetime(custom_end).date(),
            )
        bounds = self._period_local_bounds(
            period_type, custom_start, custom_end, filter_type, period_id
        )
        return self._field_bounds(bounds, field_type) if bounds else None

    def _predefined_period(self, period_id):
        """A predefined period, by its id, read as config (whoever sees what
        names it may see it), or an empty recordset when it is gone."""
        period = self.env["mystic.period"].sudo().browse(period_id or 0).exists()
        if not period:
            _logger.warning("Unknown predefined period %s", period_id)
        return period

    def _get_user_timezone(self):
        try:
            return pytz.timezone(
                self.env.context.get("tz") or self.env.user.tz or "UTC"
            )
        except pytz.exceptions.UnknownTimeZoneError:
            return pytz.UTC

    def _utc_to_user_datetime(self, value):
        if not isinstance(value, datetime):
            return value
        value = (
            value.astimezone(pytz.UTC)
            if value.tzinfo
            else pytz.UTC.localize(value, is_dst=False)
        )
        return value.astimezone(self._get_user_timezone()).replace(tzinfo=None)

    def _user_datetime_to_utc(self, value):
        if not isinstance(value, datetime):
            return value
        if value.tzinfo:
            return value.astimezone(pytz.UTC).replace(tzinfo=None)
        return (
            self._get_user_timezone()
            .localize(value, is_dst=False)
            .astimezone(pytz.UTC)
            .replace(tzinfo=None)
        )
