from odoo import api, fields, models

from ..tools.listed_groups import (
    GROUP_SET_HELP,
    GROUPS_POLICIES,
    GROUPS_POLICY_HELP,
    OTHERS_LABEL_HELP,
    check_groups_configuration,
)


class MysticDashboardWidgetPivotDimension(models.Model):
    """A row dimension of a pivot table: the field its rows are grouped by, a
    date's interval, how its groups are labelled and which of them are
    shown."""

    _name = "mystic.dashboard.widget.pivot.dimension"
    _description = "Dashboard Widget Pivot Dimension"
    _order = "sequence, id"

    widget_id = fields.Many2one(
        "mystic.dashboard.widget",
        required=True,
        ondelete="cascade",
        index=True,
    )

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

    group_set_id = fields.Many2one(
        "dataviz.group.set",
        ondelete="restrict",
        help=GROUP_SET_HELP,
    )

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

    @api.constrains("groups_policy", "field_id", "group_set_id")
    def _check_groups_policy(self):
        for dimension in self:
            check_groups_configuration(
                self.env,
                dimension.sudo().field_id,
                dimension.groups_policy,
                dimension.group_set_id,
            )

    @api.onchange("field_id")
    def _onchange_field_id(self):
        """Another field means other values: the display field, the date
        granularity and the group set all belong to the previous one."""
        self.display_field_id = False
        if not self.is_date_field:
            self.date_granularity = False
        self.groups_policy = "found"
        self.group_set_id = False
