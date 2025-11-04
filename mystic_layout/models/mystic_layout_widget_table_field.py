from odoo import fields, models


class DashboardWidgetTableField(models.Model):
    _name = "mystic.layout.widget.table.field"
    _inherit = ['dataviz.widget.table.field.mixin']
    _description = "Layout Widget Table Field"
    _order = "sequence, id"

    widget_id = fields.Many2one(
        "mystic.layout.widget",
        string="Widget",
        required=True,
        ondelete="cascade",
        index=True,
    )
