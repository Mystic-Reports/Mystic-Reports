import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class MysticDashboardController(http.Controller):
    @http.route("/mystic_dashboard/load", type="json", auth="user")
    def load_dashboard(self, dashboard_id):
        """Load dashboard with widgets"""
        dashboard = request.env["mystic.dashboard"].browse(dashboard_id)

        if not dashboard.exists():
            return {"error": "Dashboard not found"}

        return {
            "dashboard": dashboard.read(["name", "sequence"])[0],
            "widgets": dashboard.widget_ids.sorted("sequence").read(
                [
                    "name",
                    "widget_type",
                    "chart_type",
                    "size",
                    "sequence",
                    "show_legend",
                    "legend_position",
                    "show_grid",
                    "show_stacked",
                    "x_axis_label",
                    "y_axis_label",
                ]
            ),
        }

    @http.route("/mystic_dashboard/widget_data", type="json", auth="user")
    def widget_data(self, widget_id):
        """Fetch data for specific widget"""
        widget = request.env["mystic.dashboard.widget"].browse(widget_id)

        if not widget.exists():
            return {"error": "Widget not found"}

        try:
            return widget.get_widget_data()
        except Exception as e:
            _logger.error("Failed to load widget data", exc_info=True)
            return {"error": f"Failed to load widget data: {str(e)}"}
