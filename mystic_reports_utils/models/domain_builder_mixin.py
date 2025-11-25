import logging

from odoo import api, fields, models
from odoo.osv import expression

from .period_calculator import PeriodCalculator

_logger = logging.getLogger(__name__)


class DomainBuilderMixin(models.AbstractModel):
    """Unified mixin for model selection and domain building

    Provides:
    - Model selection with custom domain configuration
    - Period-based filtering with date field selection
    - Complete domain building logic (period + custom)
    - Safe domain reset on model changes
    """

    _name = "mystic.domain.builder.mixin"
    _description = "Mystic Domain Builder Mixin"

    model_id = fields.Many2one(
        "ir.model",
        string="Model",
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
        "Available variables: time, datetime, user, env. "
        "Example: [('state', '=', 'done'), ('user_id', '=', user.id)]",
    )

    period_type = fields.Selection(
        [
            ("today", "Today"),
            ("yesterday", "Yesterday"),
            ("this_week", "This Week"),
            ("last_week", "Last Week"),
            ("last_2_weeks", "Last 2 Weeks"),
            ("this_month", "This Month"),
            ("last_month", "Last Month"),
            ("this_quarter", "This Quarter"),
            ("last_quarter", "Last Quarter"),
            ("this_year", "This Year"),
            ("fixed_start", "Fixed Start Date"),
            ("custom", "Custom Period"),
        ],
        string="Period Type",
        default="this_month",
        index=True,
    )
    fixed_start_date = fields.Date(string="Start Date")
    custom_start_date = fields.Datetime(string="Custom Start Date")
    custom_end_date = fields.Datetime(string="Custom End Date")
    date_field_id = fields.Many2one(
        "ir.model.fields",
        string="Date Field",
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
    override_dashboard_period = fields.Boolean(
        string="Override Dashboard Period",
        default=False,
        help="If enabled, widget uses its own period configuration "
        "instead of the dashboard's period.",
    )

    @api.model
    def _get_accessible_models_domain(self):
        """Return domain for models accessible by current user (excludes transient)"""
        allowed_model_names = self.env["ir.model.access"]._get_allowed_models("read")
        return [("transient", "=", False), ("model", "in", list(allowed_model_names))]

    def _build_period_domain(self, dashboard_period_config=None):
        """Build domain for period filtering.

        Args:
            dashboard_period_config: Dict with keys: period, custom_start, custom_end
                                    If provided and use_dashboard_period=True,
                                    uses dashboard period instead of widget's period_type.

        Returns:
            List: Domain for date filtering
        """
        self.ensure_one()
        if not self.date_field_id:
            return []

        # Determine which period config to use
        if dashboard_period_config and not self.override_dashboard_period:
            # Use dashboard period
            period_type = dashboard_period_config.get("period")
            custom_start = dashboard_period_config.get("custom_start")
            custom_end = dashboard_period_config.get("custom_end")
        else:
            # Use widget's own period configuration
            period_type = self.period_type
            custom_start = self.custom_start_date
            custom_end = self.custom_end_date

        # Handle fixed_start separately (from date to now)
        if period_type == "fixed_start" and self.fixed_start_date:
            from datetime import datetime

            start_datetime = datetime.combine(
                self.fixed_start_date, datetime.min.time()
            )
            return [
                (self.date_field_name, ">=", start_datetime),
                (self.date_field_name, "<=", fields.Datetime.now()),
            ]

        # Calculate dates using PeriodCalculator for standard periods
        dates = PeriodCalculator.get_period_dates(
            period_type, custom_start=custom_start, custom_end=custom_end
        )

        if dates:
            start_date, end_date = dates
            return [
                (self.date_field_name, ">=", start_date),
                (self.date_field_name, "<=", end_date),
            ]

        return []

    def _build_custom_domain(self):
        """Build custom domain by evaluating domain field with safe_eval"""
        from odoo.tools.safe_eval import datetime, safe_eval, time

        self.ensure_one()
        if not self.domain or self.domain.strip() == "[]":
            return []

        eval_context = {
            "datetime": datetime,
            "time": time,
            "user": self.env.user,
            "env": self.env,
        }
        try:
            return safe_eval(self.domain, eval_context)
        except Exception:
            _logger.error("Cannot eval domain: %s", self.domain, exc_info=True)
            return []

    def _build_domain(self):
        """Build complete domain from period filtering AND custom domain.

        Automatically extracts dashboard period config from context if available.
        """
        self.ensure_one()

        # Extract dashboard period config from context (unless widget overrides)
        dashboard_period_config = None
        if not self.override_dashboard_period:
            period = self.env.context.get("dashboard_period")
            if period:
                dashboard_period_config = {
                    "period": period,
                    "custom_start": self.env.context.get("dashboard_custom_start"),
                    "custom_end": self.env.context.get("dashboard_custom_end"),
                }

        period_domain = self._build_period_domain(dashboard_period_config)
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
