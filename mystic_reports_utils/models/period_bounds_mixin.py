"""Timezone-aware normalization of dashboard period bounds."""

import logging
from datetime import datetime, timedelta

import pytz

from odoo import fields

from .period_calculator import PeriodCalculator

_logger = logging.getLogger(__name__)


class PeriodBoundsMixin:
    """Shared period-bound calculation for dashboard and report widgets."""

    def _get_normalized_period_bounds(
        self,
        period_type,
        custom_start,
        custom_end,
        filter_type,
        field_type,
        period_id=None,
    ):
        """Return period bounds ready for a domain, or ``None`` if invalid.

        :param period_id: the ``mystic.period`` a ``mystic_period`` period
            type names
        """
        if period_type == "mystic_period":
            period = self._predefined_period(period_id)
            if not period:
                return None
            start, end = period.get_bounds(None)
            return self._normalize_period_bounds(
                start, end - timedelta(microseconds=1), filter_type, field_type
            )

        reference_date = fields.Datetime.context_timestamp(self, fields.Datetime.now())
        dates = PeriodCalculator.get_period_dates(
            period_type,
            custom_start=custom_start,
            custom_end=custom_end,
            reference_date=reference_date,
        )
        if not dates:
            return None

        return self._normalize_period_bounds(
            *dates,
            filter_type,
            field_type,
            bounds_are_utc=period_type == "custom",
        )

    def _predefined_period(self, period_id):
        """The period a dashboard names, read as config (any viewer may
        see a dashboard set to it), or an empty recordset when it is gone."""
        period = self.env["mystic.period"].sudo().browse(period_id or 0).exists()
        if not period:
            _logger.warning("Unknown predefined period %s", period_id)
        return period

    def _dashboard_period_bounds(self, dashboard_period_config):
        """The dashboard period as half-open naive bounds in the user's
        timezone, or ``None`` without one. Preset bounds end at the last
        microsecond of a day; here the end is the next midnight.
        """
        period = (dashboard_period_config or {}).get("period")
        if not period:
            return None
        if period == "mystic_period":
            predefined = self._predefined_period(
                dashboard_period_config.get("period_id")
            )
            return predefined.get_bounds(None) if predefined else None
        dates = PeriodCalculator.get_period_dates(
            period,
            custom_start=dashboard_period_config.get("custom_start"),
            custom_end=dashboard_period_config.get("custom_end"),
            reference_date=fields.Datetime.context_timestamp(
                self, fields.Datetime.now()
            ),
        )
        if not dates:
            return None
        start, end = dates
        if period == "custom":
            return (self._utc_to_user_datetime(start), self._utc_to_user_datetime(end))
        return (start, end + timedelta(microseconds=1))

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

    def _normalize_period_bounds(
        self, start, end, filter_type, field_type, bounds_are_utc=False
    ):
        """Normalize bounds for date/datetime fields in the user's timezone."""
        if bounds_are_utc and (filter_type == "date" or field_type == "date"):
            start = self._utc_to_user_datetime(start)
            end = self._utc_to_user_datetime(end)

        if filter_type == "date" and field_type == "datetime":
            if isinstance(start, datetime):
                start = start.replace(hour=0, minute=0, second=0, microsecond=0)
            if isinstance(end, datetime):
                end = end.replace(hour=23, minute=59, second=59, microsecond=999999)
            start = self._user_datetime_to_utc(start)
            end = self._user_datetime_to_utc(end)
        elif filter_type == "date" and field_type == "date":
            if isinstance(start, datetime):
                start = start.date()
            if isinstance(end, datetime):
                end = end.date()
        elif filter_type == "datetime" and field_type == "date":
            if isinstance(start, datetime):
                start = start.date()
            if isinstance(end, datetime):
                end = end.date()
        elif filter_type == "datetime" and field_type == "datetime":
            if not bounds_are_utc:
                start = self._user_datetime_to_utc(start)
                end = self._user_datetime_to_utc(end)

        return start, end
