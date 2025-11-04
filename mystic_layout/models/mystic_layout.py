from odoo import models, fields, _


class ReportTypeLayout(models.Model):
    _name = 'mystic.layout'

    name = fields.Char()
    description = fields.Text()
    layout = fields.Json()
    widget_ids = fields.One2many(
        "mystic.layout.widget", "layout_id", string="Widgets"
    )
