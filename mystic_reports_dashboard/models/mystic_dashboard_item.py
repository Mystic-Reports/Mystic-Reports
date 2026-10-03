"""Dashboard item polymorphic wrapper for unified widget management."""

import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .mystic_dashboard import FEATURE_FLAGS
from .mystic_dashboard_layout import LAYOUT_COLUMNS

_logger = logging.getLogger(__name__)

# Widget type display mappings
TEXT_STYLE_DISPLAY = {
    "heading_1": "Heading 1",
    "heading_2": "Heading 2",
    "heading_3": "Heading 3",
    "paragraph": "Paragraph",
    "small": "Small Text",
}

CHART_TYPE_DISPLAY = {
    "bar": "Bar Chart",
    "line": "Line Chart",
    "pie": "Pie Chart",
}

MULTI_CHART_TYPE_DISPLAY = {
    "bar": "Multi-Bar Chart",
    "line": "Multi-Line Chart",
    "mixed": "Mixed Chart",
}

TABLE_MODE_DISPLAY = {
    "simple": "Table",
    "pivot": "Pivot Table",
}


class MysticDashboardItem(models.Model):
    """Polymorphic wrapper for dashboard widgets.

    Uses Odoo's Reference field pattern to create a unified list
    that can contain both data widgets (charts/tables) and static widgets (text/page breaks).
    Similar to how mail.activity works with different document types.

    This wrapper allows:
    - Unified dashboard item ordering regardless of widget type
    - Consistent layout control (size/width) for all widget types
    - Polymorphic actions (open, clone) that work across widget types

    Note: Items are auto-created by widget create() hooks, no manual creation needed.
    """

    _name = "mystic.dashboard.item"
    _description = "Dashboard Item (Polymorphic Widget Container)"
    _order = "dashboard_id,sequence,id"

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    dashboard_id = fields.Many2one(
        "mystic.dashboard",
        required=True,
        ondelete="cascade",
        index=True,
        help="Dashboard this item belongs to",
    )

    sequence = fields.Integer(
        default=10,
        index=True,
        help="Order in which items appear on the dashboard",
    )

    active = fields.Boolean(
        default=True,
        index=True,
        help="Inactive items are hidden from dashboard view",
    )

    item_model = fields.Selection(
        [
            ("mystic.dashboard.widget", "Data Widget (Chart/Table)"),
            ("mystic.dashboard.multi.widget", "Multi-Source Widget"),
            ("mystic.dashboard.static.widget", "Static Widget (Text/Page Break)"),
        ],
        string="Item Type",
        required=True,
        help="Type of widget this item references",
    )

    item_id = fields.Many2oneReference(
        string="Widget",
        model_field="item_model",
        required=True,
        ondelete="cascade",
        help="Reference to the actual widget record",
    )

    item_ref = fields.Reference(
        string="Widget Reference",
        selection="_selection_item_models",
        compute="_compute_item_ref",
        store=False,
        help="Computed reference field for easy access",
    )

    item_name = fields.Char(
        string="Name",
        compute="_compute_item_details",
        store=False,
        help="Name from the referenced widget",
    )

    item_type_display = fields.Char(
        string="Type",
        compute="_compute_item_details",
        store=False,
        help="Display type (Chart, Table, Heading, etc.)",
    )

    item_is_system = fields.Boolean(
        string="Widget is System",
        compute="_compute_item_details",
        store=False,
        help="Whether the referenced widget is a system widget",
    )

    size = fields.Selection(
        [
            ("1", "25%"),
            ("2", "50%"),
            ("3", "75%"),
            ("4", "100%"),
        ],
        string="Width",
        default="2",
        required=True,
        help="Width of the widget in the dashboard grid",
    )

    placement_ids = fields.One2many(
        "mystic.dashboard.layout.placement",
        "item_id",
        string="Placements",
    )

    placed_in = fields.Char(
        string="Layouts",
        compute="_compute_placed_in",
        help="Layouts this widget is placed in. A dashboard with a layout "
        "shows only the widgets that layout places.",
    )

    is_placed = fields.Boolean(compute="_compute_placed_in")

    # -------------------------------------------------------------------------
    # COMPUTED METHODS
    # -------------------------------------------------------------------------

    @api.depends("placement_ids.layout_id.kind")
    def _compute_placed_in(self):
        kinds = dict(self.env["mystic.dashboard.layout"]._fields["kind"].selection)
        for item in self:
            layout_kinds = item.placement_ids.layout_id.mapped("kind")
            item.is_placed = bool(layout_kinds)
            item.placed_in = ", ".join(
                kinds.get(kind, kind) for kind in sorted(set(layout_kinds))
            )

    @api.model
    def _check_widgets_editable(self, widgets):
        """Raise unless the current user may edit these widgets.

        A widget on a dashboard is edited by whoever may edit that dashboard
        (any of them, when it is on several); one on no dashboard by whoever
        created it, or a manager.
        """
        if self.env.su:
            return
        items = self.sudo().search(
            [("item_model", "=", widgets._name), ("item_id", "in", widgets.ids)]
        )
        dashboards_of = {}
        for item in items:
            dashboards_of.setdefault(item.item_id, self.env["mystic.dashboard"])
            dashboards_of[item.item_id] |= item.dashboard_id
        user = self.env.user
        manager = user.has_group(
            "mystic_reports_dashboard.group_mystic_dashboard_manager"
        )
        for widget in widgets:
            dashboards = dashboards_of.get(widget.id)
            # can_edit is computed for this user; sudo only lifts the read
            # rules on dashboards the user cannot see
            allowed = (
                any(dashboard.sudo().can_edit for dashboard in dashboards)
                if dashboards
                else manager or widget.create_uid == user
            )
            if not allowed:
                raise AccessError(
                    self.env._(
                        "You are not allowed to change the widget %s.", widget.name
                    )
                )

    def layout_hints(self):
        """What the dashboard view needs to place this item on a grid: its
        sizes, and the layouts it is already placed in."""
        self.ensure_one()
        min_w, min_h = self.min_layout_size()
        return {
            "item_id": self.id,
            "min_w": min_w,
            "min_h": min_h,
            "default_w": self.default_layout_width(),
            "default_h": self.default_layout_height(),
            "placed_in": sorted(set(self.placement_ids.layout_id.mapped("kind"))),
        }

    def min_layout_size(self):
        """Smallest placement, as (width, height) in cells, that stays readable."""
        self.ensure_one()
        widget = self.item_ref
        if self.item_model == "mystic.dashboard.static.widget" and widget:
            if widget.static_type == "page_break":
                return (LAYOUT_COLUMNS, 1)
            return (2, 1)
        return (4, 4)

    def default_layout_width(self):
        """Cells a freshly placed widget takes, from its flow width."""
        self.ensure_one()
        return max(int(self.size or "2") * 3, self.min_layout_size()[0])

    def default_layout_height(self):
        """Cells a freshly placed widget takes vertically, guessed from its type."""
        self.ensure_one()
        widget = self.item_ref
        if self.item_model == "mystic.dashboard.static.widget" and widget:
            height = 1 if widget.static_type == "page_break" else 2
        elif self.item_model == "mystic.dashboard.widget" and widget:
            height = 6 if widget.widget_type == "table" else 4
        else:
            height = 4
        return max(height, self.min_layout_size()[1])

    @api.model
    def _selection_item_models(self):
        """Return available models for Reference field.

        :return: List of (model, label) tuples
        :rtype: list
        """
        return [
            ("mystic.dashboard.widget", "Data Widget"),
            ("mystic.dashboard.multi.widget", "Multi-Source Widget"),
            ("mystic.dashboard.static.widget", "Static Widget"),
        ]

    @api.depends("item_model", "item_id")
    def _compute_item_ref(self):
        """Compute reference field from model and ID.

        Builds the standard Reference field format: "model,id"
        """
        for item in self:
            if item.item_model and item.item_id:
                item.item_ref = f"{item.item_model},{item.item_id}"
            else:
                item.item_ref = False

    @api.depends("item_model", "item_id")
    def _compute_item_details(self):
        """Fetch name and type display from referenced widget.

        Handles missing/deleted widgets gracefully with fallback values.
        Uses module-level type mappings for consistent display labels.
        """
        for item in self:
            if not item.item_model or not item.item_id:
                item.item_name = False
                item.item_type_display = False
                item.item_is_system = False
                continue

            try:
                widget = self.env[item.item_model].browse(item.item_id)
                if not widget.exists():
                    item.item_name = self.env._("Deleted Widget")
                    item.item_type_display = "N/A"
                    item.item_is_system = False
                    continue

                item.item_name = widget.name
                item.item_type_display = item._get_widget_type_display(widget)
                item.item_is_system = widget.system

            except Exception as e:
                _logger.warning(
                    "Failed to load widget details for item %s: %s", item.id, e
                )
                item.item_name = self.env._("Error Loading Widget")
                item.item_type_display = "Error"
                item.item_is_system = False

    # -------------------------------------------------------------------------
    # CRUD OVERRIDES
    # -------------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to support widget creation from context.

        If context contains 'create_widget_type', creates a new widget
        and links it to the item.
        """
        widget_type = self.env.context.get("create_widget_type")

        for vals in vals_list:
            if widget_type and not vals.get("item_id"):
                # Create new widget based on type
                if widget_type == "data":
                    widget = self.env["mystic.dashboard.widget"].create(
                        {
                            "name": "New Widget",
                        }
                    )
                    vals["item_model"] = "mystic.dashboard.widget"
                    vals["item_id"] = widget.id
                    vals.setdefault("size", "2")
                elif widget_type == "static":
                    widget = self.env["mystic.dashboard.static.widget"].create(
                        {
                            "name": "New Widget",
                            "static_type": "text",
                            "text_content": "<p>Heading Text</p>",
                        }
                    )
                    vals["item_model"] = "mystic.dashboard.static.widget"
                    vals["item_id"] = widget.id
                    vals.setdefault("size", "4")

        items = super().create(vals_list)
        items.dashboard_id._check_editable()
        return items

    def write(self, vals):
        """Prevent modification of items in system dashboards or referencing system widgets"""
        self.dashboard_id._check_editable()
        if vals.get("dashboard_id"):
            self.env["mystic.dashboard"].browse(vals["dashboard_id"])._check_editable()
        for item in self:
            # Check if dashboard is system
            if item.dashboard_id.system and not self.env.su:
                raise UserError(
                    self.env._(
                        "Cannot modify items in system dashboard '%s'",
                        item.dashboard_id.name,
                    )
                )

            # Check if widget is system
            if item.item_model and item.item_id:
                widget = self.env[item.item_model].browse(item.item_id)
                if widget.exists() and widget.system and not self.env.su:
                    raise UserError(
                        self.env._(
                            "Cannot modify item: widget '%s' is a system widget",
                            widget.name,
                        )
                    )

        return super().write(vals)

    def unlink(self):
        """Override unlink to cascade delete underlying widgets.

        TRANSITION: delete_widget_with_item
        When enabled, deleting a dashboard item also deletes the referenced widget.
        This provides cleaner UX during transition when widgets aren't exposed separately.
        """
        self.dashboard_id._check_editable()
        # Check system protection before deletion
        for item in self:
            # Check if dashboard is system
            if item.dashboard_id.system:
                # pylint: disable=no-raise-unlink
                raise UserError(
                    self.env._(
                        "Cannot delete items from system dashboard '%s'",
                        item.dashboard_id.name,
                    )
                )

            # Check if widget is system
            if item.item_model and item.item_id:
                widget = self.env[item.item_model].browse(item.item_id)
                if widget.exists() and widget.system:
                    # pylint: disable=no-raise-unlink
                    raise UserError(
                        self.env._(
                            "Cannot delete item: widget '%s' is a system widget",
                            widget.name,
                        )
                    )

        # TRANSITION: delete_widget_with_item
        if FEATURE_FLAGS.get("delete_widget_with_item"):
            # Collect widgets to delete before unlinking items
            widgets_to_delete = []
            for item in self:
                if item.item_model and item.item_id:
                    widgets_to_delete.append((item.item_model, item.item_id))

            result = super().unlink()

            # Delete underlying widgets after item deletion. Taking the item
            # off its dashboard was allowed above; the widget, now on no
            # dashboard, would answer to its creator alone
            for model, res_id in widgets_to_delete:
                widget = self.env[model].sudo().browse(res_id)
                if widget.exists():
                    widget.unlink()

            return result

        return super().unlink()

    # -------------------------------------------------------------------------
    # CONSTRAINT METHODS
    # -------------------------------------------------------------------------

    @api.constrains("item_model", "item_id")
    def _check_widget_exists(self):
        """Ensure referenced widget exists in database.

        :raises ValidationError: If widget reference is invalid
        """
        for item in self:
            if item.item_model and item.item_id:
                widget = self.env[item.item_model].browse(item.item_id)
                if not widget.exists():
                    raise ValidationError(
                        self.env._(
                            "Referenced widget (ID: %(id)s) does not exist in model %(model)s",
                            id=item.item_id,
                            model=item.item_model,
                        )
                    )

    # -------------------------------------------------------------------------
    # ACTION METHODS
    # -------------------------------------------------------------------------

    def action_open_widget(self):
        """Open the referenced widget in a form view dialog.

        :return: Window action to open widget form
        :rtype: dict
        """
        self.ensure_one()
        if not self.item_model or not self.item_id:
            return

        return {
            "type": "ir.actions.act_window",
            "name": self.item_name or "Widget",
            "res_model": self.item_model,
            "res_id": self.item_id,
            "view_mode": "form",
            "target": "new",
        }

    def action_clone_widget(self):
        """Clone the referenced widget and create new item in same dashboard.

        Note: Cloning system widgets is allowed - the copy will be
        a regular (non-system) widget.
        This is prevented at the dashboard item level for system dashboards.

        :return: Notification action with success/error message
        :rtype: dict
        """
        self.ensure_one()
        if not self.item_model or not self.item_id:
            return self._notification_action(
                self.env._("Error"),
                self.env._("Cannot clone widget: widget reference is missing"),
                "warning",
            )

        try:
            widget = self.env[self.item_model].browse(self.item_id)
            if not widget.exists():
                return self._notification_action(
                    self.env._("Error"),
                    self.env._("Cannot clone widget: widget no longer exists"),
                    "warning",
                )

            # Clone the widget (copy() will create a non-system widget)
            new_widget = widget.copy()

            # Create new dashboard item for the cloned widget
            self.create(
                {
                    "dashboard_id": self.dashboard_id.id,
                    "sequence": self.sequence + 1,
                    "item_model": self.item_model,
                    "item_id": new_widget.id,
                    "size": self.size,
                }
            )

            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": self.env._("Widget Cloned"),
                    "message": self.env._(
                        "Widget '%s' has been created", new_widget.name
                    ),
                    "type": "success",
                    "sticky": False,
                    "next": {"type": "ir.actions.client", "tag": "reload"},
                },
            }

        except Exception as e:
            _logger.error("Error cloning widget: %s", e)
            return self._notification_action(
                self.env._("Error"),
                self.env._("Failed to clone widget: %s", str(e)),
                "danger",
            )

    # -------------------------------------------------------------------------
    # HELPER METHODS
    # -------------------------------------------------------------------------

    def _get_widget_type_display(self, widget):
        """Get human-readable type label for widget.

        :param recordset widget: Widget record to get type for
        :return: Display label for widget type
        :rtype: str
        """
        if self.item_model == "mystic.dashboard.static.widget":
            if widget.static_type == "text":
                return TEXT_STYLE_DISPLAY.get(widget.text_style, "Heading")
            elif widget.static_type == "page_break":
                return "Page Break"
        elif self.item_model == "mystic.dashboard.widget":
            if widget.widget_type == "chart":
                return CHART_TYPE_DISPLAY.get(widget.chart_type, "Chart")
            elif widget.widget_type == "table":
                return TABLE_MODE_DISPLAY.get(widget.table_mode, "Table")
            return "Widget"
        elif self.item_model == "mystic.dashboard.multi.widget":
            return MULTI_CHART_TYPE_DISPLAY.get(widget.chart_type, "Multi-Source Chart")
        return "Unknown"

    def _notification_action(self, title, message, notification_type):
        """Build notification action dictionary.

        :param str title: Notification title
        :param str message: Notification message
        :param str notification_type: Type (success, warning, danger, info)
        :return: Client notification action
        :rtype: dict
        """
        action = {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": title,
                "message": message,
                "type": notification_type,
            },
        }

        # Only add sticky flag for success notifications
        if notification_type == "success":
            action["params"]["sticky"] = False

        return action
