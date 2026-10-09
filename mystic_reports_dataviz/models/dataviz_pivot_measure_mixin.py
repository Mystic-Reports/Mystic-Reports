from odoo import api, exceptions, fields, models


class DatavizPivotMeasureMixin(models.AbstractModel):
    """
    Mixin for pivot measure configuration.

    Provides standard fields and logic for defining measures in pivot tables.
    Concrete models must define:
    - widget_id (or equivalent container)
    """

    _name = "dataviz.pivot.measure.mixin"
    _description = "Data Visualization Pivot Measure Mixin"
    _order = "sequence, id"

    sequence = fields.Integer(
        default=10,
        help="Display order (lower numbers appear first)",
    )

    title = fields.Char(
        string="Column Title",
        help="Header for this measure's column. Leave empty to build one from "
        "the aggregation and the field.",
    )

    field_id = fields.Many2one(
        "ir.model.fields",
        help="Numeric field to aggregate (leave empty for record count)",
        ondelete="cascade",
    )

    aggregation = fields.Selection(
        [
            ("count", "Count"),
            ("sum", "Sum"),
            ("avg", "Average"),
            ("min", "Minimum"),
            ("max", "Maximum"),
        ],
        default="sum",
        required=True,
        help="How to aggregate values",
    )

    field_type = fields.Selection(
        related="field_id.ttype",
        string="Field Type",
        readonly=True,
    )

    format_as_time = fields.Boolean(
        string="Format as Time (HH:mm)",
        default=False,
        help="Display decimal hours as HH:mm format (e.g., 1.5 → 01:30)",
    )

    decimals = fields.Selection(
        [
            ("0", "0"),
            ("1", "1"),
            ("2", "2"),
            ("3", "3"),
        ],
        help="Digits after the decimal point. Leave empty to print whole "
        "numbers as such and anything else with two.",
    )

    blank_zero = fields.Boolean(
        string="Blank When Zero",
        help="Print nothing instead of 0: a listed group the data has nothing "
        "for and a real zero look the same. Totals are never blanked.",
    )

    show_values_as = fields.Selection(
        [
            ("absolute", "Absolute Value"),
            ("pct_col", "% of Column"),
            ("pct_row", "% of Row"),
            ("pct_total", "% of Total"),
            ("pct_parent", "% of Parent Group"),
        ],
        default="absolute",
        required=True,
        help="Display each value as a share of its column, of its row, of the "
        "whole table, or of the row group above it (within the same column) "
        "instead of the absolute aggregate",
    )

    @api.constrains("aggregation", "show_values_as")
    def _check_show_values_as(self):
        """Only additive aggregates can be expressed as a share of a total."""
        for record in self:
            if record.show_values_as == "absolute":
                continue
            if record.aggregation not in ("count", "sum"):
                raise exceptions.ValidationError(
                    self.env._(
                        "Percentages are only available for Count and Sum "
                        "measures; %(agg)s cannot be expressed as a share of "
                        "a total.",
                        agg=record.aggregation,
                    )
                )

    @api.constrains("aggregation", "field_id")
    def _check_measure_config(self):
        """Validate measure configuration"""
        for record in self:
            if record.aggregation == "count":
                continue
            if not record.field_id:
                raise exceptions.ValidationError(
                    self.env("%s aggregation requires a field", record.aggregation)
                )

    @api.onchange("aggregation")
    def _onchange_aggregation(self):
        """Clear field when switching to count"""
        if self.aggregation == "count":
            self.field_id = False
        if self.aggregation not in ("count", "sum"):
            self.show_values_as = "absolute"
