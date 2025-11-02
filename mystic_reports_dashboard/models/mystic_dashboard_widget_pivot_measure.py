from odoo import fields, models


class MysticDashboardWidgetPivotMeasure(models.Model):
    """Concrete implementation of pivot measure for dashboard widgets"""

    _name = "mystic.dashboard.widget.pivot.measure"
    _inherit = ["dataviz.pivot.measure.mixin"]
    _description = "Dashboard Widget Pivot Measure"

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
