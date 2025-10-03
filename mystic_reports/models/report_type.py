from odoo import fields, models


class ReportType(models.Model):
    _name = "mystic.report.type.layout"

    name = fields.Char()
    description = fields.Text()
    layout = fields.Json()
