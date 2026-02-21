from odoo import api, fields, models

# SIDC Identity options (affiliation) - 2-digit codes per MIL-STD-2525D
SIDC_IDENTITY = [
    ("00", "Pending"),
    ("01", "Unknown"),
    ("02", "Assumed Friend"),
    ("03", "Friend"),
    ("04", "Neutral"),
    ("05", "Suspect/Joker"),
    ("06", "Hostile"),
]

# SIDC Symbol Set options (domain)
SIDC_SYMBOL_SET = [
    ("00", "Unspecified"),
    ("01", "Air"),
    ("05", "Air Missile"),
    ("10", "Land Unit"),
    ("15", "Land Equipment"),
    ("20", "Land Installation"),
    ("25", "Land Installation (Control)"),
    ("30", "Sea Surface"),
    ("35", "Sea Subsurface"),
    ("40", "Activities"),
]


class MysticMapIconMapping(models.Model):
    _name = "mystic.map.icon.mapping"
    _description = "Icon Mapping for Map Markers"
    _order = "sequence, name"

    config_id = fields.Many2one(
        "mystic.map.config",
        required=True,
        ondelete="cascade",
    )
    sequence = fields.Integer(default=10)

    name = fields.Char(string="Label")

    # Generic reference to any categorization model (res_model + res_id pattern)
    # This allows mapping icons to any model: target types, asset categories, etc.
    category_id = fields.Many2oneReference(
        string="Category",
        model_field="category_model",
        help="Record from the category model to map to this icon",
    )
    category_model = fields.Char(
        related="config_id.category_model",
        string="Category Model",
    )

    # Catalog lookup — pick from the SIDC reference catalog
    sidc_catalog_id = fields.Many2one(
        "mystic.map.sidc.catalog",
        string="SIDC Symbol",
        ondelete="set null",
        domain="[('child_ids', '=', False)]",
        help="Pick a symbol from the MIL-STD-2525D catalog. "
        "Fills identity, symbol set and entity automatically.",
    )

    # SIDC components (APP-6D / MIL-STD-2525D format - 20 chars)
    sidc = fields.Char(
        size=20,
        string="Full SIDC",
        compute="_compute_sidc",
        store=True,
    )

    # Editable SIDC parts
    sidc_identity = fields.Selection(
        SIDC_IDENTITY,
        string="Affiliation",
        help="Friend, Hostile, Neutral, etc.",
    )

    sidc_symbol_set = fields.Selection(
        SIDC_SYMBOL_SET,
        string="Symbol Set",
        help="Land, Air, Sea, etc.",
    )

    sidc_entity = fields.Char(
        size=6,
        string="Entity Code",
        help="6-digit entity identifier (entity + type + subtype)",
    )

    # Icon rendering options
    icon_size = fields.Integer(default=35)

    @api.onchange("sidc_catalog_id")
    def _onchange_sidc_catalog_id(self):
        cat = self.sidc_catalog_id
        if not cat or not cat.sidc or len(cat.sidc) != 20:
            return
        self.sidc_symbol_set = cat.sidc[4:6]
        self.sidc_entity = cat.sidc[10:16]
        if not self.name:
            self.name = cat.name

    @api.depends("sidc_identity", "sidc_symbol_set", "sidc_entity")
    def _compute_sidc(self):
        for rec in self:
            # Incomplete mappings (stubs) get no SIDC → generic circle on map
            if not rec.sidc_entity:
                rec.sidc = False
                continue

            # Build 20-character SIDC (MIL-STD-2525D format)
            # Format: VV II S SS H AA EEEEEE MM MM
            version = "10"  # 2525D
            identity = rec.sidc_identity or "00"
            symbol_set = rec.sidc_symbol_set or "00"
            entity = rec.sidc_entity.ljust(6, "0")[:6]

            rec.sidc = f"{version}{identity}{symbol_set}000{entity}0000"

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
            "sidc": self.sidc,
            "sidcIdentity": self.sidc_identity,
            "sidcSymbolSet": self.sidc_symbol_set,
            "sidcEntity": self.sidc_entity,
            "iconSize": self.icon_size,
        }
