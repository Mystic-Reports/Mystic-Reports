from odoo import api, fields, models


class MysticDashboardPeriodMixin(models.AbstractModel):
    """A widget's period on a dashboard: the dashboard's, which the context
    carries (`_dashboard_period_context` writes it, `_dashboard_period_config`
    reads it), unless the widget has its own; a Mystic period of its own
    counts from the dashboard's."""

    _name = "mystic.dashboard.period.mixin"
    _inherit = ["mystic.period.mixin"]
    _description = "Dashboard Period Mixin"

    override_dashboard_period = fields.Boolean(
        default=False,
        help="If enabled, widget uses its own period configuration "
        "instead of the dashboard's period.",
    )

    @api.model
    def _dashboard_period_context(self, period):
        """The context a dashboard's widgets read its period from.

        :param period: dict with ``period`` and optionally ``period_id``,
            ``filter_type``, ``custom_start``, ``custom_end``, as the client
            sends them; ``None`` without a dashboard period
        """
        context = {}
        if period and period.get("period"):
            context["dashboard_period"] = period["period"]
            context["dashboard_filter_type"] = period.get("filter_type") or "datetime"
            if period.get("period_id"):
                context["dashboard_period_id"] = int(period["period_id"])
            if period.get("custom_start"):
                context["dashboard_custom_start"] = fields.Datetime.from_string(
                    period["custom_start"]
                )
            if period.get("custom_end"):
                context["dashboard_custom_end"] = fields.Datetime.from_string(
                    period["custom_end"]
                )
        return context

    @api.model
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

    @api.model
    def _dashboard_period_bounds(self, config):
        """A dashboard period as half-open bounds in the user's timezone,
        or ``None`` without one.

        :param config: as `_dashboard_period_config` returns it
        """
        if not config:
            return None
        return self._period_local_bounds(
            config["period"],
            config["custom_start"],
            config["custom_end"],
            config["filter_type"],
            config["period_id"],
        )

    def _period_config(self):
        dashboard = self._dashboard_period_config()
        if dashboard and not self.override_dashboard_period:
            return dashboard
        return super()._period_config()

    def _period_anchor_bounds(self):
        return self._dashboard_period_bounds(self._dashboard_period_config())

    def _period_values(self):
        return {
            **super()._period_values(),
            "override_dashboard_period": self.override_dashboard_period,
        }
