import logging

from odoo import api, exceptions, fields, models, _

_logger = logging.getLogger(__name__)


class MysticDashboardWidget(models.Model):
    _name = "mystic.layout.widget"
    _inherit = ['dataviz.widget.mixin']
    _description = "Dashboard Visualization Widget"
    _order = "layout_id,sequence,id"

    name = fields.Char(required=True, index=True)
    layout_id = fields.Many2one(
        "mystic.layout",
        string="Layout",
        required=True,
        ondelete="cascade",
        index=True,
    )

    res_id = fields.Many2oneReference(model_field='res_model')
    res_model = fields.Char()
    gridstack_item_id = fields.Char()

    table_field_ids = fields.One2many(
        "mystic.layout.widget.table.field",
        "widget_id",
        string="Table Columns",
        help="Fields to display as columns",
    )
    size = fields.Integer(compute='_compute_widget_size', store=True)
    offset = fields.Integer(compute='_compute_widget_size', store=True)
    row = fields.Integer(compute='_compute_widget_size', store=True)

    def get_widget(self, widget_id):
        for item in self.layout_id.layout:
            if item['id'] == widget_id:
                return item
        return False

    @api.depends('layout_id', 'layout_id.layout')
    def _compute_widget_size(self):
        for rec in self:
            widget = rec.get_widget(rec.gridstack_item_id)
            rec.size = widget['w'] if widget else 6
            rec.offset = widget['x'] if widget else 0
            rec.row = widget['y'] if widget else 1
