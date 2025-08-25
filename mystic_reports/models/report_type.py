from odoo import models, fields, _


class ReportType(models.Model):
    _name = 'mystic.report.type'

    name = fields.Char()
    description = fields.Text()
    layout = fields.Json()

    def action_view_layout(self):
        # raise UserWarning(self.layout)
        return {
            'type': 'ir.actions.client',
            'tag': 'owl.report_layout_action',
            'target': 'current',
        }

    def get_layout(self):
        return self.layout

    def save_layout(self, layout):
        self.layout = layout
        return self.layout


