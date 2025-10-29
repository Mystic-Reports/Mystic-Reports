from odoo import http
from odoo.http import request


class MysticLayoutDashboardController(http.Controller):
    @http.route("/mystic_layout/load", type="json", auth="user")
    def load_layout_dashboard(self, dashboard_id, res_model):
        """Load dashboard with widgets"""
        dashboard = request.env[res_model].browse(dashboard_id)

        if not dashboard.exists():
            return {"error": "Dashboard not found"}

        return {
            "dashboard": dashboard.read(["name", "sequence"])[0],
            "widgets": dashboard.widget_ids.filtered(
                lambda x: x.layout_id == dashboard.layout_id and x.res_id == dashboard_id and res_model == res_model
            ).sorted("sequence").read(
                [
                    "name",
                    "layout_id",
                    "res_id",
                    "res_model",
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

    @http.route("/mystic_layout/widget_data", type="json", auth="user")
    def widget_data(self, widget_id):
        """Fetch data for specific widget"""
        widget = request.env["mystic.layout.widget"].browse(widget_id)

        if not widget.exists():
            return {"error": "Widget not found"}

        try:
            return widget.get_widget_data()
        except Exception as e:
            return {"error": f"Failed to load widget data: {str(e)}"}
