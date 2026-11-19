import logging

from odoo import Command, api, exceptions, fields, models
from odoo.osv import expression
from odoo.tools.safe_eval import datetime as safe_datetime, safe_eval, time as safe_time

_logger = logging.getLogger(__name__)


def domain_eval_context(env):
    """What a stored domain may use: plain values only. A record would let
    the expression call methods, ``sudo()`` included, so the current user is
    there as ``uid``."""
    return {"datetime": safe_datetime, "time": safe_time, "uid": env.uid}


def eval_domain(env, domain):
    """A stored domain as a list; raises when it cannot be evaluated."""
    if not (domain or "").strip():
        return []
    result = safe_eval(domain, domain_eval_context(env))
    if not isinstance(result, list):
        raise ValueError(f"{domain!r} is not a list")
    return result


def filter_domain(env, domain):
    """A stored domain as a filter. One that cannot be evaluated selects
    nothing: a filter that fails must not show everything."""
    try:
        return eval_domain(env, domain)
    except Exception:
        _logger.error("Cannot eval domain: %s", domain, exc_info=True)
        return expression.FALSE_DOMAIN


class DomainBuilderMixin(models.AbstractModel):
    """Unified mixin for model selection and domain building

    Provides:
    - Model selection with custom domain configuration
    - Period-based filtering on a date field, the period being the one of
      `mystic.period.mixin`
    - Complete domain building logic (period + custom)
    - Safe domain reset on model changes
    """

    _name = "mystic.domain.builder.mixin"
    _inherit = ["mystic.period.mixin"]
    _description = "Mystic Domain Builder Mixin"

    model_id = fields.Many2one(
        "ir.model",
        domain=lambda self: self._get_accessible_models_domain(),
        ondelete="cascade",
    )
    model_name = fields.Char(
        related="model_id.model",
        string="Model Technical Name",
        readonly=True,
        store=True,
    )
    domain = fields.Text(
        string="Custom Domain",
        default="[]",
        help="Optional domain filter as Python expression. "
        "Available variables: time, datetime, uid (the current user). "
        "Example: [('state', '=', 'done'), ('user_id', '=', uid)]",
    )
    # No relation table named: each model built on the mixin gets its own
    filter_ids = fields.Many2many(
        "mystic.filter",
        string="Filters",
        domain="[('model_id', '=', model_id)]",
        help="Shared filters: records must match the domain and all of them.",
    )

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
    has_period_type_mismatch = fields.Boolean(
        compute="_compute_period_type_mismatch",
        string="Period Type Mismatch",
        help="Indicates if dashboard filter type doesn't match widget's date field type",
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

    @api.constrains("model_id", "filter_ids")
    def _check_filter_model(self):
        for record in self:
            others = record.sudo().filter_ids.filtered_domain(
                [("model_id", "!=", record.sudo().model_id.id)]
            )
            if others:
                raise exceptions.ValidationError(
                    self.env._(
                        "The filters %(filters)s are not for the model of %(name)s.",
                        filters=", ".join(others.mapped("name")),
                        name=record.display_name,
                    )
                )

    @api.depends("date_field_id", "date_field_id.ttype")
    def _compute_period_type_mismatch(self):
        """Compute if dashboard filter type doesn't match widget's date field type."""
        dashboard_filter_type = self.env.context.get(
            "dashboard_filter_type", "datetime"
        )

        for record in self:
            if not record.sudo().date_field_id or record.override_dashboard_period:
                record.has_period_type_mismatch = False
                continue

            widget_field_type = record.sudo().date_field_id.ttype

            # Mismatch when types don't align
            record.has_period_type_mismatch = (
                dashboard_filter_type == "datetime" and widget_field_type == "date"
            ) or (dashboard_filter_type == "date" and widget_field_type == "datetime")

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

    @api.model
    def _get_accessible_models_domain(self):
        """Return domain for models accessible by current user (excludes transient)"""
        allowed_model_names = self.env["ir.model.access"]._get_allowed_models("read")
        return [("transient", "=", False), ("model", "in", list(allowed_model_names))]

    def _build_period_domain(self, dashboard_period_config=None):
        """Build domain for period filtering with graceful date/datetime mismatch handling.

        Args:
            dashboard_period_config: Dict with keys: period, custom_start, custom_end,
                                    filter_type ('date' or 'datetime').
                                    Used as the period unless the widget overrides it;
                                    a Mystic period of the widget's own is still
                                    anchored on it.

        Returns:
            List: Domain for date filtering
        """
        self.ensure_one()
        if not self.sudo().date_field_id:
            return []

        field_type = self.sudo().date_field_id.ttype
        config = self._period_config(dashboard_period_config)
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
            bounds = self._period_bounds(dashboard_period_config)
            dates = self._field_bounds(bounds, field_type) if bounds else None

        if dates:
            start_date, end_date = dates
            return [
                (self.date_field_name, ">=", start_date),
                (self.date_field_name, "<=", end_date),
            ]

        return []

    @api.constrains("domain")
    def _check_domain(self):
        for record in self:
            try:
                eval_domain(record.env, record.domain)
            except Exception as error:
                raise exceptions.ValidationError(
                    self.env._("The domain cannot be evaluated: %(error)s", error=error)
                ) from error

    def _build_custom_domain(self):
        """The domain AND all the filters."""
        self.ensure_one()
        domain = filter_domain(self.env, self.domain)
        # Sudo: readers need no access to filters; ``uid`` is still the reader
        filters = self.sudo().filter_ids
        if not filters:
            # Kept as written: actions receive it unchanged
            return domain
        return expression.AND([domain, filters._domain()])

    def _build_domain(self):
        """Build complete domain from period filtering AND custom domain.

        The dashboard period is read from the context. A widget overriding it
        still gets it: a Mystic period is anchored on it.
        """
        self.ensure_one()
        period_domain = self._build_period_domain(self._dashboard_period_config())
        custom_domain = self._build_custom_domain()
        return expression.AND([period_domain, custom_domain])

    @api.onchange("model_id")
    def _clear_domain_filter(self):
        """Reset domain to empty when model changes

        Override in inheriting models to also clear their model-dependent fields.
        Always call super() to ensure domain gets reset.
        """
        for record in self:
            record.domain = "[]"
            record.filter_ids = [Command.clear()]
