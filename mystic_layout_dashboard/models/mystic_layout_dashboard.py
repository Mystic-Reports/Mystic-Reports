from odoo import api, fields, models


class MysticDashboard(models.Model):
    _name = "mystic.layout.dashboard"
    _description = "Mystic Dashboard"
    _order = "sequence,name,id"

    name = fields.Char(required=True, index=True, translate=True)
    sequence = fields.Integer(default=10, index=True)
    active = fields.Boolean(default=True, index=True)

    layout_id = fields.Many2one('mystic.layout', ondelete='cascade')
    layout = fields.Json(related='layout_id.layout')

    group_ids = fields.Many2many(
        "res.groups",
        string="Allowed Groups",
        help="User groups allowed to access this dashboard",
    )

    widget_ids = fields.One2many(related='layout_id.widget_ids', string="Widgets"
    )
    widget_count = fields.Integer(
        compute="_compute_widget_count", string="Widget Count"
    )

    @api.depends("widget_ids")
    def _compute_widget_count(self):
        for dashboard in self:
            dashboard.widget_count = len(dashboard.layout) if dashboard.layout else 0 #len(dashboard.widget_ids)

    def action_view_dashboard(self):
        """Open the dashboard visualization view"""
        self.ensure_one()
        return {
            "type": "ir.actions.client",
            "tag": "mystic_layout_dashboard.dashboard_action",
            "context": {"active_id": self.id},
            "target": "current",
            "name": self.name,
        }
