from odoo import fields, models


class DashboardWidgetTableField(models.Model):
    _name = "mystic.dashboard.widget.table.field"
    _description = "Dashboard Widget Table Field"
    _inherit = ["dataviz.widget.table.field.mixin"]

    widget_id = fields.Many2one(
        "mystic.dashboard.widget",
        required=True,
        ondelete="cascade",
        index=True,
    )
