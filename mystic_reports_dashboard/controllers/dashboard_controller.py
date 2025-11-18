import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class MysticDashboardController(http.Controller):
    @http.route("/mystic_dashboard/load", type="json", auth="user")
    def load_dashboard(self, dashboard_id):
        """Load dashboard with widgets via dashboard items"""
        dashboard = request.env["mystic.dashboard"].browse(dashboard_id)

        if not dashboard.exists():
            return {"error": "Dashboard not found"}

        # Load dashboard items (unified polymorphic list)
        items = dashboard.item_ids.sorted("sequence")
        all_widgets = []

        for item in items:
            try:
                # Resolve the polymorphic reference
                if item.item_model == "mystic.dashboard.widget":
                    widget = request.env["mystic.dashboard.widget"].browse(item.item_id)
                    if widget.exists():
                        widget_data = widget.read(
                            [
                                "name",
                                "widget_type",
                                "chart_type",
                                "sequence",
                                "show_legend",
                                "legend_position",
                                "show_grid",
                                "show_stacked",
                                "x_axis_label",
                                "y_axis_label",
                            ]
                        )[0]
                        widget_data["_widget_model"] = "data"
                        widget_data["sequence"] = item.sequence  # Use item sequence
                        widget_data["size"] = item.size  # Use item size
                        all_widgets.append(widget_data)

                elif item.item_model == "mystic.dashboard.text.widget":
                    text_widget = request.env["mystic.dashboard.text.widget"].browse(
                        item.item_id
                    )
                    if text_widget.exists():
                        widget_data = text_widget.read(
                            [
                                "name",
                                "text_content",
                                "text_style",
                                "text_align",
                                "show_background",
                            ]
                        )[0]
                        widget_data["_widget_model"] = "text"
                        widget_data["widget_type"] = "text_line"
                        widget_data["sequence"] = item.sequence  # Use item sequence
                        widget_data["size"] = item.size  # Use item size
                        all_widgets.append(widget_data)

            except Exception as e:
                _logger.warning(
                    "Failed to load widget for item %s: %s", item.id, str(e)
                )
                continue

        return {
            "dashboard": dashboard.read(["name", "sequence"])[0],
            "widgets": all_widgets,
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
