from datetime import datetime, timedelta

from odoo import api, exceptions, fields, models

from .period_bounds_mixin import PeriodBoundsMixin


class MysticPeriodMixin(PeriodBoundsMixin, models.AbstractModel):
    """A period of the record's own, or the dashboard's: which period its
    records are filtered by. Applying it to a date field is for the model
    that has one (`mystic.domain.builder.mixin`)."""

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
    override_dashboard_period = fields.Boolean(
        default=False,
        help="If enabled, widget uses its own period configuration "
        "instead of the dashboard's period.",
    )

    @api.constrains("period_type", "mystic_period_id")
    def _check_mystic_period(self):
        for record in self:
            if record.period_type == "mystic_period" and not record.mystic_period_id:
                raise exceptions.ValidationError(
                    self.env._("Choose the Mystic period to show.")
                )

    def _period_config(self, dashboard_period_config=None):
        """The period this widget's records are filtered by: the dashboard's,
        unless the widget has its own or there is none.

        :param dashboard_period_config: dict with keys period, period_id,
            custom_start, custom_end, filter_type ('date' or 'datetime')
        :return: a dict of the same keys; ``period_id`` is ``None`` for the
            widget's own period, whose Mystic period is ``mystic_period_id``
        """
        if dashboard_period_config and not self.override_dashboard_period:
            return {
                "period": dashboard_period_config.get("period"),
                "period_id": dashboard_period_config.get("period_id"),
                "custom_start": dashboard_period_config.get("custom_start"),
                "custom_end": dashboard_period_config.get("custom_end"),
                "filter_type": dashboard_period_config.get("filter_type", "datetime"),
            }
        return {
            "period": self.period_type,
            "period_id": None,
            "custom_start": self.custom_start_date,
            "custom_end": self.custom_end_date,
            # Widget-level always uses datetime
            "filter_type": "datetime",
        }

    def _period_bounds(self, dashboard_period_config=None):
        """The period this widget's records are filtered by, as half-open
        bounds in the user's timezone, or ``None`` without one.

        :param dashboard_period_config: as for `_period_config`; a Mystic
            period of the widget's own is anchored on it
        """
        config = self._period_config(dashboard_period_config)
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
            return self.mystic_period_id.get_bounds(
                self._dashboard_period_bounds(dashboard_period_config)
            )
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
