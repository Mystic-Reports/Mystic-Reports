"""Multi-source dashboard widget for combining data from multiple models."""

from odoo import api, fields, models

from .mystic_dashboard_widget import drop_blank_note


class MysticDashboardMultiWidget(models.Model):
    """Dashboard widget combining multiple model data sources.

    Supports bar and line charts with mixed types (e.g., bars + lines).
    Each data source can specify its own model, measure, and chart type.
    """

    _name = "mystic.dashboard.multi.widget"
    _inherit = [
        "mystic.dashboard.multi.widget.mixin",
        "mystic.dashboard.palette.mixin",
    ]
    _description = "Multi-Source Dashboard Widget"
    _order = "sequence, id"

    name = fields.Char(
        string="Widget Name",
        required=True,
        index=True,
    )

    sequence = fields.Integer(
        default=10,
    )

    active = fields.Boolean(
        default=True,
        index=True,
    )

    system = fields.Boolean(
        string="System Widget",
        default=False,
        help="System widgets cannot be edited or deleted",
    )

    note = fields.Html(
        help="Shown under the widget, on screen and on paper: what the data "
        "includes, where it comes from, how to read it.",
    )

    chart_type = fields.Selection(
        [
            ("bar", "Bar Chart"),
            ("line", "Line Chart"),
            ("mixed", "Mixed (Bar + Line)"),
        ],
        default="mixed",
        required=True,
        help="Primary chart type - use 'mixed' to combine bars and lines",
    )

    x_axis_interval = fields.Selection(
        [
            ("day", "Day"),
            ("week", "Week"),
            ("month", "Month"),
            ("quarter", "Quarter"),
            ("year", "Year"),
        ],
        string="Time Interval",
        required=True,
        default="month",
        help="Time granularity for X-axis grouping",
    )

    show_legend = fields.Boolean(
        default=True,
    )

    legend_position = fields.Selection(
        [
            ("top", "Top"),
            ("bottom", "Bottom"),
            ("left", "Left"),
            ("right", "Right"),
        ],
        default="top",
    )

    show_grid = fields.Boolean(
        default=True,
    )

    x_axis_label = fields.Char(
        string="X-Axis Label",
    )

    y_axis_label = fields.Char(
        string="Y-Axis Label",
    )

    data_source_ids = fields.One2many(
        "mystic.dashboard.multi.widget.data.source",
        "multi_widget_id",
        string="Data Sources",
        help="Configure multiple data sources from different models",
    )

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to auto-create dashboard item."""
        ctx_dashboard_id = self.env.context.get("default_dashboard_id")
        ctx_sequence = self.env.context.get("default_sequence", 10)

        for vals in vals_list:
            drop_blank_note(vals)
        records = super().create(vals_list)

        # Auto-create dashboard items when widget is created from dashboard
        if ctx_dashboard_id:
            for record in records:
                # Check if item already exists
                existing_item = self.env["mystic.dashboard.item"].search(
                    [
                        ("item_model", "=", self._name),
                        ("item_id", "=", record.id),
                    ],
                    limit=1,
                )
                if not existing_item:
                    self.env["mystic.dashboard.item"].create(
                        {
                            "dashboard_id": ctx_dashboard_id,
                            "item_model": self._name,
                            "item_id": record.id,
                            "sequence": ctx_sequence,
                            "size": "4",  # Full width for multi-source charts
                        }
                    )

        return records

    def write(self, vals):
        self.env["mystic.dashboard.item"]._check_widgets_editable(self)
        drop_blank_note(vals)
        return super().write(vals)

    def unlink(self):
        self.env["mystic.dashboard.item"]._check_widgets_editable(self)
        return super().unlink()

    def copy(self, default=None):
        """Override copy to ensure system flag is not propagated.

        When copied as part of dashboard copy, preserves original name.
        Otherwise follows default Odoo copy behavior (adds "(copy)" suffix).

        :param dict default: Optional default values
        :return: Copied widget
        :rtype: mystic.dashboard.multi.widget
        """
        if default is None:
            default = {}

        # Preserve original name when copying as part of dashboard copy
        if "name" not in default and self.env.context.get("from_dashboard_copy"):
            default["name"] = self.name

        # Ensure copied widget is not marked as system
        if "system" not in default:
            default["system"] = False

        # O2M copying handled by copy_data() in multi.widget.mixin
        return super().copy(default)
