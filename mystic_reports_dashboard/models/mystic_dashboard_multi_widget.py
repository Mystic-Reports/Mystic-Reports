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
        "mystic.dashboard.widget.mixin",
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

    title = fields.Char(
        help="Shown above the widget, its placeholders filled; empty, the "
        "name is shown. The name is what the widget is listed by.",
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
    show_empty_dates = fields.Boolean(
        default=True,
        help="Show the dates without records too, as zero: every interval of "
        "the dashboard period up to now, or, without one, from the first "
        "date found to the last.",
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
        copy=True,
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

        # Created from a dashboard, the widget gets its item there, full width
        if ctx_dashboard_id:
            self.env["mystic.dashboard.item"].create(
                [
                    {
                        "dashboard_id": ctx_dashboard_id,
                        "item_model": self._name,
                        "item_id": record.id,
                        "sequence": ctx_sequence,
                        "size": "4",
                    }
                    for record in records
                ]
            )

        return records

    def write(self, vals):
        drop_blank_note(vals)
        return super().write(vals)

    def copy(self, default=None):
        """Copy the widget; as part of a dashboard copy it keeps its name.

        :param dict default: Optional default values
        :return: Copied widget
        :rtype: mystic.dashboard.multi.widget
        """
        if default is None:
            default = {}

        # Preserve original name when copying as part of dashboard copy
        if "name" not in default and self.env.context.get("from_dashboard_copy"):
            default["name"] = self.name

        return super().copy(default)
