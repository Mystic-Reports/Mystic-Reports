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

    name = fields.Char(
        string="Label", compute="_compute_name", store=True, readonly=False
    )

    # Direct reference to target type
    target_type_id = fields.Many2one(
        "bbps.target.type",
        string="Target Type",
        ondelete="cascade",
        help="Map this target type to an icon",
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
        default="06",
        string="Affiliation",
        help="Friend, Hostile, Neutral, etc.",
    )

    sidc_symbol_set = fields.Selection(
        SIDC_SYMBOL_SET,
        default="15",
        string="Symbol Set",
        help="Land, Air, Sea, etc.",
    )

    sidc_entity = fields.Char(
        size=6,
        default="120200",
        string="Entity Code",
        help="6-digit entity identifier (entity + type + subtype)",
    )

    # Icon rendering options
    icon_size = fields.Integer(default=35)

    @api.depends("sidc_identity", "sidc_symbol_set", "sidc_entity")
    def _compute_sidc(self):
        for rec in self:
            # Build 20-character SIDC (MIL-STD-2525D format)
            # Format: VV II S SS H AA EEEEEE MM MM
            # VV=version(10), II=identity(2-digit), S=status, SS=symbolset,
            # H=hqtf, AA=amplifier, EEEEEE=entity, MM=mod1, MM=mod2
            version = "10"  # 2525D
            identity = rec.sidc_identity or "00"  # 2-digit identity
            symbol_set = rec.sidc_symbol_set or "00"
            status = "0"  # Present
            hq_tf = "0"
            amplifier = "00"
            entity = (rec.sidc_entity or "000000").ljust(6, "0")[:6]
            mod1 = "00"
            mod2 = "00"

            rec.sidc = (
                f"{version}{identity}{symbol_set}{status}"
                f"{hq_tf}{amplifier}{entity}{mod1}{mod2}"
            )

    @api.depends("target_type_id")
    def _compute_name(self):
        for rec in self:
            if not rec.name and rec.target_type_id:
                rec.name = rec.target_type_id.name

    def _to_dict(self):
        """Serialize for JavaScript."""
        return {
            "id": self.id,
            "name": self.name,
            "targetTypeId": self.target_type_id.id if self.target_type_id else None,
            "targetTypeName": self.target_type_id.name if self.target_type_id else None,
            "sidc": self.sidc,
            "sidcIdentity": self.sidc_identity,
            "sidcSymbolSet": self.sidc_symbol_set,
            "sidcEntity": self.sidc_entity,
            "iconSize": self.icon_size,
        }
