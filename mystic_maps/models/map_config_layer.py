import json

from odoo import api, fields, models

# Layer presets with their tile URLs
LAYER_PRESETS = {
    "osm": {
        "name": "OpenStreetMap",
        "type": "OSM",
        "url": None,
    },
    "osm_humanitarian": {
        "name": "OSM Humanitarian",
        "type": "XYZ",
        "url": "https://{a-c}.tile.openstreetmap.fr/hot/{z}/{x}/{y}.png",
    },
    "satellite_esri": {
        "name": "Satellite (ESRI)",
        "type": "XYZ",
        # flake8: noqa: B950
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    },
    "terrain_stamen": {
        "name": "Terrain (Stadia)",
        "type": "XYZ",
        "url": "https://tiles.stadiamaps.com/tiles/stamen_terrain/{z}/{x}/{y}.png",
    },
    "dark_cartodb": {
        "name": "Dark (CartoDB)",
        "type": "XYZ",
        "url": "https://{a-c}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}.png",
    },
    "labels_cartodb_light": {
        "name": "Labels (CartoDB Light)",
        "type": "XYZ",
        "url": "https://{a-c}.basemaps.cartocdn.com/light_only_labels/{z}/{x}/{y}.png",
    },
    "labels_cartodb_dark": {
        "name": "Labels (CartoDB Dark)",
        "type": "XYZ",
        "url": "https://{a-c}.basemaps.cartocdn.com/dark_only_labels/{z}/{x}/{y}.png",
    },
    "custom_wms": {
        "name": "Custom WMS",
        "type": "WMS",
        "url": None,
    },
    "custom_wmts": {
        "name": "Custom WMTS",
        "type": "WMTS",
        "url": None,
    },
}


class MysticMapConfigLayer(models.Model):
    _name = "mystic.map.config.layer"
    _description = "Map Layer Configuration"
    _order = "sequence"

    config_id = fields.Many2one(
        "mystic.map.config",
        required=True,
        ondelete="cascade",
    )
    sequence = fields.Integer(default=10)

    layer_type = fields.Selection(
        [
            ("osm", "OpenStreetMap"),
            ("osm_humanitarian", "OSM Humanitarian"),
            ("satellite_esri", "Satellite (ESRI)"),
            ("terrain_stamen", "Terrain (Stadia)"),
            ("dark_cartodb", "Dark (CartoDB)"),
            ("labels_cartodb_light", "Labels (CartoDB Light)"),
            ("labels_cartodb_dark", "Labels (CartoDB Dark)"),
            ("custom_wms", "Custom WMS"),
            ("custom_wmts", "Custom WMTS"),
        ],
        required=True,
        default="osm",
    )

    name = fields.Char(compute="_compute_name", store=True, readonly=False)

    # For custom layers
    url = fields.Char(string="Tile URL")
    layer_name = fields.Char(string="Layer Name (WMS/WMTS)")

    # WMTS specific
    matrix_set = fields.Char()
    format_suffix = fields.Char(default="png")
    projection = fields.Char(default="EPSG:3857")

    # WMS specific
    wms_params = fields.Text(help="JSON params for WMS", default="{}")

    # Display options
    is_base_layer = fields.Boolean(default=True)
    is_visible = fields.Boolean(default=False)
    opacity = fields.Float(default=1.0)

    @api.depends("layer_type")
    def _compute_name(self):
        for rec in self:
            if not rec.name:
                if rec.layer_type and rec.layer_type in LAYER_PRESETS:
                    rec.name = LAYER_PRESETS[rec.layer_type]["name"]
                else:
                    rec.name = "Custom Layer"

    def _to_dict(self):
        """Serialize layer for JavaScript."""
        preset = LAYER_PRESETS.get(self.layer_type, {})
        return {
            "id": self.id,
            "name": self.name,
            "layerType": self.layer_type,
            "sourceType": preset.get("type", "XYZ"),
            "url": self.url or preset.get("url"),
            "layerName": self.layer_name,
            "matrixSet": self.matrix_set,
            "formatSuffix": self.format_suffix,
            "projection": self.projection,
            "wmsParams": json.loads(self.wms_params or "{}"),
            "isBaseLayer": self.is_base_layer,
            "isVisible": self.is_visible,
            "opacity": self.opacity,
            "sequence": self.sequence,
        }
