from odoo import fields, models


class MysticDashboardWidgetPivotDimension(models.Model):
    """Concrete implementation of pivot dimension for dashboard widgets"""

    _name = "mystic.dashboard.widget.pivot.dimension"
    _inherit = ["dataviz.pivot.dimension.mixin"]
    _description = "Dashboard Widget Pivot Dimension"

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
