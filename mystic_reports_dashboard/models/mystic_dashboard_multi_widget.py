"""Multi-source dashboard widget for combining data from multiple models."""

from odoo import api, fields, models

MULTI_CHART_TYPE_DISPLAY = {
    "bar": "Multi-Bar Chart",
    "line": "Multi-Line Chart",
    "mixed": "Mixed Chart",
}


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
    _dashboard_data_key = "multi"
    _dashboard_view_fields = [
        "name",
        "title",
        "note",
        "chart_type",
        "show_legend",
        "legend_position",
        "show_grid",
        "x_axis_label",
        "y_axis_label",
    ]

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

    # Each source is drawn as its own type: the widget's is what they make
    # together, which names it, draws its sketch and sets the chart's axes
    chart_type = fields.Selection(
        [
            ("bar", "Bar Chart"),
            ("line", "Line Chart"),
            ("mixed", "Mixed (Bar + Line)"),
        ],
        compute="_compute_chart_type",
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

    @api.depends("data_source_ids.chart_type")
    def _compute_chart_type(self):
        for widget in self:
            types = set(widget.data_source_ids.mapped("chart_type"))
            if len(types) > 1:
                widget.chart_type = "mixed"
            else:
                widget.chart_type = types.pop() if types else False

    def _dashboard_view_data(self, palette):
        return {
            **super()._dashboard_view_data(palette),
            "palette": self._chart_palette(palette),
        }

    def _dashboard_placeholder_values(self, dashboard, now=None):
        """The period of its figures: its own, when it has one."""
        # Without, the period fields hold defaults that filter nothing
        if not self.override_dashboard_period:
            return super()._dashboard_placeholder_values(dashboard, now)
        return dashboard._placeholder_values(
            self._period_bounds(),
            self._period_name(self._period_config()),
            now,
        )

    def _dashboard_preview_data(self, dashboard):
        return {
            **super()._dashboard_preview_data(dashboard),
            "palette": self._chart_palette(dashboard._palette()),
        }

    def _dashboard_drilldown_action(self, target):
        """A source's point: ``source_id``, ``x_value`` (the period's key)
        and ``x_label``."""
        source = self.data_source_ids.filtered(
            lambda source: source.id == target["source_id"]
        )
        if source:
            self.env[source.model_name].check_access("read")
        return self.get_source_drilldown_action(
            target["source_id"], target["x_value"], target.get("x_label")
        )

    def _dashboard_type_label(self):
        return MULTI_CHART_TYPE_DISPLAY.get(self.chart_type, "Multi-Source Chart")

    def _dashboard_sketch_kind(self):
        return "line" if self.chart_type == "line" else "bar"
