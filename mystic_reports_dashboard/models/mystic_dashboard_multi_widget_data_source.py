"""Data source configuration for multi-model widgets."""

from odoo import api, fields, models

from ..tools.aggregates import AGGREGATIONS


class MysticDashboardMultiWidgetDataSource(models.Model):
    """Individual data source within a multi-widget.

    Each source defines:
    - Which model to query, and which of its records (`mystic.domain.mixin`)
    - Which date field to use for time-series
    - What to measure and how to aggregate
    - How to display (bar vs line, label, value axis)
    """

    _name = "mystic.dashboard.multi.widget.data.source"
    _inherit = ["mystic.domain.mixin"]
    _description = "Multi-Widget Data Source"
    _order = "sequence, id"

    multi_widget_id = fields.Many2one(
        "mystic.dashboard.multi.widget",
        required=True,
        ondelete="cascade",
        index=True,
    )

    sequence = fields.Integer(
        default=10,
        help="Display order in chart legend",
    )

    label = fields.Char(
        required=True,
        help="Display name in chart legend (e.g., 'Sales', 'Expenses')",
    )

    model_id = fields.Many2one(
        required=True,
        help="Source model to fetch data from",
    )

    date_field_id = fields.Many2one(
        "ir.model.fields",
        domain="[('model_id', '=', model_id), "
        "('ttype', 'in', ['date', 'datetime']), "
        "('store', '=', True)]",
        required=True,
        ondelete="cascade",
        help="Date/datetime field for time-series grouping",
    )

    # Measure configuration
    measure_field_id = fields.Many2one(
        "ir.model.fields",
        domain="[('model_id', '=', model_id), "
        "('store', '=', True), "
        "('ttype', 'in', ['integer', 'float', 'monetary'])]",
        ondelete="cascade",
        help="Field to aggregate (leave empty for count)",
    )

    aggregation = fields.Selection(
        AGGREGATIONS,
        default="count",
        required=True,
        help="How to calculate values",
    )

    # Display configuration
    chart_type = fields.Selection(
        [
            ("bar", "Bar"),
            ("line", "Line"),
        ],
        default="line",
        required=True,
        help="How to render this data source",
    )

    y_axis_position = fields.Selection(
        [
            ("left", "Left"),
            ("right", "Right"),
        ],
        string="Y-Axis Side",
        default="left",
        required=True,
        help="The side of the chart this source's value axis is on.",
    )

    y_axis_label = fields.Char(
        string="Y-Axis Label",
        help="The title of this source's value axis. Sources with the same "
        "side and label share one axis and its scale; a source with another "
        "label has an axis of its own, so figures of different sizes can each "
        "be read.",
    )

    empty_dates = fields.Selection(
        [
            ("zero", "Shown as zero"),
            ("gap", "Left out"),
        ],
        string="Dates Without Records",
        default="zero",
        required=True,
        help="What the source shows on a date of the chart it has no records "
        "for. Shown as zero: nothing happened then. Left out: the source has "
        "no figure for that date, as a weekly report on a chart by day; its "
        "line runs from one figure to the next.",
    )

    @api.depends("multi_widget_id.name", "label")
    def _compute_display_name(self):
        # Named where it is listed apart from its widget: as a filter's user
        for source in self:
            source.display_name = f"{source.multi_widget_id.name} / {source.label}"

    @api.onchange("model_id")
    def _onchange_model_id(self):
        """Clear field references when model changes."""
        self.date_field_id = False
        self.measure_field_id = False

    @api.onchange("aggregation")
    def _onchange_aggregation(self):
        """Clear measure field when switching to count."""
        if self.aggregation == "count":
            self.measure_field_id = False
