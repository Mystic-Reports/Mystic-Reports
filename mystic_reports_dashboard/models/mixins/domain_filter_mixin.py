from datetime import datetime, timedelta

from odoo import models
from odoo.osv import expression
from odoo.tools.safe_eval import safe_eval


class DashboardDomainFilterMixin(models.AbstractModel):
    """Mixin providing domain filtering and period calculation logic"""

    _name = "dashboard.domain.filter.mixin"
    _description = "Dashboard Domain Filter Mixin"
    _auto = False

    def _get_period_domain(self):
        """Build domain for period filtering"""
        self.ensure_one()
        if not self.date_field_id:
            return []

        now = datetime.now()
        period_map = {
            "day": timedelta(days=1),
            "week": timedelta(weeks=1),
            "month": timedelta(days=30),
            "year": timedelta(days=365),
        }

        if self.period_type in period_map:
            start_date = now - period_map[self.period_type]
            return [
                (self.date_field_name, ">=", start_date),
                (self.date_field_name, "<=", now),
            ]
        if self.period_type == "fixed_start" and self.fixed_start_date:
            return [
                (self.date_field_name, ">=", self.fixed_start_date),
                (self.date_field_name, "<=", now),
            ]
        return []

    def _get_custom_domain(self):
        """Evaluate and return custom domain filter"""
        self.ensure_one()
        if not self.domain or self.domain.strip() == "[]":
            return []

        eval_context = {
            "datetime": datetime,
            "user": self.env.user,
            "env": self.env,
        }

        try:
            return safe_eval(self.domain, eval_context)
        except Exception:
            return []

    def _get_widget_domain(self):
        """Build complete domain combining period and custom filters

        Override this method in inherited modules to add custom domain logic
        """
        self.ensure_one()
        period_domain = self._get_period_domain()
        custom_domain = self._get_custom_domain()
        return expression.AND([period_domain, custom_domain])
