"""Data source configuration for multi-model widgets."""

import logging

from odoo import api, fields, models
from odoo.osv import expression
from odoo.tools.safe_eval import safe_eval

from odoo.addons.mystic_reports_utils.models.domain_builder_mixin import (
    domain_eval_context,
)

_logger = logging.getLogger(__name__)


class MysticDashboardMultiWidgetDataSource(models.Model):
    """Individual data source within a multi-widget.

    Each source defines:
    - Which model to query
    - Which date field to use for time-series
    - What to measure and how to aggregate
    - How to display (bar vs line, label)
    """

    _name = "mystic.dashboard.multi.widget.data.source"
    _description = "Multi-Widget Data Source"
    _order = "sequence, id"

    multi_widget_id = fields.Many2one(
        "mystic.dashboard.multi.widget",
        required=True,
        ondelete="cascade",
        index=True,
    )

    sequence = fields.Integer(
        default=10,
        help="Display order in chart legend",
    )

    label = fields.Char(
        required=True,
        help="Display name in chart legend (e.g., 'Sales', 'Expenses')",
    )

    # Model configuration
    model_id = fields.Many2one(
        "ir.model",
        required=True,
        ondelete="cascade",
        help="Source model to fetch data from",
    )

    model_name = fields.Char(
        related="model_id.model",
        store=True,
        readonly=True,
    )

    date_field_id = fields.Many2one(
        "ir.model.fields",
        domain="[('model_id', '=', model_id), "
        "('ttype', 'in', ['date', 'datetime']), "
        "('store', '=', True)]",
        required=True,
        ondelete="cascade",
        help="Date/datetime field for time-series grouping",
    )

    # Measure configuration
    measure_field_id = fields.Many2one(
        "ir.model.fields",
        domain="[('model_id', '=', model_id), "
        "('store', '=', True), "
        "('ttype', 'in', ['integer', 'float', 'monetary'])]",
        ondelete="cascade",
        help="Field to aggregate (leave empty for count)",
    )

    aggregation = fields.Selection(
        [
            ("count", "Count"),
            ("sum", "Sum"),
            ("avg", "Average"),
            ("max", "Maximum"),
            ("min", "Minimum"),
        ],
        default="count",
        required=True,
        help="How to calculate values",
    )

    # Display configuration
    chart_type = fields.Selection(
        [
            ("bar", "Bar"),
            ("line", "Line"),
        ],
        default="line",
        required=True,
        help="How to render this data source",
    )

    # Domain filtering
    domain = fields.Char(
        default="[]",
        help="Optional filter (e.g., [('state', '=', 'done')])",
    )

    def _custom_domain(self):
        """The filter as a domain, evaluated as a widget's own. One that
        cannot be evaluated selects nothing: a filter that fails must not
        show everything."""
        self.ensure_one()
        if not (self.domain or "").strip():
            return []
        try:
            return safe_eval(self.domain, domain_eval_context(self.env))
        except Exception:
            _logger.error("Cannot eval domain: %s", self.domain, exc_info=True)
            return expression.FALSE_DOMAIN

    @api.onchange("model_id")
    def _onchange_model_id(self):
        """Clear field references when model changes."""
        self.date_field_id = False
        self.measure_field_id = False

    @api.onchange("aggregation")
    def _onchange_aggregation(self):
        """Clear measure field when switching to count."""
        if self.aggregation == "count":
            self.measure_field_id = False
