from odoo import http
from odoo.http import request


class DatavizWidgetController(http.Controller):
    """
    Generic controller for data visualization widget data fetching.

    Supports any model that inherits from dataviz.widget.mixin
    """

    @http.route("/dataviz/load", type="json", auth="user")
    def load_layout_dashboard(self, dashboard_id, res_model):
        """Load dashboard with widgets"""
        dashboard = request.env[res_model].browse(dashboard_id)

        if not dashboard.exists():
            return {"error": "Dashboard not found"}

        return {
            "dashboard": dashboard.read(["name", "sequence"])[0],
            "widget_model": dashboard.widget_ids._name,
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

    @http.route("/dataviz/widget_data", type="json", auth="user")
    def widget_data(self, widget_model, widget_id):
        """
        Fetch data for a specific widget.

        Args:
            widget_model: Model name (e.g., 'mystic.dashboard.widget')
            widget_id: Widget record ID

        Returns:
            dict: Widget data formatted for frontend rendering
        """
        widget = request.env[widget_model].browse(widget_id)

        if not widget.exists():
            return {"error": "Widget not found"}

        try:
            return widget.get_widget_data()
        except Exception as e:
            return {"error": f"Failed to load widget data: {str(e)}"}
