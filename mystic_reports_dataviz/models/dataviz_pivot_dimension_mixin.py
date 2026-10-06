from odoo import api, fields, models
from odoo.fields import Command

from ..tools.listed_groups import (
    GROUPS_POLICIES,
    GROUPS_POLICY_HELP,
    OTHERS_LABEL_HELP,
    check_groups_configuration,
)


class DatavizPivotDimensionMixin(models.AbstractModel):
    """
    Mixin for pivot dimension configuration.

    Provides standard fields and logic for defining dimensions in pivot tables.
    Concrete models must define:
    - widget_id (or equivalent container)
    - group_ids, a One2many to the concrete dimension group model, when the
      dimension is to list the groups it shows
    """

    _name = "dataviz.pivot.dimension.mixin"
    _description = "Data Visualization Pivot Dimension Mixin"
    _order = "sequence, id"

    sequence = fields.Integer(
        default=10,
        help="Order of dimensions (lower numbers appear first in hierarchy)",
    )

    title = fields.Char(
        string="Column Title",
        help="Header for this dimension's column. Leave empty to use the "
        "field name.",
    )

    field_id = fields.Many2one(
        "ir.model.fields",
        required=True,
        ondelete="cascade",
        index=True,
    )

    # For relational fields - custom display
    relation_model_id = fields.Many2one(
        "ir.model",
        string="Related Model",
        compute="_compute_relation_model",
        store=True,
        help="The model referenced by this field (for relational fields)",
    )

    display_field_id = fields.Many2one(
        "ir.model.fields",
        help="Custom field from related model to use as display name",
        ondelete="cascade",
    )

    # Date/datetime field detection and granularity
    field_type = fields.Selection(
        related="field_id.ttype",
        string="Field Type",
        readonly=True,
    )

    is_date_field = fields.Boolean(
        compute="_compute_is_date_field",
        store=True,
        help="True if the selected field is date or datetime type",
    )

    date_granularity = fields.Selection(
        [
            ("day", "Day"),
            ("week", "Week"),
            ("month", "Month"),
            ("quarter", "Quarter"),
            ("year", "Year"),
        ],
        help="Grouping interval for date/datetime fields. Leave empty for default.",
    )

    groups_policy = fields.Selection(
        GROUPS_POLICIES,
        string="Groups Shown",
        default="found",
        required=True,
        help=GROUPS_POLICY_HELP,
    )

    others_label = fields.Char(help=OTHERS_LABEL_HELP)

    @api.depends("field_id", "field_id.relation")
    def _compute_relation_model(self):
        """Compute the related model for relational fields"""
        for record in self:
            relation = (
                record.sudo().field_id.relation if record.sudo().field_id else None
            )
            if relation and relation.strip():
                relation_model = (
                    self.sudo()
                    .env["ir.model"]
                    .search([("model", "=", relation.strip())], limit=1)
                )
                record.relation_model_id = relation_model if relation_model else False
            else:
                record.relation_model_id = False

    @api.depends("field_id", "field_id.ttype")
    def _compute_is_date_field(self):
        """Detect if the selected field is a date/datetime field"""
        for record in self:
            field_type = record.sudo().field_id.ttype if record.field_id else False
            record.is_date_field = field_type in ("date", "datetime")

    @api.constrains("groups_policy", "field_id")
    def _check_groups_policy(self):
        for dimension in self:
            check_groups_configuration(
                self.env,
                dimension.sudo().field_id,
                dimension.groups_policy,
                dimension._groups(),
            )

    def _groups(self):
        """The listed groups; the concrete model defines ``group_ids``."""
        self.ensure_one()
        return self.sudo().group_ids if "group_ids" in self._fields else []

    @api.onchange("field_id")
    def _onchange_field_id(self):
        """Another field means other values: the display field, the date
        granularity and the listed groups all belong to the previous one."""
        self.display_field_id = False
        if not self.is_date_field:
            self.date_granularity = False
        self.groups_policy = "found"
        if "group_ids" in self._fields:
            self.group_ids = [Command.clear()]
