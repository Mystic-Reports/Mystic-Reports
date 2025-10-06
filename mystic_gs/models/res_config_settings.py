from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    mystic_gs_service_account_json = fields.Char(
        config_parameter="mystic_gs.service_account_json",
        string="Google Sheet Service Account JSON Key",
    )
