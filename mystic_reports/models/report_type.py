from odoo import models, fields, _


class ReportType(models.Model):
    _name = 'mystic.report.type'

    name = fields.Char()
    description = fields.Text()
    layout = fields.Json()
