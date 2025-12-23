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

    field_id = fields.Many2one(
        "ir.model.fields",
        string="Field",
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
        string="Aggregation",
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

    @api.constrains("aggregation", "field_id")
    def _check_measure_config(self):
        """Validate measure configuration"""
        for record in self:
            if record.aggregation == "count":
                continue
            if not record.field_id:
                raise exceptions.ValidationError(
                    f"{record.aggregation} aggregation requires a field"
                )

    @api.onchange("aggregation")
    def _onchange_aggregation(self):
        """Clear field when switching to count"""
        if self.aggregation == "count":
            self.field_id = False
