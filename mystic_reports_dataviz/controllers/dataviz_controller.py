from odoo import http
from odoo.http import request


class DatavizWidgetController(http.Controller):
    """
    Generic controller for data visualization widget data fetching.

    Supports any model that inherits from dataviz.widget.mixin
    """

    @http.route("/dataviz/widget_data", type="jsonrpc", auth="user")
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
