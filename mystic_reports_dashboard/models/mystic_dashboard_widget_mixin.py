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

    def _compute_dashboard_names(self):
        """Compute comma-separated list of dashboards using this widget.

        Finds all dashboards through dashboard.item references.
        """
        for record in self:
            items = self.env["mystic.dashboard.item"].search([
                ("item_model", "=", record._name),
                ("item_id", "=", record.id),
            ])
            if items:
                names = items.mapped("dashboard_id.name")
                record.dashboard_names = ", ".join(filter(None, names))
            else:
                record.dashboard_names = False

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

    def _generate_copy_name(self, base_name):
        """Generate unique copy name with (copy) or (copy N) suffix.

        Handles existing (copy N) suffixes by extracting base name.
        Searches globally for existing copies and increments counter.

        :param str base_name: Original widget name
        :return: Unique copy name
        :rtype: str
        """
        # Remove existing (copy N) suffix if present to get true base name
        match = re.match(r"^(.+?)\s*\(copy\s*\d*\)$", base_name, re.IGNORECASE)
        if match:
            base_name = match.group(1).strip()

        # Find all widgets with similar names globally
        similar_widgets = self.search([("name", "=like", f"{base_name}%")])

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
