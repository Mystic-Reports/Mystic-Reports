from odoo import fields, models


class MysticDashboardWidgetPivotMeasure(models.Model):
    """Pivot measure configuration for dashboard widgets."""

    _name = "mystic.dashboard.widget.pivot.measure"
    _description = "Dashboard Widget Pivot Measure"
    _inherit = ["dataviz.pivot.measure.mixin"]

    widget_id = fields.Many2one(
        "mystic.dashboard.widget",
        required=True,
        ondelete="cascade",
        index=True,
    )
    # The model the condition's domain editor offers fields of
    model_name = fields.Char(related="widget_id.model_name")
