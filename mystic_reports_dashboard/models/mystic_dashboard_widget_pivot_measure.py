from odoo import fields, models


class MysticDashboardWidgetPivotMeasure(models.Model):
    """Pivot measure configuration for dashboard widgets."""

    _name = "mystic.dashboard.widget.pivot.measure"
    _description = "Dashboard Widget Pivot Measure"
    _inherit = ["dataviz.pivot.measure.mixin"]

    widget_id = fields.Many2one(
        "mystic.dashboard.widget",
        string="Widget",
        required=True,
        ondelete="cascade",
        index=True,
    )
