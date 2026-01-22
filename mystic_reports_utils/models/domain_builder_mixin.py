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
            ("last_from_period", "Last From Period"),
            ("last_from_days", "Last From Day"),
        ],
        string="Period Type",
        default="this_month",
        index=True,
    )
    fixed_start_date = fields.Date(string="Start Date")
    custom_start_date = fields.Datetime(string="Custom Start Date")
    custom_end_date = fields.Datetime(string="Custom End Date")
    ## TODO: add here two new fields + add custom or current prefix
    ## custom_relative_period
    custom_last_period = fields.Selection(
        [
            ("rel_7_days", "Last 7 Days"),
            ("rel_14_days", "Last 14 Days"),
            ("rel_30_days", "Last 30 Days"),
            ("rel_4_weeks", "Last 4 Weeks"),
            ("rel_8_weeks", "Last 8 Weeks"),
            ("rel_3_months", "Last 3 Months"),
            ("rel_6_months", "Last 6 Months"),
            ("rel_1_year", "Last Year"),
        ],
        string="Relative Period",
        default="rel_7_days",
        index=True,
    )

# TODO: delete this field from module DB
    #custom_last_from_days = fields.Integer(string="Last From Current Date")
    last_from_current_days = fields.Integer(string="Last From Current Date")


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
    has_period_type_mismatch = fields.Boolean(
        compute="_compute_period_type_mismatch",
        string="Period Type Mismatch",
        help="Indicates if dashboard filter type doesn't match widget's date field type",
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

    @api.model
    def _get_accessible_models_domain(self):
        """Return domain for models accessible by current user (excludes transient)"""
        allowed_model_names = self.env["ir.model.access"]._get_allowed_models("read")
        return [("transient", "=", False), ("model", "in", list(allowed_model_names))]
# TODO: check here how it works
    def _build_period_domain(self, dashboard_period_config=None):
        """Build domain for period filtering with graceful date/datetime mismatch handling.

        Args:
            dashboard_period_config: Dict with keys: period, custom_start, custom_end,
                                    filter_type ('date' or 'datetime')
                                    If provided and use_dashboard_period=True,
                                    uses dashboard period instead of widget's period_type.

        Returns:
            List: Domain for date filtering
        """

        print('call _build_period_domain 0________ here data is empty by some reason')
        print(dashboard_period_config)
        print('______________________________')

        self.ensure_one()
        if not self.sudo().date_field_id:
            return []

        # Determine which period config to use
        if dashboard_period_config and not self.override_dashboard_period:
            # Use dashboard period
            print('_____________not self.override_dashboard_period_________________')
            period_type = dashboard_period_config.get("period")
            custom_start = dashboard_period_config.get("custom_start")
            custom_end = dashboard_period_config.get("custom_end")
            filter_type = dashboard_period_config.get("filter_type", "datetime")
        else:
            # Use widget's own period configuration
            print('_____________yes self.override_dashboard_period_________________')

            period_type = self.period_type
            custom_start = self.custom_start_date
            custom_end = self.custom_end_date
            filter_type = "datetime"  # Widget-level always uses datetime
        ## TODO: check here to know with data is returning and validate ?
            print(f'_____________yes self.override_dashboard_period_________________: {self.override_dashboard_period}')

        if self.override_dashboard_period and (period_type == "last_from_period" or period_type == "last_from_days"):
            ## TODO: clean here + check here
            print('call _build_period_domain === last_from_period ')
            custom_last_period = self.custom_last_period
            last_from_current_days = self.last_from_current_days


            dates = PeriodCalculator.get_last_current_period_dates(
                custom_last_period=custom_last_period, last_from_current_days=last_from_current_days)
            ## TODO: duplicated code
            _logger.info("Period dates calculated successfully: %s", dates)

            if dates:
                start_date, end_date = dates
                # Handle date/datetime mismatch gracefully
                widget_field_type = self.sudo().date_field_id.ttype
                start_date, end_date = self._normalize_period_bounds(
                    start_date, end_date, filter_type, widget_field_type
                )
                return [
                    (self.date_field_name, ">=", start_date),
                    (self.date_field_name, "<=", end_date),
                ]
            return []
            ## ______________________________

        print('call _build_period_domain === fixed_start pre ')
        # Handle fixed_start separately (from date to now)
        if period_type == "fixed_start" and self.fixed_start_date:
            from datetime import datetime

            start_datetime = datetime.combine(
                self.fixed_start_date, datetime.min.time()
            )
            return [
                (self.sudo().date_field_name, ">=", start_datetime),
                (self.sudo().date_field_name, "<=", fields.Datetime.now()),
            ]

        # Calculate dates using PeriodCalculator for standard periods
        dates = PeriodCalculator.get_period_dates(
            period_type, custom_start=custom_start, custom_end=custom_end
        )

        if dates:
            start_date, end_date = dates
            # Handle date/datetime mismatch gracefully
            widget_field_type = self.sudo().date_field_id.ttype
            start_date, end_date = self._normalize_period_bounds(
                start_date, end_date, filter_type, widget_field_type
            )
            return [
                (self.date_field_name, ">=", start_date),
                (self.date_field_name, "<=", end_date),
            ]

        return []

    def _normalize_period_bounds(self, start, end, filter_type, field_type):
        """Normalize period bounds to handle date/datetime mismatches.

        Args:
            start: Start datetime
            end: End datetime
            filter_type: 'date' or 'datetime' (from dashboard config)
            field_type: 'date' or 'datetime' (widget's date field type)

        Returns:
            Tuple: (normalized_start, normalized_end)
        """
        from datetime import datetime

        # Case 1: Dashboard uses date filter, widget has datetime field
        # Expand to full day boundaries to be inclusive
        if filter_type == "date" and field_type == "datetime":
            if isinstance(start, datetime):
                start = start.replace(hour=0, minute=0, second=0, microsecond=0)
            if isinstance(end, datetime):
                end = end.replace(hour=23, minute=59, second=59, microsecond=999999)

        # Case 2: Dashboard uses datetime filter, widget has date field
        # Truncate to date only (Odoo will handle comparison)
        elif filter_type == "datetime" and field_type == "date":
            if isinstance(start, datetime):
                start = start.date()
            if isinstance(end, datetime):
                end = end.date()

        return start, end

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

        print("""
        
        _____ _build_domain _______ 01
        
        
        """)

        # Extract dashboard period config from context (unless widget overrides)
        dashboard_period_config = None
        if not self.override_dashboard_period:
            period = self.env.context.get("dashboard_period")
            if period:
                dashboard_period_config = {
                    "period": period,
                    "custom_start": self.env.context.get("dashboard_custom_start"),
                    "custom_end": self.env.context.get("dashboard_custom_end"),
                    "filter_type": self.env.context.get(
                        "dashboard_filter_type", "datetime"
                    ),
                }
        print(f"""
        
        _____ _build_domain _______ 02
        
        {dashboard_period_config}
        
        """)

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
