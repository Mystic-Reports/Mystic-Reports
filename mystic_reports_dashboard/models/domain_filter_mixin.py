from odoo import models


class DashboardDomainFilterMixin(models.AbstractModel):
    """Dashboard-specific domain filtering mixin

    Inherits domain building from domain.builder.mixin and provides
    dashboard-specific naming convention via _get_widget_domain().
    """

    _name = "dashboard.domain.filter.mixin"
    _inherit = "mystic.domain.builder.mixin"
    _description = "Dashboard Domain Filter Mixin"

    def _get_widget_domain(self):
        """Build complete domain for widget data

        Alias for _build_domain() with dashboard-specific naming.
        Override this method to add widget-specific domain logic.
        """
        return self._build_domain()
