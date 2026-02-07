from odoo import fields, models

STROKE_DASH = [
    ("solid", "Solid"),
    ("dashed", "Dashed"),
    ("dotted", "Dotted"),
]


class MysticMapPolygonStyle(models.Model):
    _name = "mystic.map.polygon.style"
    _description = "Polygon Style for Map Areas"
    _order = "sequence, name"

    config_id = fields.Many2one(
        "mystic.map.config",
        required=True,
        ondelete="cascade",
    )
    sequence = fields.Integer(default=10)
    name = fields.Char(string="Label")

    # Generic reference to any categorization model
    category_id = fields.Many2oneReference(
        string="Category",
        model_field="category_model",
        help="Record from the category model to map to this style",
    )
    category_model = fields.Char(
        related="config_id.category_model",
        string="Category Model",
    )

    # Fill
    fill_color = fields.Char(default="#3388ff", string="Fill Color")
    fill_opacity = fields.Float(default=0.3, string="Fill Opacity")

    # Stroke
    stroke_color = fields.Char(default="#333333", string="Stroke Color")
    stroke_width = fields.Float(default=2, string="Stroke Width")
    stroke_dash = fields.Selection(
        STROKE_DASH,
        default="solid",
        string="Stroke Style",
    )

    # Optional NATO icon overlay at polygon centroid
    icon_mapping_id = fields.Many2one(
        "mystic.map.icon.mapping",
        string="Icon Overlay",
        domain="[('config_id', '=', config_id)]",
        help="Optional military icon displayed at polygon centroid",
    )

    def _get_category_name(self):
        """Get the name of the linked category record."""
        self.ensure_one()
        if not self.category_id or not self.category_model:
            return None
        try:
            record = self.env[self.category_model].browse(self.category_id)
            if record.exists():
                return record.name
        except (KeyError, AttributeError):
            pass
        return None

    def _to_dict(self):
        """Serialize for JavaScript."""
        category_name = self._get_category_name()
        return {
            "id": self.id,
            "name": self.name or category_name,
            "categoryId": self.category_id,
            "categoryName": category_name,
            "fillColor": self.fill_color,
            "fillOpacity": self.fill_opacity,
            "strokeColor": self.stroke_color,
            "strokeWidth": self.stroke_width,
            "strokeDash": self.stroke_dash,
            "iconMappingId": self.icon_mapping_id.id if self.icon_mapping_id else None,
            "iconMappingSidc": self.icon_mapping_id.sidc
            if self.icon_mapping_id
            else None,
        }
