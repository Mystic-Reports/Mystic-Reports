"""Timezone-aware normalization of dashboard period bounds."""

from datetime import datetime

import pytz

from odoo import fields

from .period_calculator import PeriodCalculator


class PeriodBoundsMixin:
    """Shared period-bound calculation for dashboard and report widgets."""

    def _get_normalized_period_bounds(
        self,
        period_type,
        custom_start,
        custom_end,
        filter_type,
        field_type,
    ):
        """Return period bounds ready for a domain, or ``None`` if invalid."""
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
