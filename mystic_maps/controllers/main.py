import json

from odoo import http
from odoo.http import request


class MysticMapsController(http.Controller):
    @http.route(
        "/mystic_maps/save_config",
        type="json",
        auth="user",
        methods=["POST"],
    )
    def save_config(
        self, config_id, layers=None, default_center=None, default_zoom=None
    ):
        """Save sandbox configuration changes to the database.

        Args:
            config_id: Map configuration ID
            layers: List of layer dicts with {id, isVisible, opacity}
            default_center: [lon, lat] tuple
            default_zoom: Zoom level integer
        """
        config = request.env["mystic.map.config"].browse(config_id)
        if not config.exists():
            return {"error": "Configuration not found"}

        # Update default view settings
        vals = {}
        if default_center:
            vals["default_center_lon"] = default_center[0]
            vals["default_center_lat"] = default_center[1]
        if default_zoom is not None:
            vals["default_zoom"] = default_zoom
        if vals:
            config.write(vals)

        # Update layer visibility and opacity
        if layers:
            for layer_data in layers:
                layer_id = layer_data.get("id")
                if not layer_id or not isinstance(layer_id, int):
                    continue

                layer = request.env["mystic.map.config.layer"].browse(layer_id)
                if layer.exists() and layer.config_id.id == config_id:
                    layer_vals = {}
                    if "isVisible" in layer_data:
                        layer_vals["is_visible"] = layer_data["isVisible"]
                    if "opacity" in layer_data:
                        layer_vals["opacity"] = layer_data["opacity"]
                    if layer_vals:
                        layer.write(layer_vals)

        # Return updated config
        return {
            "success": True,
            "config": json.loads(config.config_json),
        }
