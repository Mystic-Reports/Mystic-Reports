from odoo import api, fields, models


class MysticDashboard(models.Model):
    _name = "mystic.dashboard"
    _description = "Mystic Dashboard"
    _order = "sequence,name,id"

    name = fields.Char(required=True, index=True, translate=True)
    sequence = fields.Integer(default=10, index=True)
    active = fields.Boolean(default=True, index=True)

    group_ids = fields.Many2many(
        "res.groups",
        string="Allowed Groups",
        help="User groups allowed to access this dashboard",
    )

    widget_ids = fields.One2many(
        "mystic.dashboard.widget", "dashboard_id", string="Widgets"
    )
    widget_count = fields.Integer(
        compute="_compute_widget_count", string="Widget Count"
    )

    @api.depends("widget_ids")
    def _compute_widget_count(self):
        for dashboard in self:
            dashboard.widget_count = len(dashboard.widget_ids)

    def action_view_dashboard(self):
        """Open the dashboard visualization view"""
        self.ensure_one()
        return {
            "type": "ir.actions.client",
            "tag": "mystic_dashboard.dashboard_action",
            "context": {"active_id": self.id},
            "target": "current",
            "name": self.name,
        }
