"""Timezone-aware normalization of dashboard period bounds."""

import logging
from datetime import datetime, time, timedelta

import pytz

from odoo import fields

from .period_calculator import preset_days

_logger = logging.getLogger(__name__)


class PeriodBoundsMixin:
    """Shared period-bound calculation for dashboard and report widgets.

    Every period becomes half-open bounds ``[start, end)`` of naive
    datetimes in the user's timezone first; a domain then compares a field
    with them as its type needs (``_field_bounds``).
    """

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
        """The period a dashboard names, read as config (any viewer may
        see a dashboard set to it), or an empty recordset when it is gone."""
        period = self.env["mystic.period"].sudo().browse(period_id or 0).exists()
        if not period:
            _logger.warning("Unknown predefined period %s", period_id)
        return period

    def _dashboard_period_config(self):
        """The dashboard period the context carries, or ``None`` without
        one."""
        context = self.env.context
        if not context.get("dashboard_period"):
            return None
        return {
            "period": context["dashboard_period"],
            "period_id": context.get("dashboard_period_id"),
            "custom_start": context.get("dashboard_custom_start"),
            "custom_end": context.get("dashboard_custom_end"),
            "filter_type": context.get("dashboard_filter_type", "datetime"),
        }

    def _dashboard_period_bounds(self, dashboard_period_config):
        """The dashboard period as half-open bounds in the user's timezone,
        or ``None`` without one."""
        config = dashboard_period_config or {}
        if not config.get("period"):
            return None
        return self._period_local_bounds(
            config["period"],
            config.get("custom_start"),
            config.get("custom_end"),
            config.get("filter_type", "datetime"),
            config.get("period_id"),
        )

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
