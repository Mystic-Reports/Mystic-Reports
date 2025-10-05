from odoo import models, fields, _


class ReportType(models.Model):
    _name = 'mystic.report.type'

    name = fields.Char()
    description = fields.Text()
    layout_id = fields.Many2one('mystic.report.type.layout')
    layout = fields.Json(related='layout_id.layout')
