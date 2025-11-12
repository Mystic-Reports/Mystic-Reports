from odoo import api, exceptions, fields, models


class MysticDashboardWidgetPivotMeasure(models.Model):
    """Pivot measure configuration for dashboard widgets"""

    _name = "mystic.dashboard.widget.pivot.measure"
    _description = "Dashboard Widget Pivot Measure"
    _order = "sequence, id"

    widget_id = fields.Many2one(
        "mystic.dashboard.widget",
        string="Widget",
        required=True,
        ondelete="cascade",
        index=True,
    )

    model_id = fields.Many2one(
        "ir.model",
        related="widget_id.model_id",
        string="Model",
        store=True,
    )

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
