from odoo import models, fields, _


class ReportTypeLayout(models.Model):
    _name = 'mystic.report.type.layout'

    name = fields.Char()
    description = fields.Text()
    layout = fields.Json()
