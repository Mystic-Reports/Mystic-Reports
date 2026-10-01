import logging

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from .mystic_dashboard_layout import LAYOUT_COLUMNS, PRINT_ROW_HEIGHT_MM

_logger = logging.getLogger(__name__)


# Feature flags for gradual transition
# These allow toggling between legacy and new behaviors during rollout
FEATURE_FLAGS = {
    # When True, deleting a dashboard item also deletes the underlying widget
    # (temporary behavior for transition period)
    "delete_widget_with_item": True,
    # When True, add widget buttons open widget config directly (legacy UX)
    # When False, open item wrapper form first (new architecture)
    "direct_widget_configuration": True,
}


def _col_header_groups(col_headers):
    """The upper level of two-level column headers, with each one's span.

    A pivot over two dimensions names its columns ``[group, measure]``; printing
    only the measure leaves a page of identical "Count" headers with nothing to
    say which group each belongs to.

    :return: list of ``{"label", "span"}``, empty when the headers are flat
    """
    groups = []
    for header in col_headers or []:
        if not isinstance(header, (list, tuple)) or len(header) < 2:
            return []
        if groups and groups[-1]["label"] == header[0]:
            groups[-1]["span"] += 1
        else:
            groups.append({"label": header[0], "span": 1})
    return groups


# What a column of a printed table needs to stay readable, in millimetres
LABEL_COLUMN_MM = 18
NUMBER_COLUMN_MM = 9
# The report's usual type size, and the smallest it shrinks to for a table
# with more columns than its place on the page can hold
REPORT_FONT_PT = 9
MIN_FONT_PT = 5


def _print_col_counts(data):
    """How many columns of names, and how many of figures, a table has."""
    return (
        len(data.get("row_headers") or []),
        len(data.get("col_headers") or []) + (1 if data.get("show_row_totals") else 0),
    )


def _print_width_needed_mm(data):
    """Width a table needs to be read at the report's usual size."""
    label_cols, number_cols = _print_col_counts(data)
    return LABEL_COLUMN_MM * label_cols + NUMBER_COLUMN_MM * number_cols


def _print_table_geometry(data, available_mm):
    """How a table is drawn on paper: its columns, and the size of its type.

    A fixed-layout table splits its width evenly unless told otherwise, which
    shreds a column of names and leaves a column of figures three times the
    room it needs. A name is worth three figures, less when the names would
    take more than two fifths of the table between them, and never less than a
    figure. A table with more columns than its place on the page can hold is
    printed in smaller type rather than moved: the layout decides where a
    widget goes, and small print says to widen it.

    :param data: the widget's data
    :param available_mm: the width the widget was given, in millimetres
    :return: dict with ``groups``, ``widths`` (percentages) and ``font_pt``
    """
    label_cols, number_cols = _print_col_counts(data)
    geometry = {
        "groups": _col_header_groups(data.get("col_headers")),
        "widths": [],
        "font_pt": REPORT_FONT_PT,
    }
    if not number_cols or not available_mm:
        return geometry

    needed_mm = _print_width_needed_mm(data)
    if needed_mm > available_mm:
        geometry["font_pt"] = max(
            MIN_FONT_PT,
            round(REPORT_FONT_PT * available_mm / needed_mm * 2) / 2,
        )

    if label_cols:
        name = min(3, max(1, 2 * number_cols / (3 * label_cols)))
        total = name * label_cols + number_cols
        geometry["widths"] = [round(name / total * 100, 3)] * label_cols + [
            round(100 / total, 3)
        ] * number_cols
    return geometry


class MysticDashboard(models.Model):
    _name = "mystic.dashboard"
    _inherit = ["mail.thread"]
    _description = "Mystic Dashboard"
    _order = "sequence,name,id"

    name = fields.Char(required=True, index=True, translate=True)
    sequence = fields.Integer(default=10, index=True)
    active = fields.Boolean(default=True, index=True)
    system = fields.Boolean(
        default=False,
        index=True,
        help="System dashboards cannot be edited or deleted by users",
    )

    # Dashboard Configuration
    default_config = fields.Json(
        string="Default Configuration",
        default=lambda self: {"period": "this_month", "filterType": "datetime"},
        help="Default dashboard configuration (time period, filters, etc.)",
    )
    layout_ids = fields.One2many(
        "mystic.dashboard.layout",
        "dashboard_id",
        string="Layouts",
    )

    print_orientation = fields.Selection(
        [
            ("auto", "Automatic"),
            ("portrait", "Portrait"),
            ("landscape", "Landscape"),
        ],
        default="auto",
        required=True,
        help="Page orientation used when printing this dashboard. Automatic "
        "turns the page only when a table is too wide to fit it upright.",
    )
    default_period = fields.Selection(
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
        ],
        string="Default Time Period",
        compute="_compute_default_period",
        inverse="_inverse_default_period",
        store=False,
        help="Default time period for dashboard widgets",
    )

    # Visibility and Access Control
    visibility = fields.Selection(
        [
            ("private", "Private"),
            ("shared", "Shared"),
            ("public", "Public"),
        ],
        required=True,
        default="private",
        index=True,
        help="Private: Only you and users you share with can access\n"
        "Shared: Specific users and groups can access\n"
        "Public: All dashboard viewers can access",
    )

    # User-level access control
    viewer_user_ids = fields.Many2many(
        "res.users",
        "mystic_dashboard_viewer_user_rel",
        "dashboard_id",
        "user_id",
        string="Viewer Users",
        help="Users who can view this dashboard (read-only access)",
    )
    editor_user_ids = fields.Many2many(
        "res.users",
        "mystic_dashboard_editor_user_rel",
        "dashboard_id",
        "user_id",
        string="Editor Users",
        help="Users who can edit this dashboard (write access)",
    )

    # Group-level access control
    viewer_group_ids = fields.Many2many(
        "res.groups",
        "mystic_dashboard_viewer_group_rel",
        "dashboard_id",
        "group_id",
        string="Viewer Groups",
        help="Groups whose members can view this dashboard (read-only access)",
    )
    editor_group_ids = fields.Many2many(
        "res.groups",
        "mystic_dashboard_editor_group_rel",
        "dashboard_id",
        "group_id",
        string="Editor Groups",
        help="Groups whose members can edit this dashboard (write access)",
    )

    # Computed access helpers
    can_edit = fields.Boolean(
        compute="_compute_can_edit",
        help="Whether the current user can edit this dashboard",
    )
    is_owner = fields.Boolean(
        compute="_compute_is_owner",
        help="Whether the current user is the owner of this dashboard",
    )

    # TRANSITION: Feature flag exposure for view visibility control
    show_widget_library = fields.Boolean(
        compute="_compute_show_widget_library",
        help="Whether to show widget library features (My Widgets, Add Existing)",
    )

    # Unified polymorphic widget list
    item_ids = fields.One2many(
        "mystic.dashboard.item",
        "dashboard_id",
        string="Dashboard Items",
        help="Unified list of all widgets (charts, tables, headings)",
    )

    widget_count = fields.Integer(
        compute="_compute_widget_count",
    )
    last_item_sequence = fields.Integer(
        compute="_compute_last_item_sequence",
        help="Sequence number of the last item in the dashboard",
    )

    def get_layout(self, kind="screen"):
        """The layout of this kind, or an empty recordset."""
        self.ensure_one()
        return self.layout_ids.filtered(lambda layout: layout.kind == kind)[:1]

    def ensure_layout(self, kind="screen"):
        """Layout data of the given kind, creating an empty layout if needed.

        Entering layout mode on a dashboard that has none starts from a blank
        grid: every widget waits in the palette. A print layout starts from the
        screen one instead, since arranging the same widgets twice by hand is
        the thing nobody wants to do.
        """
        self.ensure_one()
        layout = self.get_layout(kind)
        if not layout:
            layout = self.env["mystic.dashboard.layout"].create(
                {
                    "dashboard_id": self.id,
                    "kind": kind,
                    "orientation": (
                        self.print_orientation
                        if kind == "print" and self.print_orientation != "auto"
                        else "portrait"
                    ),
                }
            )
            if kind == "print":
                layout.seed_from(self.get_layout("screen"))
        return layout.get_layout_data()

    def action_print_pdf(self):
        """Print this dashboard through the report engine.

        The period travels in the context: the one on screen is the reader's
        own choice and the server has no other way to know it.
        """
        self.ensure_one()
        report = self.env.ref("mystic_reports_dashboard.report_mystic_dashboard")
        layout = self.get_layout("print")
        if layout.orientation == "landscape":
            report = report.with_context(mystic_dashboard_landscape=True)
        return report.report_action(self)

    def get_print_lines(self):
        """What the PDF puts on the page, line by line, in reading order.

        Widgets that share a row of the layout share a line, which carries the
        blank rows left above it and whether it opens a page. Each widget keeps
        the column it was placed in, the width and the height of its box, and
        says whether it may be split where a page ends. A dashboard with no
        print layout gets one from its screen arrangement, minus what cannot be
        printed.

        A box taller than what it holds prints as blank paper, the way the
        layout draws it; one too short is overrun, since how tall a table
        prints depends on its rows and on how far its labels wrap. Where a page
        ends is therefore the reader's call, not the grid's.

        :return: list of dicts with ``gap_mm``, ``break_before`` and ``cells``,
            each cell holding ``indent``, ``w``, ``min_h_mm``, ``keep_whole``,
            ``name``, ``data`` and ``table``
        """
        self.ensure_one()
        if not self.get_layout("print"):
            self.ensure_layout("print")
        layout = self.get_layout("print")
        mm_per_col = layout.page_setup()["printable_width_mm"] / LAYOUT_COLUMNS

        lines = []
        # Columns taken on the line being filled, and the row the one before it
        # ended on, which the blank space between the two is measured from
        cursor = 0
        previous_bottom = 0

        for placement in layout.placement_ids.sorted(lambda p: (p.y, p.x)):
            item = placement.item_id
            widget = item.item_ref
            # A layout arranged before a widget lost (or never had) a printed
            # form would otherwise print its title and nothing under it
            if not widget or item.print_support == "none":
                continue
            try:
                data = widget.get_widget_data()
            except Exception:
                _logger.warning(
                    "Could not read widget %s for printing", item.id, exc_info=True
                )
                continue

            indent = placement.x - cursor
            if (
                not lines
                or placement.page_break_before
                or indent < 0
                or cursor + indent + placement.w > LAYOUT_COLUMNS
            ):
                # A new page opens a line, and so does a widget that no longer
                # fits the one being filled -- where its own column is free
                indent, cursor = placement.x, 0
                lines.append(
                    {
                        "gap_mm": max(0, placement.y - previous_bottom)
                        * PRINT_ROW_HEIGHT_MM,
                        # A break before the first line prints a blank page
                        "break_before": placement.page_break_before and bool(lines),
                        "cells": [],
                    }
                )
                previous_bottom = placement.y
            cursor += indent + placement.w
            previous_bottom = max(previous_bottom, placement.y + placement.h)

            lines[-1]["cells"].append(
                {
                    "indent": indent,
                    "w": placement.w,
                    "min_h_mm": placement.h * PRINT_ROW_HEIGHT_MM,
                    "keep_whole": not placement.allow_page_break,
                    "name": item.item_name,
                    "data": data,
                    "table": _print_table_geometry(data, placement.w * mm_per_col),
                }
            )

        # A widget left alone on its line has nothing to line up with, so it
        # starts at the margin instead of floating in from the left
        for line in lines:
            if len(line["cells"]) == 1:
                line["cells"][0]["indent"] = 0
        return lines

    def drop_layout(self, kind="screen"):
        """Delete this dashboard's layout, so its widgets flow again."""
        self.ensure_one()
        self.get_layout(kind).unlink()
        return True

    @api.depends("default_config")
    def _compute_default_period(self):
        """Extract period from default_config JSON for form display."""
        for dashboard in self:
            config = dashboard.default_config or {}
            dashboard.default_period = config.get("period", "this_month")

    def _inverse_default_period(self):
        """Update default_config JSON when period selection changes."""
        for dashboard in self:
            config = dashboard.default_config or {}
            config["period"] = dashboard.default_period
            dashboard.default_config = config

    @api.depends("item_ids")
    def _compute_widget_count(self):
        for dashboard in self:
            dashboard.widget_count = len(dashboard.item_ids)

    @api.depends("item_ids.sequence")
    def _compute_last_item_sequence(self):
        """Compute the maximum sequence number among dashboard items."""
        for dashboard in self:
            if dashboard.item_ids:
                dashboard.last_item_sequence = max(
                    dashboard.item_ids.mapped("sequence")
                )
            else:
                dashboard.last_item_sequence = 0

    def _get_next_sequence(self):
        """Get next sequence number for new items."""
        self.ensure_one()
        return self.last_item_sequence + 10

    def _compute_show_widget_library(self):
        """Compute whether to show widget library features.

        TRANSITION: Returns False when direct_widget_configuration is True,
        hiding "My Widgets" and "Add Existing Widget" features.
        """
        show = not FEATURE_FLAGS.get("direct_widget_configuration", False)
        for dashboard in self:
            dashboard.show_widget_library = show

    def action_add_widget(self):
        """Open modal form to create a new data widget (chart/table)"""
        self.ensure_one()

        # TRANSITION: direct_widget_configuration
        # Legacy behavior: open widget config directly for immediate configuration
        if FEATURE_FLAGS.get("direct_widget_configuration"):
            return {
                "type": "ir.actions.act_window",
                "name": "Add Widget",
                "res_model": "mystic.dashboard.widget",
                "view_mode": "form",
                "target": "new",
                "context": {
                    "default_dashboard_id": self.id,
                    "default_sequence": self._get_next_sequence(),
                    "default_name": "New Widget",
                },
            }

        # New behavior: open item wrapper form
        return {
            "type": "ir.actions.act_window",
            "name": "Add Widget",
            "res_model": "mystic.dashboard.item",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_dashboard_id": self.id,
                "default_sequence": self._get_next_sequence(),
                "default_item_model": "mystic.dashboard.widget",
                "create_widget_type": "data",
            },
        }

    def action_add_multi_widget(self):
        """Open modal form to create a new multi-source widget"""
        self.ensure_one()

        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Add Multi-Source Widget"),
            "res_model": "mystic.dashboard.multi.widget",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_dashboard_id": self.id,
                "default_sequence": self._get_next_sequence(),
                "default_name": "New Multi-Source Widget",
            },
        }

    def action_add_static_widget(self):
        """Open modal form to create a new static widget (text/page break)"""
        self.ensure_one()

        # TRANSITION: direct_widget_configuration
        # Legacy behavior: open widget config directly for immediate configuration
        if FEATURE_FLAGS.get("direct_widget_configuration"):
            return {
                "type": "ir.actions.act_window",
                "name": "Add Static Widget",
                "res_model": "mystic.dashboard.static.widget",
                "view_mode": "form",
                "target": "new",
                "context": {
                    "default_dashboard_id": self.id,
                    "default_sequence": self._get_next_sequence(),
                    "default_name": "New Widget",
                    "default_static_type": "text",
                    "default_text_content": "<p>Heading Text</p>",
                },
            }

        # New behavior: open item wrapper form
        return {
            "type": "ir.actions.act_window",
            "name": "Add Static Widget",
            "res_model": "mystic.dashboard.item",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_dashboard_id": self.id,
                "default_sequence": self._get_next_sequence(),
                "default_item_model": "mystic.dashboard.static.widget",
                "create_widget_type": "static",
            },
        }

    def action_add_existing_widget(self):
        """Open wizard to select and clone an existing widget"""
        self.ensure_one()

        return {
            "type": "ir.actions.act_window",
            "name": "Add Existing Widget",
            "res_model": "mystic.dashboard.widget.selector",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_dashboard_id": self.id,
            },
        }

    @api.depends("create_uid", "system")
    def _compute_can_edit(self):
        """Determine if current user can edit this dashboard"""
        for dashboard in self:
            # System dashboards cannot be edited
            if dashboard.system:
                dashboard.can_edit = False
                continue

            user = self.env.user
            # Managers can edit everything (handled by record rules)
            # Owner can always edit
            if dashboard.create_uid == user:
                dashboard.can_edit = True
            # Users in editor_user_ids can edit
            elif user in dashboard.editor_user_ids:
                dashboard.can_edit = True
            # Users in groups from editor_group_ids can edit
            elif dashboard.editor_group_ids & user.groups_id:
                dashboard.can_edit = True
            else:
                dashboard.can_edit = False

    @api.depends("create_uid")
    def _compute_is_owner(self):
        """Check if current user is the owner of this dashboard"""
        for dashboard in self:
            dashboard.is_owner = dashboard.create_uid == self.env.user

    @api.onchange("visibility")
    def _onchange_visibility(self):
        """Clear sharing fields when visibility changes"""
        if self.visibility == "public":
            # Public dashboards don't need specific viewers/editors
            self.viewer_user_ids = [(5, 0, 0)]
            self.editor_user_ids = [(5, 0, 0)]
            self.viewer_group_ids = [(5, 0, 0)]
            self.editor_group_ids = [(5, 0, 0)]

    @api.constrains("visibility", "viewer_user_ids", "viewer_group_ids")
    def _check_shared_has_viewers(self):
        """Shared dashboards should have at least one viewer or editor"""
        for dashboard in self:
            if dashboard.visibility == "shared":
                has_viewers = (
                    dashboard.viewer_user_ids
                    or dashboard.editor_user_ids
                    or dashboard.viewer_group_ids
                    or dashboard.editor_group_ids
                )
                if not has_viewers:
                    raise ValidationError(
                        self.env._(
                            "Shared dashboards must have at least one viewer "
                            "or editor user/group specified."
                        )
                    )

    @api.constrains("editor_user_ids", "viewer_user_ids")
    def _check_user_overlap(self):
        """Editor users should not be in viewer users (redundant)"""
        for dashboard in self:
            overlapping_users = dashboard.editor_user_ids & dashboard.viewer_user_ids
            if overlapping_users:
                raise ValidationError(
                    self.env._(
                        "The following users are in both viewers and editors: %s. "
                        "Please remove them from viewers as editors already have "
                        "write access.",
                        ", ".join(overlapping_users.mapped("name")),
                    )
                )

    @api.constrains("editor_group_ids", "viewer_group_ids")
    def _check_group_overlap(self):
        """Editor groups should not be in viewer groups (redundant)"""
        for dashboard in self:
            overlapping_groups = dashboard.editor_group_ids & dashboard.viewer_group_ids
            if overlapping_groups:
                raise ValidationError(
                    self.env._(
                        "The following groups are in both viewers and editors: %s. "
                        "Please remove them from viewers as editors already have "
                        "write access.",
                        ", ".join(overlapping_groups.mapped("name")),
                    )
                )

    def write(self, vals):
        """Prevent modification of system dashboards unless sequence"""
        if set(vals.keys()) == {"sequence"}:
            return super().write(vals)
        for dashboard in self:
            if dashboard.system and not self.env.su:
                raise UserError(self.env._("System dashboards cannot be modified."))
        return super().write(vals)

    def unlink(self):
        """Prevent deletion of system dashboards"""
        for dashboard in self:
            if dashboard.system:
                # pylint: disable=no-raise-unlink
                raise UserError(self.env._("System dashboards cannot be deleted."))
        return super().unlink()

    def action_view_dashboard(self):
        """Open the dashboard visualization view"""
        self.ensure_one()
        return {
            "type": "ir.actions.client",
            "tag": "mystic_dashboard.dashboard_action",
            "context": {"active_id": self.id},
            "target": "current",
            "name": self.name,
        }

    def copy(self, default=None):
        """Override copy to handle dashboard cloning with full item and widget preservation.

        Implements smart cloning:
        - Copies all dashboard items
        - Copies underlying widgets for each item
        - Links new items to new widgets
        - System dashboards are copied as regular (non-system) dashboards

        :param dict default: Optional default values for copied record
        :return: Newly created dashboard copy
        :rtype: mystic.dashboard
        """
        self.ensure_one()
        if default is None:
            default = {}

        # Generate copy name if not provided
        if "name" not in default:
            default["name"] = f"{self.name} (copy)"

        # Ensure copied dashboard is not marked as system
        if "system" not in default:
            default["system"] = False

        # Don't copy items in default - we'll handle them manually
        default["item_ids"] = False

        # Create the new dashboard
        new_dashboard = super().copy(default)

        # Copy items and their underlying widgets
        for item in self.item_ids:
            if not item.item_model or not item.item_id:
                continue

            # Copy the underlying widget (skip copy suffix in context of dashboard copy)
            widget = self.env[item.item_model].browse(item.item_id)
            if not widget.exists():
                continue

            new_widget = widget.with_context(from_dashboard_copy=True).copy()

            # Create new item linking to the new widget
            self.env["mystic.dashboard.item"].create(
                {
                    "dashboard_id": new_dashboard.id,
                    "sequence": item.sequence,
                    "item_model": item.item_model,
                    "item_id": new_widget.id,
                    "size": item.size,
                    "active": item.active,
                }
            )

        return new_dashboard
