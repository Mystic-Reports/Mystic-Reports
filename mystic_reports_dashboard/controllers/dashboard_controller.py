import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class MysticDashboardController(http.Controller):
    @http.route("/mystic_dashboard/load", type="json", auth="user")
    def load_dashboard(self, dashboard_id, layout_kind="screen"):
        """Load dashboard with widgets via dashboard items

        :param layout_kind: which layout to send, "screen" or "print"
        """
        dashboard = request.env["mystic.dashboard"].browse(dashboard_id)
        if not dashboard.exists():
            return {"error": "Dashboard not found"}
        return dashboard._view_data(layout_kind)

    @http.route("/mystic_dashboard/placeholders", type="json", auth="user")
    def placeholders(self, dashboard_id, period=None):
        """What the placeholders of a dashboard's text widgets and notes read
        for the dashboard period sent, as the widgets take it."""
        dashboard = request.env["mystic.dashboard"].browse(dashboard_id).exists()
        if not dashboard:
            return {"error": "Dashboard not found"}
        dashboard.check_access("read")
        context = request.env[
            "mystic.dashboard.period.mixin"
        ]._dashboard_period_context(period)
        return dashboard.with_context(**context)._placeholders()
