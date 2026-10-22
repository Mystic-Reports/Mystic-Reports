from odoo import api, exceptions, fields, models
from odoo.osv import expression

from .domain_builder_mixin import eval_domain, filter_domain


class MysticFilter(models.Model):
    """A named domain of a model, defined once: every widget of that model
    naming it shows only the records matching it, and follows its changes."""

    _name = "mystic.filter"
    _description = "Mystic Filter"
    _order = "name, id"

    name = fields.Char(required=True)
    model_id = fields.Many2one(
        "ir.model",
        required=True,
        ondelete="cascade",
        domain=lambda self: self.env[
            "mystic.domain.builder.mixin"
        ]._get_accessible_models_domain(),
    )
    model_name = fields.Char(
        related="model_id.model",
        string="Model Technical Name",
        readonly=True,
        store=True,
    )
    domain = fields.Text(
        required=True,
        default="[]",
        help="The records to keep, as a Python expression. "
        "Available variables: time, datetime, uid (the current user).",
    )

    # A widget lists its filters by name, among those of its model alone
    _sql_constraints = [
        (
            "model_name_uniq",
            "UNIQUE (model_id, name)",
            "Another filter of this model already has this name.",
        ),
    ]

    @api.constrains("model_id", "domain")
    def _check_domain(self):
        for record in self:
            try:
                domain = eval_domain(record.env, record.domain)
                # Parsing against the model catches a field it does not have,
                # which would otherwise break every widget naming the filter
                record.env[record.sudo().model_id.model].sudo()._search(domain)
            except Exception as error:
                raise exceptions.ValidationError(
                    self.env._(
                        "The domain of the filter %(name)s cannot be used: %(error)s",
                        name=record.name,
                        error=error,
                    )
                ) from error

    @api.constrains("model_id")
    def _check_model_of_users(self):
        for record in self:
            for users in record._get_users():
                if users.filtered_domain([("model_id", "!=", record.model_id.id)]):
                    raise exceptions.ValidationError(
                        self.env._(
                            "The filter %(name)s is in use, by %(users)s: its "
                            "model cannot change.",
                            name=record.name,
                            users=", ".join(users.mapped("display_name")),
                        )
                    )

    @api.ondelete(at_uninstall=False)
    def _unlink_except_in_use(self):
        # Deleting would drop the filter from its users, which would then
        # silently show records it kept out
        for record in self:
            names = [
                name
                for users in record._get_users()
                for name in users.mapped("display_name")
            ]
            if names:
                raise exceptions.UserError(
                    self.env._(
                        "The filter %(name)s is in use, by %(users)s: remove it "
                        "from them before deleting it.",
                        name=record.name,
                        users=", ".join(sorted(names)),
                    )
                )

    def _get_users(self):
        """The records naming these filters, archived ones included: a
        recordset per model built on the domain builder."""
        users = []
        registry = self.env.registry
        for model_name in registry.descendants(
            ["mystic.domain.builder.mixin"], "_inherit"
        ):
            if registry[model_name]._abstract:
                continue
            found = (
                self.env[model_name]
                .sudo()
                .with_context(active_test=False)
                .search([("filter_ids", "in", self.ids)])
            )
            if found:
                users.append(found)
        return users

    def _domain(self):
        """What a record must match to pass all these filters."""
        return expression.AND(
            [filter_domain(self.env, record.domain) for record in self]
        )
