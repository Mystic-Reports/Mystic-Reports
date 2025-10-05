from odoo import models, fields, _


class GridstackItemWizard(models.TransientModel):
    _name = 'gridstack.item.wizard'

    res_id = fields.Many2oneReference(model_field='res_model')
    res_model = fields.Char()
    gridstack_item_id = fields.Char()
    gridstack_type = fields.Selection([
        ('header', _('Header')),
        ('text', _('Text')),
        ('table', _('Table')),
        ('chart', _('Chart'))
    ])
    width = fields.Integer()
    height = fields.Integer()
    x_position = fields.Integer()
    y_position = fields.Integer()

    def action_confirm(self):
        pass


