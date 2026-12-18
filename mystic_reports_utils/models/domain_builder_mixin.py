from odoo import api, fields, models
from odoo.osv import expression


class DomainBuilderMixin(models.AbstractModel):
    """A model's records as a widget groups them: those of its domain and
    filters (`mystic.domain.mixin`) in the period in force
    (`mystic.period.mixin`) on a date field, and the fields they can be
    grouped by and aggregated on.
    """

    _name = "mystic.domain.builder.mixin"
    _inherit = ["mystic.domain.mixin", "mystic.period.mixin"]
    _description = "Mystic Domain Builder Mixin"

    date_field_id = fields.Many2one(
        "ir.model.fields",
        domain="[('model_id', '=', model_id),"
        " ('ttype', 'in', ['date', 'datetime']), ('store', '=', True)]",
        ondelete="cascade",
    )
    date_field_name = fields.Char(
        related="date_field_id.name",
        string="Date Field Name",
        readonly=True,
        store=True,
    )
    # Helper sets of ``ir.model.fields`` usable as group-by / aggregate targets
    # for the selected model. Used as the domain source for field selectors so
    # the UI only offers fields that ``read_group()`` can actually handle
    # (stored fields, plus related/inherited fields that Odoo can inline into
    # SQL -- which for non-sudo access requires ``compute_sudo``).
    groupable_field_ids = fields.Many2many(
        "ir.model.fields",
        "mystic_domain_builder_groupable_field_rel",
        compute="_compute_selectable_field_ids",
        string="Groupable Fields",
    )
    aggregatable_field_ids = fields.Many2many(
        "ir.model.fields",
        "mystic_domain_builder_aggregatable_field_rel",
        compute="_compute_selectable_field_ids",
        string="Aggregatable Fields",
    )

    # Field types that can be aggregated as numeric measures.
    _AGGREGATABLE_TTYPES = ("integer", "float", "monetary")

    def _resolve_sql_leaf(self, model, field):
        """Follow related/inherited chains to the field Odoo renders to SQL.

        Returns ``(leaf_model, leaf_field)``, or ``(None, None)`` when the field
        cannot be inlined into SQL: a non-traversable related path, a non-stored
        related field without ``compute_sudo`` (mirrors Odoo's
        ``_traverse_related_sql`` guard), or a broken chain.
        """
        seen = 0
        while field.related and not field.store:
            if not (self.env.su or field.compute_sudo or field.inherited):
                return None, None
            comodel = model
            *path_fnames, last_fname = field.related.split(".")
            for path_fname in path_fnames:
                path_field = comodel._fields.get(path_fname)
                if path_field is None or path_field.type != "many2one":
                    return None, None
                comodel = self.env[path_field.comodel_name]
            leaf = comodel._fields.get(last_fname)
            if leaf is None:
                return None, None
            model, field = comodel, leaf
            seen += 1
            if seen > 10:  # guard against pathological related cycles
                return None, None
        return model, field

    def _field_is_groupable(self, model, field):
        """Whether ``field`` on ``model`` can be used in read_group()/order.

        Mirrors what ``_read_group_groupby`` / ``_field_to_sql`` accept: after
        following any related/inherited chain, the field must resolve to a
        stored column (scalar or many2one), or to a stored many2many -- the only
        x2many type read_group special-cases. One2many fields report
        ``store=True`` but have no ``column_type``, so they (and pure computed,
        non-related fields) are excluded.
        """
        __, leaf = self._resolve_sql_leaf(model, field)
        if leaf is None:
            return False
        if leaf.type == "many2many":
            return bool(leaf.store)
        return bool(leaf.store and leaf.column_type)

    @api.depends("model_id")
    def _compute_selectable_field_ids(self):
        IrModelFields = self.env["ir.model.fields"].sudo()
        for record in self:
            model_name = record.model_id.model
            if not model_name or model_name not in self.env:
                record.groupable_field_ids = IrModelFields
                record.aggregatable_field_ids = IrModelFields
                continue

            model = self.env[model_name]
            groupable_names = [
                name
                for name, field in model._fields.items()
                if record._field_is_groupable(model, field)
            ]
            aggregatable_names = [
                name
                for name in groupable_names
                if model._fields[name].type in self._AGGREGATABLE_TTYPES
            ]
            record.groupable_field_ids = IrModelFields.search(
                [("model", "=", model_name), ("name", "in", groupable_names)]
            )
            record.aggregatable_field_ids = IrModelFields.search(
                [("model", "=", model_name), ("name", "in", aggregatable_names)]
            )

    def _build_period_domain(self):
        """The domain keeping the records of the period in force
        (`_period_config`) on the date field, a date or a datetime one.

        Returns:
            List: Domain for date filtering
        """
        self.ensure_one()
        if not self.sudo().date_field_id:
            return []

        field_type = self.sudo().date_field_id.ttype
        config = self._period_config()
        if config["period"] == "custom" and config["filter_type"] == "datetime":
            # Moments are compared as picked, not through local time
            dates = self._get_normalized_period_bounds(
                config["period"],
                config["custom_start"],
                config["custom_end"],
                config["filter_type"],
                field_type,
            )
        else:
            bounds = self._period_bounds()
            dates = self._field_bounds(bounds, field_type) if bounds else None

        if dates:
            return self._dates_domain(*dates)

        return []

    def _period_domain(self, bounds):
        """The domain keeping the records of a period on the date field.

        :param bounds: the period, half-open, in the user's timezone
        """
        self.ensure_one()
        return self._dates_domain(
            *self._field_bounds(bounds, self.sudo().date_field_id.ttype)
        )

    def _dates_domain(self, start, end):
        """The domain keeping the records dated from ``start`` to ``end``,
        both included, as the date field compares them."""
        return [
            (self.date_field_name, ">=", start),
            (self.date_field_name, "<=", end),
        ]

    def _build_domain(self):
        """Build complete domain from period filtering AND custom domain."""
        self.ensure_one()
        period_domain = self._build_period_domain()
        custom_domain = self._build_custom_domain()
        return expression.AND([period_domain, custom_domain])
