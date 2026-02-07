from odoo import api, fields, models


class MysticMapSidcCatalog(models.Model):
    _name = "mystic.map.sidc.catalog"
    _description = "MIL-STD-2525D SIDC Catalog"
    _parent_name = "parent_id"
    _parent_store = True
    _rec_name = "complete_name"
    _order = "sidc"

    name = fields.Char(required=True, index="trigram")
    name_ua = fields.Char(string="Name (UA)", index="trigram")
    complete_name = fields.Char(
        compute="_compute_complete_name",
        recursive=True,
        store=True,
    )
    sidc = fields.Char(string="SIDC", size=20, index=True)

    parent_id = fields.Many2one(
        "mystic.map.sidc.catalog",
        string="Parent",
        index=True,
        ondelete="cascade",
    )
    parent_path = fields.Char(index=True, unaccent=False)
    child_ids = fields.One2many(
        "mystic.map.sidc.catalog",
        "parent_id",
        string="Children",
    )

    symbol_set_code = fields.Char(string="Symbol Set", size=2)
    entity_code = fields.Char(string="Entity", size=6)
    geometry_type = fields.Selection(
        [
            ("point", "Point"),
            ("line", "Line"),
            ("polygon", "Polygon"),
        ],
        string="Geometry",
    )

    @api.depends("name", "parent_id.complete_name")
    def _compute_complete_name(self):
        for rec in self:
            if rec.parent_id:
                rec.complete_name = f"{rec.parent_id.complete_name} / {rec.name}"
            else:
                rec.complete_name = rec.name

    @api.model
    def name_search(self, name="", args=None, operator="ilike", limit=80):
        """Search by EN name, UA name, or SIDC code."""
        args = args or []
        if name:
            domain = [
                "|",
                "|",
                ("name", operator, name),
                ("name_ua", operator, name),
                ("sidc", operator, name),
            ]
            return self.search(domain + args, limit=limit).name_get()
        return super().name_search(name=name, args=args, operator=operator, limit=limit)
