"""Dashboard item polymorphic wrapper for unified widget management."""

import logging
from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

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


# The models of the widgets an item can hold
ITEM_MODELS = [
    ("mystic.dashboard.widget", "Data Widget (Chart/Table)"),
    ("mystic.dashboard.multi.widget", "Multi-Source Widget"),
    ("mystic.dashboard.static.widget", "Static Widget (Text/Page Break)"),
]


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
        ITEM_MODELS,
        string="Item Type",
        required=True,
        help="Type of widget this item references",
    )

    item_id = fields.Many2oneReference(
        string="Widget",
        model_field="item_model",
        required=True,
        help="Reference to the actual widget record",
    )

    item_ref = fields.Reference(
        string="Widget Reference",
        selection=ITEM_MODELS,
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

    # -------------------------------------------------------------------------
    # COMPUTED METHODS
    # -------------------------------------------------------------------------

    @api.model
    def _check_widgets_editable(self, widgets):
        """Raise unless the current user may edit these widgets.

        A widget on a dashboard is edited by whoever may edit that
        dashboard's content (any of them, when it is on several), which keeps
        system dashboards out of reach; one on no dashboard by whoever
        created it, or an administrator.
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
        admin = user.has_group("mystic_reports_dashboard.group_mystic_dashboard_admin")
        for widget in widgets:
            dashboards = dashboards_of.get(widget.id)
            # can_edit is computed for this user; sudo only lifts the read
            # rules on dashboards the user cannot see
            allowed = (
                any(dashboard.sudo().can_edit for dashboard in dashboards)
                if dashboards
                else admin or widget.create_uid == user
            )
            if not allowed:
                raise AccessError(
                    self.env._(
                        "You are not allowed to change the widget %s.", widget.name
                    )
                )

    def _layout_hints(self):
        """What the dashboard view needs to place this item on a grid: its
        sizes, and the layouts it is already placed in."""
        self.ensure_one()
        min_w, min_h = self._min_layout_size()
        return {
            "item_id": self.id,
            "min_w": min_w,
            "min_h": min_h,
            "default_w": self._default_layout_width(),
            "default_h": self._default_layout_height(),
            "placed_in": sorted(set(self.placement_ids.layout_id.mapped("kind"))),
        }

    def _sketch_kind(self):
        """What a sketch of the dashboard draws this item as: "bar", "line",
        "table" or "text"."""
        self.ensure_one()
        widget = self.item_ref
        if self.item_model == "mystic.dashboard.static.widget":
            return "text"
        if not widget:
            return "bar"
        if (
            self.item_model == "mystic.dashboard.widget"
            and widget.widget_type == "table"
        ):
            return "table"
        return "line" if widget.chart_type == "line" else "bar"

    def _min_layout_size(self):
        """Smallest placement, as (width, height) in cells, that stays readable.
        A table scrolls inside its box, so a header and a line or two is a
        usable table; a chart needs the room to draw."""
        self.ensure_one()
        widget = self.item_ref
        if self.item_model == "mystic.dashboard.static.widget" and widget:
            if widget.static_type == "page_break":
                return (LAYOUT_COLUMNS, 1)
            return (2, 1)
        if (
            self.item_model == "mystic.dashboard.widget"
            and widget
            and widget.widget_type == "table"
        ):
            return (4, 2)
        return (4, 4)

    def _default_layout_width(self):
        """Cells a freshly placed widget takes, from its flow width."""
        self.ensure_one()
        return max(int(self.size or "2") * 3, self._min_layout_size()[0])

    def _default_layout_height(self):
        """Cells a freshly placed widget takes vertically, guessed from its type."""
        self.ensure_one()
        widget = self.item_ref
        if self.item_model == "mystic.dashboard.static.widget" and widget:
            height = 1 if widget.static_type == "page_break" else 2
        elif (
            self.item_model == "mystic.dashboard.widget"
            and widget
            and widget.widget_type == "table"
        ):
            height = 6
        else:
            # A chart's flow height, 300px plus 100px per quarter of width, in
            # rows of 44px with 12px between them
            height = -(-(300 + 100 * (int(self.size or "2") - 1) + 12) // 56)
        return max(height, self._min_layout_size()[1])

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
                continue

            try:
                widget = self.env[item.item_model].browse(item.item_id)
                if not widget.exists():
                    item.item_name = self.env._("Deleted Widget")
                    item.item_type_display = "N/A"
                    continue

                item.item_name = widget.name
                item.item_type_display = item._get_widget_type_display(widget)

            except Exception as e:
                _logger.warning(
                    "Failed to load widget details for item %s: %s", item.id, e
                )
                item.item_name = self.env._("Error Loading Widget")
                item.item_type_display = "Error"

    # -------------------------------------------------------------------------
    # CRUD OVERRIDES
    # -------------------------------------------------------------------------

    def _check_widget_linkable(self, item_model, item_id):
        """Raise unless the current user may edit the widget an item is about
        to point at: linking it to an editable dashboard would otherwise make
        them its editor."""
        if item_model and item_id:
            # A missing widget is for the existence constraint to report
            widget = self.env[item_model].browse(item_id).exists()
            if widget:
                self._check_widgets_editable(widget)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._check_widget_linkable(vals.get("item_model"), vals.get("item_id"))
        items = super().create(vals_list)
        items.dashboard_id._check_editable()
        return items

    def write(self, vals):
        """Prevent modification of items in system dashboards or referencing system widgets"""
        self.dashboard_id._check_editable()
        if vals.get("dashboard_id"):
            self.env["mystic.dashboard"].browse(vals["dashboard_id"])._check_editable()
        if "item_model" in vals or "item_id" in vals:
            for item in self:
                self._check_widget_linkable(
                    vals.get("item_model", item.item_model),
                    vals.get("item_id", item.item_id),
                )
        for item in self:
            widget = item.item_ref
            if widget and widget.system and not self.env.su:
                raise UserError(
                    self.env._(
                        "Cannot modify item: widget '%s' is a system widget",
                        widget.name,
                    )
                )

        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_system(self):
        """Module data deletes its own items, as superuser."""
        self.dashboard_id._check_editable()
        if self.env.su:
            return
        for item in self:
            if item.dashboard_id.system:
                raise UserError(
                    self.env._(
                        "Cannot delete items from system dashboard '%s'",
                        item.dashboard_id.name,
                    )
                )
            if item.item_ref and item.item_ref.system:
                raise UserError(
                    self.env._(
                        "Cannot delete item: widget '%s' is a system widget",
                        item.item_ref.name,
                    )
                )

    def unlink(self):
        """Delete the items, and the widgets no other item holds: a widget
        lives on its dashboards, not in a library."""
        widget_ids = self._widget_ids_by_model()
        result = super().unlink()
        self._unlink_unheld_widgets(widget_ids)
        return result

    def _widget_ids_by_model(self):
        """The ids of the widgets these items hold, by model."""
        widget_ids = defaultdict(set)
        for item in self:
            if item.item_model and item.item_id:
                widget_ids[item.item_model].add(item.item_id)
        return widget_ids

    @api.model
    def _unlink_unheld_widgets(self, widget_ids):
        """Delete those of these widgets no item, archived ones included,
        holds any more.

        As superuser: the item could be taken off its dashboard
        (_unlink_except_system), and a widget on no dashboard would answer
        to its creator alone.

        :param widget_ids: dict of sets of widget ids by model
        """
        items = self.sudo().with_context(active_test=False)
        for model, ids in widget_ids.items():
            held = items.search(
                [("item_model", "=", model), ("item_id", "in", list(ids))]
            ).mapped("item_id")
            self.env[model].sudo().browse(ids - set(held)).exists().unlink()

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

    def clone_widget(self):
        """Copy the widget onto the same dashboard, right after this item.

        A system widget's copy is a regular one; the dashboard itself must
        not be a system one.

        :return: the new item
        """
        self.ensure_one()
        widget = self.item_ref
        if not widget:
            raise UserError(self.env._("The widget no longer exists."))
        return self.create(
            {
                "dashboard_id": self.dashboard_id.id,
                "sequence": self.sequence + 1,
                "item_model": self.item_model,
                "item_id": widget.copy().id,
                "size": self.size,
            }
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
