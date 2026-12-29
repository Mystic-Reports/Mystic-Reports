"""Common mixin for dashboard widget models."""

import functools
import logging

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import LazyTranslate, is_html_empty

_logger = logging.getLogger(__name__)
_lt = LazyTranslate(__name__)


def widget_query(on_error):
    """Make a widget's method one the dashboard view reads through.

    The method takes one more keyword, ``period``: the dashboard period, as
    `_dashboard_period_context` takes it, None without one. It is called with
    that period in its context, on the widget or, for a method of the model,
    on the model. What goes wrong is answered as ``{"error": message}``
    instead of raised: a widget that is gone; a ``UserError``, a refusal
    included, as its message, which tells the user why; anything else, a
    failure they can do nothing about, as ``on_error`` alone, its cause
    logged: its text is not theirs to read, and may quote the database.

    Only for a method that writes nothing: an error answered is a
    transaction committed, and the call may be given a read-only cursor
    (`api.readonly`).

    :param on_error: what failed, as the user reads it
    """

    def decorator(method):
        @api.readonly
        @functools.wraps(method)
        def wrapper(self, *args, period=None, **kwargs):
            widget = self
            # Called with ids: on the one widget they name
            if self.ids:
                widget = self.exists()
                if not widget:
                    return {"error": self.env._("Widget not found")}
            try:
                if self.ids:
                    widget.ensure_one()
                context = self.env[
                    "mystic.dashboard.period.mixin"
                ]._dashboard_period_context(period)
                return method(widget.with_context(**context), *args, **kwargs)
            except UserError as e:
                # An answer, not a failure to log
                return {"error": str(e)}
            except Exception:
                _logger.error("%s failed", method.__qualname__, exc_info=True)
                return {"error": str(on_error)}

        return wrapper

    return decorator


def check_system_flag(records):
    """Only module data, loaded as superuser, marks a record as system: a
    system record is locked against everyone else, so whoever could set the
    flag could lock others out of a dashboard. The records are checked as
    saved: a default from the context sets the flag as well as a value does."""
    if not records.env.su and any(records.mapped("system")):
        raise UserError(records.env._("Only module data can mark a record as system."))


def drop_blank_note(vals):
    """Store no note rather than the empty paragraph an editor leaves
    behind when its text is deleted: a note that is there is drawn under the
    widget and takes a line."""
    if "note" in vals and is_html_empty(vals["note"]):
        vals["note"] = False


class MysticDashboardWidgetMixin(models.AbstractModel):
    """What every kind of widget on a dashboard is: its name, title and note,
    how it is listed, placed, copied and guarded, and what the dashboard
    view asks of it.

    Each model is one kind of widget and names it (`_dashboard_kind`). A
    kind with data of its own gives ``get_widget_data()``: the widget's data
    as its component draws them, a dict, for the dashboard period the
    context carries; a widget that cannot be drawn as it is raises a
    ``UserError`` saying why. The dashboard view reads it
    (`dashboard_data`), and so do a print and a preview. It is not declared
    here: declared, it would stand in front of the one a model takes from
    another mixin. It is marked ``@api.private``: called from outside, it
    would answer without `widget_query`'s checks.
    """

    _name = "mystic.dashboard.widget.mixin"
    _description = "Dashboard Widget Common Functionality"

    # The width of the item a widget gets when created from a dashboard
    _dashboard_item_size = "4"
    # The kind the dashboard view draws the widget as (`_kind`), by which its
    # component is found. With the widget's id it is the key its data, its
    # print snapshot's and its placeholders' text go by ("<kind>_<id>")
    _dashboard_kind = None
    # Whether the dashboard view reads the widget's data apart from the
    # widget (`get_widget_data`); otherwise it comes with its content
    _dashboard_has_data = True
    # The fields the dashboard view draws a widget's box from
    _dashboard_view_fields = ["name", "title", "note"]
    # The fields whose text may hold placeholders, filled on the dashboard
    _dashboard_text_fields = ["title", "note"]

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    name = fields.Char(required=True, index=True)
    title = fields.Char(
        help="Shown above the widget, its placeholders filled; empty, the "
        "name is shown. The name is what the widget is listed by.",
    )
    note = fields.Html(
        help="Shown under the widget, on screen and on paper: what the data "
        "includes, where it comes from, how to read it.",
    )

    system = fields.Boolean(
        default=False,
        index=True,
        copy=False,
        help="System widgets cannot be edited or deleted by users",
    )

    # -------------------------------------------------------------------------
    # ON A DASHBOARD
    # -------------------------------------------------------------------------

    @api.model
    def _dashboard_new_widget_action(self, dashboard):
        """The action opening the form of a new widget of this kind on a
        dashboard; its item is made with it, from the context.

        :param dashboard: the mystic.dashboard record
        """
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Add Widget"),
            "res_model": self._name,
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_dashboard_id": dashboard.id,
                "default_sequence": dashboard._get_next_sequence(),
                "default_name": "New Widget",
            },
        }

    def _dashboard_view_data(self, palette):
        """What the dashboard view draws the widget from: its values, the
        kind it is drawn as (``_kind``) and its model (``_model``), which
        its data and drill-downs are asked of. With them its last save
        (``write_date``): the view drops the data it read before it, which
        may not fit the widget as it is now.

        :param palette: the palette of the dashboard's charts
        """
        self.ensure_one()
        return {
            **self.read([*self._dashboard_view_fields, "write_date"])[0],
            "_kind": self._dashboard_kind,
            "_model": self._name,
        }

    def _dashboard_placeholder_values(self, dashboard, now=None):
        """The placeholders' text for the widget's title and note: by
        default the dashboard period's, which the context carries.

        :param dashboard: the dashboard it is shown on, or an empty recordset
        """
        # The period this widget is drawn for: its own context's (a preview
        # is given a dashboard whose context carries none)
        return dashboard.with_env(self.env)._period_placeholder_values(now)

    def _dashboard_preview_data(self, dashboard):
        """What the widget form's preview draws for this widget, unsaved: its
        data, and the placeholders' text for its title and note, for the
        dashboard period the context carries.

        :param dashboard: the dashboard it is on, or an empty recordset
        """
        self.ensure_one()
        return {
            **self.get_widget_data(),
            "placeholders": self._dashboard_placeholder_values(dashboard),
        }

    # -------------------------------------------------------------------------
    # CALLED BY THE DASHBOARD VIEW
    # -------------------------------------------------------------------------
    # Whatever goes wrong is answered as ``{"error": message}``, which the
    # view shows in the widget's place (`widget_query`).

    # No environment to translate with where a method is declared
    # pylint: disable-next=prefer-env-translation
    @widget_query(on_error=_lt("Failed to load widget data"))
    def dashboard_data(self):
        """The widget's data, as the dashboard view draws it."""
        return self.get_widget_data()

    # No environment to translate with where a method is declared
    # pylint: disable-next=prefer-env-translation
    @widget_query(on_error=_lt("Drill-down failed"))
    def dashboard_drilldown(self, target):
        """The action opening the records behind what was clicked on the
        widget, for the period it is shown for.

        :param target: dict, what was clicked, as the widget's kind names it
            (`_dashboard_drilldown_action`)
        """
        return self._dashboard_drilldown_action(target)

    def _dashboard_drilldown_action(self, target):
        """The drill-down of this kind of widget: an ir.actions.act_window
        as a dict. It refuses a user who may not read the records' model.

        :raise UserError: when there is nothing to open
        """
        raise UserError(self.env._("This widget has no records to open"))

    @api.model
    # pylint: disable-next=prefer-env-translation
    @widget_query(on_error=_lt("Preview failed"))
    def dashboard_preview(self, config):
        """What the widget form's preview draws for an unsaved widget, for
        the dashboard period given, or the widget's own without one.

        :param config: the widget as its form holds it, with the saved
            widget's id as ``widget_id``
        """
        widget_id = config.pop("widget_id", None)
        # An in-memory record, drawn as on the dashboard it is on
        return self.new(config)._dashboard_preview_data(
            self._preview_dashboard(widget_id)
        )

    @api.model
    def _preview_dashboard(self, widget_id):
        """The dashboard whose palette a saved widget's preview takes: the
        one the widget is on, when it is on exactly one."""
        dashboards = (
            self.env["mystic.dashboard.item"]
            .search([("item_model", "=", self._name), ("item_id", "=", widget_id or 0)])
            .dashboard_id
        )
        return dashboards if len(dashboards) == 1 else dashboards.browse()

    # Asked of an empty record too, for an item whose widget is gone

    def _dashboard_sketch_kind(self):
        """What a sketch of the dashboard draws the widget as: "bar", "line",
        "number", "table" or "text"."""
        return "bar"

    def _dashboard_min_size(self):
        """Smallest placement, as (width, height) in cells, that stays
        readable: a chart needs the room to draw."""
        return (4, 4)

    def _dashboard_default_width(self, size):
        """Cells a freshly placed widget takes horizontally.

        :param int size: its width in the flow, in quarters of the grid
        """
        return size * 3

    def _dashboard_default_height(self, size):
        """Cells a freshly placed widget takes vertically.

        :param int size: its width in the flow, in quarters of the grid
        """
        # A chart's flow height, 300px plus 100px per quarter of width, in
        # rows of 44px with 12px between them
        return -(-(300 + 100 * (size - 1) + 12) // 56)

    # -------------------------------------------------------------------------
    # CRUD OVERRIDES
    # -------------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        """Create the widgets; made from a dashboard (``default_dashboard_id``
        in the context), each gets its item there."""
        for vals in vals_list:
            drop_blank_note(vals)
        records = super().create(vals_list)
        check_system_flag(records)

        dashboard_id = self.env.context.get("default_dashboard_id")
        if dashboard_id:
            self.env["mystic.dashboard.item"].create(
                [
                    {
                        "dashboard_id": dashboard_id,
                        "item_model": self._name,
                        "item_id": record.id,
                        "sequence": self.env.context.get("default_sequence", 10),
                        "size": self._dashboard_item_size,
                    }
                    for record in records
                ]
            )
        return records

    def write(self, vals):
        """Prevent modification of system widgets"""
        drop_blank_note(vals)
        self.env["mystic.dashboard.item"]._check_widgets_editable(self)
        for widget in self:
            if widget.system and not self.env.su:
                raise UserError(self.env._("System widgets cannot be modified."))
        result = super().write(vals)
        check_system_flag(self)
        return result

    @api.ondelete(at_uninstall=False)
    def _unlink_except_system(self):
        """Module data deletes its own widgets, as superuser."""
        self.env["mystic.dashboard.item"]._check_widgets_editable(self)
        if not self.env.su and any(self.mapped("system")):
            raise UserError(self.env._("System widgets cannot be deleted."))

    def unlink(self):
        """Delete the widgets with the items holding them, on every
        dashboard: an item without its widget would stay on its dashboard,
        skipped at each load.

        The items as superuser: who may delete a widget may edit one of its
        dashboards (_unlink_except_system), and on the others it is gone
        either way.
        """
        items = (
            self.env["mystic.dashboard.item"]
            .sudo()
            .search([("item_model", "=", self._name), ("item_id", "in", self.ids)])
        )
        result = super().unlink()
        # After the widgets: deleting items deletes the widgets no item holds,
        # and these are gone by then
        items.unlink()
        return result

    def copy_data(self, default=None):
        """A copy is named "<name> copy"; copied with its dashboard, a widget
        keeps its name."""
        vals_list = super().copy_data(default)
        if "name" not in (default or {}) and not self.env.context.get(
            "from_dashboard_copy"
        ):
            for widget, vals in zip(self, vals_list, strict=True):
                vals["name"] = f"{widget.name} copy"
        return vals_list
