from odoo import fields, models

from .mystic_dashboard_palette import DEFAULT_PALETTE_PARAM


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    mystic_dashboard_palette_id = fields.Many2one(
        "mystic.dashboard.palette",
        string="Default Chart Palette",
        config_parameter=DEFAULT_PALETTE_PARAM,
        help="The palette of the charts of every dashboard that names none. "
        "Empty: the built-in palette.",
    )
