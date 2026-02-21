from odoo import fields, models


class GeoengineVectorLayer(models.Model):
    _inherit = "geoengine.vector.layer"

    map_config_id = fields.Many2one(
        "mystic.map.config",
        string="Map Configuration",
        help="When set, the geoengine renderer uses mystic_maps "
        "styling (icons, polygon styles) instead of default.",
    )
