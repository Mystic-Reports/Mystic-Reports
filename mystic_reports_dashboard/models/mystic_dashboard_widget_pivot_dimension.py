from odoo import api, fields, models


class MysticDashboardWidgetPivotDimension(models.Model):
    """Pivot dimension configuration for dashboard widgets"""

    _name = "mystic.dashboard.widget.pivot.dimension"
    _description = "Dashboard Widget Pivot Dimension"
    _order = "sequence, id"

    widget_id = fields.Many2one(
        "mystic.dashboard.widget",
        string="Widget",
        required=True,
        ondelete="cascade",
        index=True,
    )

    model_id = fields.Many2one(
        "ir.model",
        related="widget_id.model_id",
        string="Model",
        store=True,
    )

    sequence = fields.Integer(
        default=10,
        help="Order of dimensions (lower numbers appear first in hierarchy)",
    )

    field_id = fields.Many2one(
        "ir.model.fields",
        string="Field",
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
        string="Display Field",
        help="Custom field from related model to use as display name",
        ondelete="cascade",
    )

    # Date-specific configuration
    date_interval = fields.Selection(
        [
            ("day", "Day"),
            ("week", "Week"),
            ("month", "Month"),
            ("quarter", "Quarter"),
            ("year", "Year"),
        ],
        string="Date Interval",
        help="Grouping interval for date/datetime fields",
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

    @api.onchange("field_id")
    def _onchange_field_id(self):
        """Clear display field when main field changes"""
        self.display_field_id = False
