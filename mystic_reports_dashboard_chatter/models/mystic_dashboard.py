from odoo import models


class MysticDashboard(models.Model):
    _name = "mystic.dashboard"
    _inherit = ["mystic.dashboard", "mail.thread"]
