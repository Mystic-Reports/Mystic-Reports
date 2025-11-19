"""Widget selector wizard for cloning existing widgets to dashboard."""

import logging

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

# Widget type display labels (for selection dropdown)
CHART_TYPE_LABELS = {
    "bar": "Bar Chart",
    "line": "Line Chart",
    "pie": "Pie Chart",
}

TABLE_MODE_LABELS = {
    "simple": "Table",
    "pivot": "Pivot Table",
}

TEXT_STYLE_LABELS = {
    "heading_1": "Heading 1",
    "heading_2": "Heading 2",
    "heading_3": "Heading 3",
    "paragraph": "Paragraph",
    "small": "Small Text",
}


class MysticDashboardWidgetSelector(models.TransientModel):
    """Wizard to select and clone existing widgets into a dashboard.

    Simple single-dropdown approach showing all user's widgets
    formatted as "Dashboard Name > Widget Name (Type)".

    This wizard provides:
    - Cross-dashboard widget cloning
    - User-scoped widget library (only shows current user's widgets)
    - Type-aware widget display (shows chart type, table mode, text style)
    - Configurable widget size on insertion
    """

    _name = "mystic.dashboard.widget.selector"
    _description = "Widget Selector Wizard"

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    dashboard_id = fields.Many2one(
        "mystic.dashboard",
        string="Target Dashboard",
        required=True,
        ondelete="cascade",
        help="Dashboard to add the widget to",
    )

    widget_selection = fields.Selection(
        selection="_selection_available_widgets",
        string="Select Widget",
        required=True,
        help="Choose a widget to clone into this dashboard",
    )

    size = fields.Selection(
        [
            ("1", "25%"),
            ("2", "50%"),
            ("3", "75%"),
            ("4", "100%"),
        ],
        string="Width",
        default="2",
        required=True,
        help="Width of the cloned widget in the dashboard",
    )

    # -------------------------------------------------------------------------
    # COMPUTED METHODS
    # -------------------------------------------------------------------------

    @api.model
    def _selection_available_widgets(self):
        """Return list of all user's widgets formatted as 'Dashboard > Widget'.

        Returns widgets from dashboards owned by current user.
        Format: [('model,id', 'Dashboard Name > Widget Name (Type)')]

        :return: Selection options with widget references
        :rtype: list of tuples
        """
        options = []

        # Get all dashboards owned by current user
        user_dashboards = self.env["mystic.dashboard"].search(
            [
                ("create_uid", "=", self.env.uid),
                ("active", "=", True),
            ]
        )

        if not user_dashboards:
            return []

        # Add data widgets (charts/tables)
        options.extend(self._get_data_widget_options(user_dashboards))

        # Add static widgets (text/page breaks)
        options.extend(self._get_static_widget_options(user_dashboards))

        return options

    # -------------------------------------------------------------------------
    # ACTION METHODS
    # -------------------------------------------------------------------------

    def action_add_selected_widget(self):
        """Clone the selected widget to the target dashboard.

        Creates a copy of the widget with all its configuration,
        and adds it to the target dashboard with the specified size.

        :return: Notification action with success/error message
        :rtype: dict
        :raises ValidationError: If widget selection is invalid
        """
        self.ensure_one()

        if not self.widget_selection:
            raise ValidationError(_("Please select a widget to add"))

        # Parse widget selection (format: "model,id")
        try:
            model_name, widget_id = self.widget_selection.split(",")
            widget_id = int(widget_id)
        except (ValueError, AttributeError):
            raise ValidationError(_("Invalid widget selection format")) from None

        # Get the source widget
        source_widget = self.env[model_name].browse(widget_id)
        if not source_widget.exists():
            raise ValidationError(_("Selected widget no longer exists"))

        # Clone the widget to the target dashboard
        new_widget = source_widget.copy(
            {
                "dashboard_id": self.dashboard_id.id,
                "sequence": self.dashboard_id.last_item_sequence + 10,
            }
        )

        # Update the dashboard item size if different from default
        if self.size:
            item = self.env["mystic.dashboard.item"].search(
                [
                    ("item_model", "=", model_name),
                    ("item_id", "=", new_widget.id),
                ],
                limit=1,
            )
            if item:
                item.write({"size": self.size})

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Widget Added"),
                "message": _("Widget '%s' has been cloned to dashboard '%s'")
                % (new_widget.name, self.dashboard_id.name),
                "type": "success",
                "sticky": False,
                "next": {"type": "ir.actions.act_window_close"},
            },
        }

    # -------------------------------------------------------------------------
    # HELPER METHODS
    # -------------------------------------------------------------------------

    def _get_data_widget_options(self, dashboards):
        """Get selection options for data widgets (charts/tables).

        :param recordset dashboards: Dashboard records to fetch widgets from
        :return: List of (value, label) tuples
        :rtype: list
        """
        options = []

        data_widgets = self.env["mystic.dashboard.widget"].search(
            [
                ("dashboard_id", "in", dashboards.ids),
                ("active", "=", True),
            ],
            order="dashboard_id, name",
        )

        for widget in data_widgets:
            # Determine widget type label for display
            if widget.widget_type == "chart":
                type_label = CHART_TYPE_LABELS.get(widget.chart_type, "Chart")
            elif widget.widget_type == "table":
                type_label = TABLE_MODE_LABELS.get(widget.table_mode, "Table")
            else:
                type_label = "Widget"

            # Format: "Dashboard Name > Widget Name (Type)"
            label = f"{widget.dashboard_id.name} > {widget.name} ({type_label})"
            value = f"mystic.dashboard.widget,{widget.id}"
            options.append((value, label))

        return options

    def _get_static_widget_options(self, dashboards):
        """Get selection options for static widgets (text/page breaks).

        :param recordset dashboards: Dashboard records to fetch widgets from
        :return: List of (value, label) tuples
        :rtype: list
        """
        options = []

        static_widgets = self.env["mystic.dashboard.static.widget"].search(
            [
                ("dashboard_id", "in", dashboards.ids),
                ("active", "=", True),
            ],
            order="dashboard_id, name",
        )

        for widget in static_widgets:
            # Determine widget type label for display
            if widget.static_type == "text":
                type_label = TEXT_STYLE_LABELS.get(widget.text_style, "Text")
            elif widget.static_type == "page_break":
                type_label = "Page Break"
            else:
                type_label = "Static Widget"

            # Format: "Dashboard Name > Widget Name (Type)"
            label = f"{widget.dashboard_id.name} > {widget.name} ({type_label})"
            value = f"mystic.dashboard.static.widget,{widget.id}"
            options.append((value, label))

        return options
