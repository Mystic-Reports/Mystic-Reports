"""Common mixin for dashboard widget models."""

from odoo import fields, models
from odoo.exceptions import UserError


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

    system = fields.Boolean(
        default=False,
        index=True,
        help="System widgets cannot be edited or deleted by users",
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
        Uses batch query to avoid N+1 pattern.
        """
        if not self:
            return

        # Single query for all items referencing these widgets
        items = self.env["mystic.dashboard.item"].search(
            [
                ("item_model", "=", self._name),
                ("item_id", "in", self.ids),
            ]
        )

        # Build mapping: widget_id -> list of dashboard names
        widget_dashboards = {}
        for item in items:
            if item.item_id not in widget_dashboards:
                widget_dashboards[item.item_id] = []
            if item.dashboard_id.name:
                widget_dashboards[item.item_id].append(item.dashboard_id.name)

        # Assign to records
        for record in self:
            names = widget_dashboards.get(record.id, [])
            record.dashboard_names = ", ".join(names) if names else False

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
                "title": self.env._("Widget Copied"),
                "message": self.env._("Widget '%s' has been created", new_widget.name),
                "type": "success",
                "sticky": False,
                "next": {"type": "ir.actions.act_window_close"},
            },
        }

    # -------------------------------------------------------------------------
    # HELPER METHODS
    # -------------------------------------------------------------------------

    def _generate_copy_name(self, base_name):
        """Generate copy name by appending 'copy' suffix.

        :param str base_name: Original widget name
        :return: Copy name with suffix
        :rtype: str
        """
        return f"{base_name} copy"

    # -------------------------------------------------------------------------
    # CRUD OVERRIDES
    # -------------------------------------------------------------------------

    def write(self, vals):
        """Prevent modification of system widgets"""
        self.env["mystic.dashboard.item"]._check_widgets_editable(self)
        for widget in self:
            if widget.system and not self.env.su:
                raise UserError(self.env._("System widgets cannot be modified."))
        return super().write(vals)

    def unlink(self):
        """Prevent deletion of system widgets"""
        self.env["mystic.dashboard.item"]._check_widgets_editable(self)
        for widget in self:
            if widget.system:
                # pylint: disable=no-raise-unlink
                raise UserError(self.env._("System widgets cannot be deleted."))
        return super().unlink()
