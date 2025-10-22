from odoo import fields, models


class DashboardWidgetTableField(models.Model):
    _name = "mystic.dashboard.widget.table.field"
    _description = "Dashboard Widget Table Field"
    _order = "sequence, id"

    widget_id = fields.Many2one(
        "mystic.dashboard.widget",
        string="Widget",
        required=True,
        ondelete="cascade",
        index=True,
    )
    field_id = fields.Many2one(
        "ir.model.fields",
        string="Field",
        required=True,
        ondelete="cascade",
    )
    sequence = fields.Integer(string="Sequence", default=10, index=True)
