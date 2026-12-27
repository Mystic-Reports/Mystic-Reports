from odoo import models


class MysticPeriod(models.Model):
    _name = "mystic.period"
    _inherit = ["mystic.period", "generic.tag.mixin"]
