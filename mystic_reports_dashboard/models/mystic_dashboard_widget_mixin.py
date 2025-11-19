"""Common mixin for dashboard widget models."""

import re

from odoo import _, api, fields, models


class MysticDashboardWidgetMixin(models.AbstractModel):
    """Mixin providing common functionality for dashboard widgets.

    Provides shared fields and methods for both data widgets (charts/tables)
    and static widgets (text/page breaks).
    """

    _name = "mystic.dashboard.widget.mixin"
    _description = "Dashboard Widget Common Functionality"

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    dashboard_id = fields.Many2one(
        "mystic.dashboard",
        string="Dashboard",
        required=True,
        ondelete="cascade",
        index=True,
        help="Dashboard this widget belongs to",
    )

    active = fields.Boolean(
        default=True,
        index=True,
        help="Inactive widgets are archived and show placeholder in dashboard view",
    )

    dashboard_names = fields.Char(
        string="Used in Dashboards",
        compute="_compute_dashboard_names",
        store=False,
        help="Comma-separated list of dashboards using this widget",
    )

    # -------------------------------------------------------------------------
    # COMPUTED METHODS
    # -------------------------------------------------------------------------

    @api.depends("dashboard_id")
    def _compute_dashboard_names(self):
        """Compute comma-separated list of dashboards using this widget.

        Currently only shows the primary dashboard, but could be extended
        to track usage across multiple dashboards.
        """
        for record in self:
            record.dashboard_names = (
                record.dashboard_id.name if record.dashboard_id else False
            )

    # -------------------------------------------------------------------------
    # ACTION METHODS
    # -------------------------------------------------------------------------

    def action_duplicate_widget(self):
        """Action to duplicate widget in the same dashboard.

        Returns notification action for frontend display.

        :return: Client action dictionary
        :rtype: dict
        """
        self.ensure_one()
        new_widget = self.copy()

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Widget Copied"),
                "message": _("Widget '%s' has been created") % new_widget.name,
                "type": "success",
                "sticky": False,
                "next": {"type": "ir.actions.act_window_close"},
            },
        }

    # -------------------------------------------------------------------------
    # HELPER METHODS
    # -------------------------------------------------------------------------

    def _generate_copy_name(self, base_name, dashboard_id):
        """Generate unique copy name with (copy) or (copy N) suffix.

        Handles existing (copy N) suffixes by extracting base name.
        Searches for existing copies and increments counter.

        :param str base_name: Original widget name
        :param int dashboard_id: Dashboard ID for uniqueness check
        :return: Unique copy name
        :rtype: str
        """
        # Remove existing (copy N) suffix if present to get true base name
        match = re.match(r"^(.+?)\s*\(copy\s*\d*\)$", base_name, re.IGNORECASE)
        if match:
            base_name = match.group(1).strip()

        # Find all widgets with similar names in same dashboard
        similar_widgets = self.search(
            [
                ("dashboard_id", "=", dashboard_id),
                ("name", "=like", f"{base_name}%"),
            ]
        )

        # Extract copy numbers from existing widget names
        copy_numbers = []
        for widget in similar_widgets:
            if widget.name == f"{base_name} (copy)":
                copy_numbers.append(1)
            else:
                match = re.match(
                    rf"^{re.escape(base_name)}\s*\(copy\s+(\d+)\)$",
                    widget.name,
                    re.IGNORECASE,
                )
                if match:
                    copy_numbers.append(int(match.group(1)))

        # Generate new copy name with incremented number
        if not copy_numbers:
            return f"{base_name} (copy)"
        return f"{base_name} (copy {max(copy_numbers) + 1})"

    def _calculate_copy_sequence(self):
        """Calculate sequence number for widget copy.

        Places copy immediately after the original widget.

        :return: Sequence number for copy
        :rtype: int
        """
        return self.sequence + 1
