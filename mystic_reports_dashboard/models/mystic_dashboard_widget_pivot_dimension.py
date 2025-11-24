from odoo import fields, models


class MysticDashboardWidgetPivotDimension(models.Model):
    """Pivot dimension configuration for dashboard widgets."""

    _name = "mystic.dashboard.widget.pivot.dimension"
    _description = "Dashboard Widget Pivot Dimension"
    _inherit = ["dataviz.pivot.dimension.mixin"]

    widget_id = fields.Many2one(
        "mystic.dashboard.widget",
        string="Widget",
        required=True,
        ondelete="cascade",
        index=True,
    )
