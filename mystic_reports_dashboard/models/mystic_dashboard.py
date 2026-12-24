import logging
from datetime import time, timedelta
from urllib.parse import urlencode

import babel.dates

from odoo import api, exceptions, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import babel_locale_parse, get_lang, posix_to_ldml

from .mystic_dashboard_layout import LAYOUT_COLUMNS, LAYOUT_ROW_HEIGHT
from .mystic_dashboard_widget_mixin import check_system_flag

_logger = logging.getLogger(__name__)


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
        copy=False,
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

    default_period = fields.Selection(
        [
            ("today", "Today"),
            ("yesterday", "Yesterday"),
            ("last_7_days", "Last 7 Days"),
            ("last_14_days", "Last 14 Days"),
            ("this_week", "This Week"),
            ("last_week", "Last Week"),
            ("last_2_weeks", "Last 2 Weeks"),
            ("this_month", "This Month"),
            ("last_month", "Last Month"),
            ("this_quarter", "This Quarter"),
            ("last_quarter", "Last Quarter"),
            ("this_year", "This Year"),
            ("mystic_period", "Predefined Period"),
        ],
        string="Default Time Period",
        compute="_compute_default_period",
        inverse="_inverse_default_period",
        store=False,
        help="Default time period for dashboard widgets",
    )
    default_period_id = fields.Many2one(
        "mystic.period",
        string="Default Predefined Period",
        compute="_compute_default_period",
        inverse="_inverse_default_period",
        store=False,
        domain=[("kind", "=", "to_date")],
    )
    palette_id = fields.Many2one(
        "mystic.dashboard.palette",
        ondelete="set null",
        help="The colours of the dashboard's charts that name no palette of "
        "their own. Empty: the default palette.",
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
    viewer_group_ids = fields.Many2many(
        "res.groups",
        "mystic_dashboard_viewer_group_rel",
        "dashboard_id",
        "group_id",
        string="Viewer Groups",
        help="Groups whose members can view this dashboard (read-only access)",
    )
    editor_user_ids = fields.Many2many(
        "res.users",
        "mystic_dashboard_editor_user_rel",
        "dashboard_id",
        "user_id",
        string="Editor Users",
        domain=lambda self: [
            (
                "groups_id",
                "in",
                self.env.ref(
                    "mystic_reports_dashboard.group_mystic_dashboard_manager"
                ).id,
            )
        ],
        help="Managers who edit this dashboard as its owner does: its name, "
        "who sees it, its widgets and their arrangement.",
    )
    editor_group_ids = fields.Many2many(
        "res.groups",
        "mystic_dashboard_editor_group_rel",
        "dashboard_id",
        "group_id",
        string="Editor Groups",
        help="Groups whose members edit this dashboard as its owner does. "
        "Members who are not dashboard managers only see it.",
    )
    # Computed access helpers
    # Per user: without depends_context one user's answer would be served
    # from the cache to the next in the same transaction
    can_edit = fields.Boolean(
        compute="_compute_can_edit",
        depends_context=("uid",),
        help="Whether the current user may add, change or remove this "
        "dashboard's widgets: an administrator, or a manager who owns it or "
        "is named an editor; never on a system dashboard.",
    )
    can_edit_layout = fields.Boolean(
        compute="_compute_can_edit",
        depends_context=("uid",),
        help="Whether the current user may arrange this dashboard's widgets: "
        "whoever may edit it, and on a system dashboard administrators only. "
        "Its content comes from code, but its arrangement is the deployment's.",
    )
    is_owner = fields.Boolean(
        compute="_compute_is_owner",
        depends_context=("uid",),
        help="Whether the current user is the owner of this dashboard",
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
    image = fields.Image(
        max_width=1024,
        max_height=1024,
        help="Shown on the dashboard's card. Without one the card shows an "
        "outline of the dashboard's layout.",
    )
    layout_sketch = fields.Json(
        compute="_compute_layout_sketch",
        help="The boxes of the layout the dashboard opens on, drawn on its card",
    )
    has_print_layout = fields.Boolean(compute="_compute_has_print_layout")
    last_item_sequence = fields.Integer(
        compute="_compute_last_item_sequence",
        help="Sequence number of the last item in the dashboard",
    )

    def _check_editable(self, field="can_edit"):
        """Raise unless the current user may edit these dashboards.

        Guards what the record rules do not reach: the items and widgets of a
        dashboard, and with ``field="can_edit_layout"`` its layouts, edited
        over RPC by whoever may edit it.
        """
        if self.env.su:
            return
        for dashboard in self:
            if not dashboard[field]:
                raise AccessError(
                    self.env._("You are not allowed to change %s.", dashboard.name)
                )

    def _palette(self):
        """The palette of the dashboard's charts that name none of their own;
        no dashboard at all takes the default one."""
        return self.palette_id or self.env["mystic.dashboard.palette"]._get_default()

    # -------------------------------------------------------------------------
    # CALLED BY THE DASHBOARD VIEW
    # -------------------------------------------------------------------------

    @api.readonly
    def get_view_data(self, layout_kind=None):
        """What the dashboard view draws (`_view_data`), or
        ``{"error": message}`` for a dashboard that is gone.

        :param layout_kind: which layout to send, "screen" or "print";
            without one, the layout the dashboard opens on
        """
        dashboard = self.exists()
        if not dashboard:
            return {"error": self.env._("Dashboard not found")}
        return dashboard._view_data(layout_kind)

    @api.readonly
    def get_placeholders(self, period=None):
        """What the placeholders of the dashboard's text widgets, titles and
        notes read (`_placeholders`) for a dashboard period.

        :param period: the dashboard period, as `_dashboard_period_context`
            takes it; None without one
        """
        dashboard = self.exists()
        if not dashboard:
            return {"error": self.env._("Dashboard not found")}
        # The values come from the period alone: nothing else would refuse
        # them to a user who may not see the dashboard
        dashboard.check_access("read")
        context = self.env["mystic.dashboard.period.mixin"]._dashboard_period_context(
            period
        )
        return dashboard.with_context(**context)._placeholders()

    def _view_data(self, layout_kind=None):
        """What the dashboard view draws: the dashboard, its widgets in order
        with their palettes and layout hints, and its layout of this kind, or
        without a kind the one it opens on — the flow until one is edited."""
        self.ensure_one()
        widgets = []
        palette = self._palette()
        for item in self.item_ids.sorted("sequence"):
            widget = item.item_ref
            if not widget:
                continue
            try:
                widget_data = widget._dashboard_view_data(palette)
                widget_data.update(
                    item._layout_hints(),
                    sequence=item.sequence,
                    size=item.size,
                    # The dashboard's to say, but for a system widget, locked
                    # on a dashboard that is not one
                    can_edit=self.can_edit and not widget.system,
                )
                widgets.append(widget_data)
            except Exception as e:
                _logger.warning(
                    "Failed to load widget for item %s: %s", item.id, str(e)
                )

        opening = self._opening_layout()
        layout = self._get_layout(layout_kind) if layout_kind else opening
        dashboard = self.read(
            ["name", "sequence", "default_config", "has_print_layout"]
        )[0]
        dashboard["opening_layout"] = opening.kind or "screen"
        return {
            "dashboard": dashboard,
            "widgets": widgets,
            "layout": (
                layout._get_layout_data() if layout else self._flow_layout_data()
            ),
            "can_edit": self.can_edit,
            "can_edit_layout": self.can_edit_layout,
        }

    def _get_layout(self, kind="screen"):
        """The layout of this kind, or an empty recordset."""
        self.ensure_one()
        return self.layout_ids.filtered(lambda layout: layout.kind == kind)[:1]

    def _opening_layout(self):
        """The layout the dashboard opens on: its first by sequence, or an
        empty recordset while it shows its flow."""
        self.ensure_one()
        # Sequences tie until an editor chooses, and a dashboard opens on its
        # screen layout unless told otherwise: the ids would not say, as a
        # copy creates its print layout first
        return self.layout_ids.sorted(
            lambda layout: (layout.sequence, layout.kind != "screen")
        )[:1]

    def set_opening_layout(self, kind):
        """Open the dashboard on its layout of this kind from now on.

        Its layouts are numbered afresh, that one first. The choice is written
        on them, so it is an arrangement: whoever may arrange the dashboard
        makes it, a system dashboard's administrator too.

        :param kind: "screen" or "print"
        """
        self.ensure_one()
        first = self._get_layout(kind)
        for sequence, layout in enumerate(first + (self.layout_ids - first)):
            layout.sequence = sequence
        return True

    def ensure_layout(self, kind="screen"):
        """Layout data of the given kind, creating the layout if needed.

        A new screen layout starts from the dashboard's flow, a new print
        layout from the screen one.
        """
        self.ensure_one()
        layout = self._get_layout(kind)
        if not layout:
            layout = self.env["mystic.dashboard.layout"].create(
                {"dashboard_id": self.id, "kind": kind}
            )
            if kind == "print":
                self.ensure_layout("screen")
                layout._copy_placements_from(self._get_layout("screen"))
            else:
                layout._place_items_as_flow()
        return layout._get_layout_data()

    def _flow_layout_data(self):
        """The flow as a layout the view consumes, stored nowhere.

        What the dashboard shows until someone edits its layout: computed
        from its items on every load, so a widget added or removed shows at
        once.
        """
        return {
            "id": False,
            "kind": "screen",
            "columns": LAYOUT_COLUMNS,
            "row_height": LAYOUT_ROW_HEIGHT,
            "page": None,
            "placements": [
                {
                    "id": False,
                    "allow_page_break": True,
                    "page_break_before": False,
                    "fit_content": False,
                    **placement,
                }
                for placement in self._flow_placements()
            ],
        }

    def _flow_placements(self):
        """Where the widgets sit when they flow: left to right in sequence
        order, wrapping at the right edge, each row as tall as its tallest.

        :return: list of placement values, keyed by item
        """
        self.ensure_one()
        x = y = row_height = 0
        placements = []
        for item in self.item_ids.sorted("sequence"):
            w, h = item._default_layout_width(), item._default_layout_height()
            if x + w > LAYOUT_COLUMNS:
                x, y, row_height = 0, y + row_height, 0
            placements.append({"item_id": item.id, "x": x, "y": y, "w": w, "h": h})
            x += w
            row_height = max(row_height, h)
        return placements

    def _default_period_params(self):
        """The period the dashboard opens with, as the print page takes a
        period: ``periodParams`` of ``static/src/dashboard/periods.js`` on the
        dashboard's stored configuration.

        :return: dict of ``period``, ``filter_type`` and, for a custom range,
            ``custom_start`` and ``custom_end``, for a predefined period
            ``period_id``
        """
        self.ensure_one()
        config = self.default_config or {}
        params = {
            "period": config.get("period") or "this_month",
            "filter_type": config.get("filterType") or "datetime",
        }
        if params["period"] == "custom":
            params["custom_start"] = config.get("customStart")
            params["custom_end"] = config.get("customEnd")
        elif params["period"] == "mystic_period":
            params["period_id"] = config.get("periodId")
        return params

    def _render_print_pdf(self, period=None):
        """This dashboard as a PDF: its print page, printed by Chrome.

        :param period: dict of the print page's period parameters; without
            one, the period the dashboard opens with
        :return: the PDF
        """
        self.ensure_one()
        layout = self._get_layout("print")
        setup = layout._page_setup() if layout else {}
        query = urlencode(
            {key: value for key, value in (period or {}).items() if value}
        )
        return self.env["mystic.chrome.headless"]._render_path(
            f"/mystic_dashboard/print/{self.id}?{query}",
            paper={
                "width_mm": setup.get("width_mm", 210),
                "height_mm": setup.get("height_mm", 297),
                "margin_mm": setup.get("margin_mm", 12),
            },
            ready_expression="!!document.body.dataset.printReady",
            # The page is behind a login and shows what this user may see
            user=self.env.user,
        )

    def _print_snapshot(self, period=None):
        """Every widget's data, read at once.

        Embedded in the print page, so its widgets show one moment and fetch
        nothing.

        :return: dict keyed by the widgets' loader keys
        """
        self.ensure_one()
        snapshot = {}
        for item in self.item_ids:
            widget = item.item_ref
            if not widget or not widget._dashboard_has_data:
                continue
            # As the dashboard view reads it: a widget that fails prints its
            # error in its place
            key = f"{widget._dashboard_kind}_{widget.id}"
            snapshot[key] = widget.dashboard_data(period=period)
        return snapshot

    def _placeholders(self):
        """What the placeholders of its text widgets, titles and notes read,
        for the dashboard period the context carries: the dashboard's values,
        and those of each widget with such text, for the period of its
        figures (`_dashboard_placeholder_values`).

        :return: dict with ``dashboard``, the values by name, and ``widgets``,
            such values by "<kind>_<id>", the key the widget's data go by
        """
        self.ensure_one()
        now = self.env["mystic.dashboard.period.mixin"]._utc_to_user_datetime(
            fields.Datetime.now()
        )
        values = {
            "dashboard": self._period_placeholder_values(now),
            "widgets": {},
        }
        for item in self.item_ids:
            widget = item.item_ref
            try:
                if not widget or not any(
                    widget[name] for name in widget._dashboard_text_fields
                ):
                    continue
            except AccessError:
                # A widget this user cannot read shows nothing either
                continue
            key = f"{widget._dashboard_kind}_{widget.id}"
            values["widgets"][key] = widget._dashboard_placeholder_values(self, now)
        return values

    @api.model
    def _period_placeholder_values(self, now=None):
        """The placeholders' text for the dashboard period itself, which the
        context carries."""
        Period = self.env["mystic.dashboard.period.mixin"]
        config = Period._dashboard_period_config()
        return self._placeholder_values(
            Period._dashboard_period_bounds(config), Period._period_name(config), now
        )

    @api.model
    def _placeholder_values(self, bounds, name, now=None):
        """The placeholders' text for one period, in the user's language.

        :param bounds: the period as half-open bounds in the user's
            timezone, or ``None`` without one
        :param name: what the period is called, empty for a range
        :param now: the moment the values are read, in the user's timezone;
            the current one by default
        :return: dict of text by placeholder name
        """
        if now is None:
            now = self.env["mystic.dashboard.period.mixin"]._utc_to_user_datetime(
                fields.Datetime.now()
            )
        lang = get_lang(self.env)
        locale = babel_locale_parse(lang.code)
        date_format = posix_to_ldml(lang.date_format, locale=locale)
        # Without seconds, as Odoo shows date-times
        time_format = posix_to_ldml(lang.short_time_format, locale=locale)

        def as_date(value):
            return babel.dates.format_date(value, date_format, locale=locale)

        def as_time(value):
            return babel.dates.format_time(value.time(), time_format, locale=locale)

        def as_datetime(value):
            return f"{as_date(value)} {as_time(value)}"

        values = dict.fromkeys(
            ["start_date", "end_date", "start_datetime", "end_datetime", "period"],
            "",
        )
        if bounds:
            start, end = bounds
            # The last day in it: a period closing at midnight ends the day before
            last = end - timedelta(microseconds=1)
            values.update(
                start_date=as_date(start),
                end_date=as_date(last),
                start_datetime=as_datetime(start),
                end_datetime=as_datetime(end),
            )
            if start.time() == end.time() == time.min:
                values["period"] = (
                    as_date(start)
                    if start.date() == last.date()
                    else f"{as_date(start)} – {as_date(last)}"
                )
            elif start.date() == end.date():
                values["period"] = f"{as_datetime(start)} – {as_time(end)}"
            else:
                values["period"] = f"{as_datetime(start)} – {as_datetime(end)}"
        values["period_label"] = name or values["period"]
        values["date_today"] = as_date(now)
        values["datetime_now"] = as_datetime(now)
        return values

    @api.depends("default_config")
    def _compute_default_period(self):
        """Extract period from default_config JSON for form display."""
        Period = self.env["mystic.period"]
        for dashboard in self:
            config = dashboard.default_config or {}
            dashboard.default_period = config.get("period", "this_month")
            dashboard.default_period_id = (
                Period.browse(config.get("periodId") or 0).exists()
                if dashboard.default_period == "mystic_period"
                else Period
            )

    def _inverse_default_period(self):
        """Update default_config JSON when period selection changes."""
        for dashboard in self:
            config = dict(dashboard.default_config or {})
            config["period"] = dashboard.default_period
            if dashboard.default_period == "mystic_period":
                if not dashboard.default_period_id:
                    raise exceptions.ValidationError(
                        self.env._("Choose the predefined period to open with.")
                    )
                config["periodId"] = dashboard.default_period_id.id
            else:
                config.pop("periodId", None)
            dashboard.default_config = config

    @api.depends("item_ids")
    def _compute_widget_count(self):
        for dashboard in self:
            dashboard.widget_count = len(dashboard.item_ids)

    @api.depends(
        "layout_ids.sequence",
        "layout_ids.placement_ids.x",
        "layout_ids.placement_ids.y",
        "layout_ids.placement_ids.w",
        "layout_ids.placement_ids.h",
        "item_ids.sequence",
        "item_ids.size",
    )
    def _compute_layout_sketch(self):
        """The layout the dashboard opens on, or the flow until there is one,
        as boxes with the kind of widget in each."""
        for dashboard in self:
            layout = dashboard._opening_layout()
            if layout:
                placements = [
                    {"item_id": p.item_id.id, "x": p.x, "y": p.y, "w": p.w, "h": p.h}
                    for p in layout.placement_ids
                ]
            else:
                placements = dashboard._flow_placements()
            # item_ids leaves out inactive items, which the dashboard does
            # not show either
            kinds = {item.id: item._sketch_kind() for item in dashboard.item_ids}
            dashboard.layout_sketch = {
                "columns": LAYOUT_COLUMNS,
                "placements": [
                    {**placement, "kind": kinds[placement["item_id"]]}
                    for placement in placements
                    if placement["item_id"] in kinds
                ],
            }

    @api.depends("layout_ids.kind")
    def _compute_has_print_layout(self):
        for dashboard in self:
            dashboard.has_print_layout = bool(dashboard._get_layout("print"))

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

    def action_add_item(self, kind):
        """Open the form of a new widget of a kind, as the layout editor
        asks.

        :param kind: the `_dashboard_kind` of one of the models an item holds
        """
        self.ensure_one()
        Item = self.env["mystic.dashboard.item"]
        for model_name in Item._fields["item_model"].get_values(self.env):
            Widget = self.env[model_name]
            if Widget._dashboard_kind == kind:
                return Widget._dashboard_new_widget_action(self)
        raise UserError(self.env._("No widget of this kind can be added."))

    @api.depends("create_uid", "system", "editor_user_ids", "editor_group_ids")
    def _compute_can_edit(self):
        user = self.env.user
        admin = user.has_group("mystic_reports_dashboard.group_mystic_dashboard_admin")
        # Editor rights need the manager group, as the widget form does:
        # named in a group of editors, a viewer still only looks
        manager = user.has_group(
            "mystic_reports_dashboard.group_mystic_dashboard_manager"
        )
        for dashboard in self:
            editor = admin or (
                manager
                and (
                    dashboard.create_uid == user
                    or user in dashboard.editor_user_ids
                    or bool(dashboard.editor_group_ids & user.groups_id)
                )
            )
            dashboard.can_edit = editor and not dashboard.system
            dashboard.can_edit_layout = admin or dashboard.can_edit

    @api.depends("create_uid")
    def _compute_is_owner(self):
        """Check if current user is the owner of this dashboard"""
        for dashboard in self:
            dashboard.is_owner = dashboard.create_uid == self.env.user

    @api.onchange("visibility")
    def _onchange_visibility(self):
        """Clear sharing fields when visibility changes"""
        if self.visibility == "public":
            # Public dashboards don't need specific viewers
            self.viewer_user_ids = [(5, 0, 0)]
            self.viewer_group_ids = [(5, 0, 0)]

    @api.constrains(
        "visibility",
        "viewer_user_ids",
        "viewer_group_ids",
        "editor_user_ids",
        "editor_group_ids",
    )
    def _check_shared_has_viewers(self):
        """Shared dashboards should have at least one viewer or editor"""
        for dashboard in self:
            if dashboard.visibility == "shared" and not (
                dashboard.viewer_user_ids
                or dashboard.viewer_group_ids
                or dashboard.editor_user_ids
                or dashboard.editor_group_ids
            ):
                raise ValidationError(
                    self.env._(
                        "Shared dashboards must have at least one viewer "
                        "or editor user/group specified."
                    )
                )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        check_system_flag(records)
        return records

    def write(self, vals):
        """Prevent modification of system dashboards unless sequence"""
        if set(vals.keys()) == {"sequence"}:
            return super().write(vals)
        for dashboard in self:
            if dashboard.system and not self.env.su:
                raise UserError(self.env._("System dashboards cannot be modified."))
        result = super().write(vals)
        check_system_flag(self)
        return result

    @api.ondelete(at_uninstall=False)
    def _unlink_except_system(self):
        """Module data deletes its own dashboards, as superuser."""
        if not self.env.su and any(self.mapped("system")):
            raise UserError(self.env._("System dashboards cannot be deleted."))

    def unlink(self):
        """Delete the dashboards with the widgets no other dashboard holds:
        the database deletes their items without going through the items'
        unlink."""
        items = self.item_ids
        widget_ids = items._widget_ids_by_model()
        result = super().unlink()
        self.env["mystic.dashboard.item"]._unlink_unheld_widgets(widget_ids)
        return result

    def action_view_dashboard(self, params=None):
        """Open the dashboard.

        The action record rather than a dict: its path is what the URL shows.

        :param params: the client action's params, e.g. ``layout_mode``
        """
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id(
            "mystic_reports_dashboard.action_mystic_dashboard_open"
        )
        action.update(
            name=self.name,
            context={**self.env.context, "active_id": self.id},
            params=params or {},
        )
        return action

    def action_edit_layout(self):
        """Open the dashboard with its layout editor already open."""
        return self.action_view_dashboard(params={"layout_mode": True})

    def copy(self, default=None):
        """Copy the dashboard with copies of its items, archived ones too,
        of their widgets and of its layouts."""
        self.ensure_one()
        default = dict(default or {})
        default.setdefault("name", f"{self.name} (copy)")
        new_dashboard = super().copy(default)

        new_items = {}
        for item in self.item_ids:
            widget = item.item_ref and item.item_ref.exists()
            if not widget:
                continue
            new_widget = widget.with_context(from_dashboard_copy=True).copy()
            new_items[item] = item.copy(
                {"dashboard_id": new_dashboard.id, "item_id": new_widget.id}
            )

        for layout in self.layout_ids:
            layout.copy({"dashboard_id": new_dashboard.id})._copy_placements_from(
                layout, new_items
            )
        return new_dashboard
