import json

from odoo import api, fields, models


class MysticMapConfig(models.Model):
    _name = "mystic.map.config"
    _description = "Map Configuration"
    _order = "sequence, name"

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    # Computed display title: "Layer + N icons"
    display_title = fields.Char(
        compute="_compute_display_title",
        string="Display Title",
    )

    # Layer configurations
    layer_config_ids = fields.One2many(
        "mystic.map.config.layer",
        "config_id",
        string="Layer Configurations",
    )

    # Icon mappings
    icon_mapping_ids = fields.One2many(
        "mystic.map.icon.mapping",
        "config_id",
        string="Icon Mappings",
    )

    # Polygon styles
    polygon_style_ids = fields.One2many(
        "mystic.map.polygon.style",
        "config_id",
        string="Polygon Styles",
    )

    # Configurable category model for icon mappings
    category_model_id = fields.Many2one(
        "ir.model",
        string="Category Model",
        domain=[("transient", "=", False)],
        help="Model to use for categorizing map markers "
        "(e.g., target types, asset categories). "
        "The model should have 'name' and 'active' fields.",
    )
    category_model = fields.Char(
        related="category_model_id.model",
        string="Category Model Name",
    )

    @api.depends(
        "layer_config_ids.is_visible", "layer_config_ids.name", "icon_mapping_ids"
    )
    def _compute_display_title(self):
        for rec in self:
            # Get active (visible) layer name
            active_layer = rec.layer_config_ids.filtered(
                lambda layer: layer.is_visible
            )[:1]
            layer_name = active_layer.name if active_layer else "No layer"

            # Count icons
            icon_count = len(rec.icon_mapping_ids)
            icon_text = (
                f"{icon_count} icon{'s' if icon_count != 1 else ''}"
                if icon_count
                else "default icons"
            )

            rec.display_title = f"{layer_name} · {icon_text}"

    # Default view settings
    default_center_lon = fields.Float(default=35.0, string="Default Longitude")
    default_center_lat = fields.Float(default=49.0, string="Default Latitude")
    default_zoom = fields.Integer(default=6, string="Default Zoom Level")

    # Serialized config for JS
    config_json = fields.Text(
        compute="_compute_config_json",
        string="Configuration JSON",
    )

    @api.depends(
        "name",
        "display_title",
        "layer_config_ids",
        "icon_mapping_ids",
        "polygon_style_ids",
        "default_center_lon",
        "default_center_lat",
        "default_zoom",
        "category_model",
    )
    def _compute_config_json(self):
        for rec in self:
            rec.config_json = json.dumps(rec._serialize_config())

    def _serialize_config(self):
        """Serialize full configuration for JavaScript consumption."""
        return {
            "id": self.id,
            "name": self.name,
            "displayTitle": self.display_title,
            "layers": [layer._to_dict() for layer in self.layer_config_ids],
            "iconMappings": [m._to_dict() for m in self.icon_mapping_ids],
            "polygonStyles": [s._to_dict() for s in self.polygon_style_ids],
            "useDefaultIcons": not self.icon_mapping_ids,
            "defaultCenter": [self.default_center_lon, self.default_center_lat],
            "defaultZoom": self.default_zoom,
            "categoryModel": self.category_model,
            "categoryModelName": self.category_model_id.name
            if self.category_model_id
            else False,
        }

    def action_open_sandbox(self):
        """Open the map sandbox for this configuration."""
        self.ensure_one()
        return {
            "type": "ir.actions.client",
            "tag": "mystic_maps.sandbox_action",
            "name": f"Map Sandbox: {self.name}",
            "params": {"config_id": self.id},
            "target": "current",
        }

    def action_open_populate_wizard(self):
        """Open the populate icon mappings wizard for this config."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "mystic.map.populate.icon.wizard",
            "view_mode": "form",
            "views": [(False, "form")],
            "target": "new",
            "context": {
                "default_config_id": self.id,
                "default_category_model_id": self.category_model_id.id
                if self.category_model_id
                else False,
            },
        }

    def action_populate_icon_mappings(self):
        """Create icon mapping stubs for all category model records.

        Reads all active records from the configured category model
        and creates an icon_mapping line for each one that doesn't
        already have a mapping in this config.
        """
        self.ensure_one()
        if not self.category_model_id:
            return
        model_name = self.category_model
        CategoryModel = self.env[model_name]

        # Collect already-mapped category IDs
        existing_ids = {m.category_id for m in self.icon_mapping_ids if m.category_id}

        # Read all active records (fall back to all if no 'active' field)
        domain = []
        if "active" in CategoryModel._fields:
            domain = [("active", "=", True)]
        records = CategoryModel.search(domain, order="sequence, id")

        vals_list = []
        for rec in records:
            if rec.id not in existing_ids:
                vals_list.append(
                    {
                        "config_id": self.id,
                        "category_id": rec.id,
                        "name": rec.display_name,
                        "sequence": getattr(rec, "sequence", 10),
                    }
                )
        if vals_list:
            self.env["mystic.map.icon.mapping"].create(vals_list)
