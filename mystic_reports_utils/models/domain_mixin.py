"""The records of a model a record works on: a written domain and shared
filters."""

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


class MysticDomainMixin(models.AbstractModel):
    """The records of a model a record works on: those matching its domain
    and all its shared filters (`mystic.filter`). A filter in use is found
    on every model built on this mixin (`mystic.filter._get_users`)."""

    _name = "mystic.domain.mixin"
    _description = "Mystic Domain Mixin"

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

    @api.constrains("domain")
    def _check_domain(self):
        for record in self:
            try:
                eval_domain(record.env, record.domain)
            except Exception as error:
                raise exceptions.ValidationError(
                    self.env._("The domain cannot be evaluated: %(error)s", error=error)
                ) from error

    @api.model
    def _get_accessible_models_domain(self):
        """Return domain for models accessible by current user (excludes transient)"""
        allowed_model_names = self.env["ir.model.access"]._get_allowed_models("read")
        return [("transient", "=", False), ("model", "in", list(allowed_model_names))]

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

    @api.onchange("model_id")
    def _clear_domain_filter(self):
        """Reset domain to empty when model changes

        Override in inheriting models to also clear their model-dependent fields.
        Always call super() to ensure domain gets reset.
        """
        for record in self:
            record.domain = "[]"
            record.filter_ids = [Command.clear()]
