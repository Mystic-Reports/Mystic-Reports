"""Dashboard widget model with cloning and archiving support."""

import logging

from odoo import api, exceptions, fields, models
from odoo.osv import expression
from odoo.tools import LazyTranslate

from .mystic_dashboard_widget_mixin import widget_query

_logger = logging.getLogger(__name__)
_lt = LazyTranslate(__name__)

CHART_TYPE_DISPLAY = {
    "bar": "Bar Chart",
    "line": "Line Chart",
    "pie": "Pie Chart",
}

TABLE_MODE_DISPLAY = {
    "simple": "Table",
    "pivot": "Pivot Table",
}


class MysticDashboardWidget(models.Model):
    """Dashboard widget model for data visualizations (charts and tables).

    Inherits all visualization logic from dataviz.widget.mixin.
    This model adds dashboard-specific fields, relationships, and cloning functionality.

    Supports cloning widgets with:
    - Smart naming with (copy) suffix
    - Full O2M record duplication (table columns, pivot dimensions/measures)
    - Archive/restore functionality with frontend placeholder
    """

    _name = "mystic.dashboard.widget"
    _inherit = [
        "dataviz.widget.mixin",
        "mystic.dashboard.widget.mixin",
        "mystic.dashboard.palette.mixin",
        "mystic.dashboard.period.mixin",
    ]
    _description = "Dashboard Visualization Widget"
    _order = "name,id"
    _dashboard_item_size = "2"
    _dashboard_data_key = "data"
    _dashboard_view_fields = [
        "name",
        "title",
        "note",
        "widget_type",
        "chart_type",
        "show_legend",
        "legend_position",
        "show_grid",
        "x_axis_label",
        "y_axis_label",
        "y_axis_decimals",
    ]

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    table_field_ids = fields.One2many(
        "mystic.dashboard.widget.table.field",
        "widget_id",
        string="Table Columns",
        copy=True,
        help="Column configuration for simple table widgets",
    )

    pivot_dimension_ids = fields.One2many(
        "mystic.dashboard.widget.pivot.dimension",
        "widget_id",
        string="Pivot Dimensions",
        copy=True,
        help="Row dimensions for hierarchical grouping in pivot tables",
    )

    title = fields.Char(
        help="Shown above the widget, its placeholders filled; empty, the "
        "name is shown. The name is what the widget is listed by.",
    )
    note = fields.Html(
        help="Shown under the widget, on screen and on paper: what the data "
        "includes, where it comes from, how to read it.",
    )

    pivot_measure_ids = fields.One2many(
        "mystic.dashboard.widget.pivot.measure",
        "widget_id",
        string="Pivot Measures",
        copy=True,
        help="Calculated measures for pivot table cells",
    )
    pivot_fills_dates = fields.Boolean(
        compute="_compute_pivot_fills_dates",
        help="Whether the pivot has a date it can show the empty intervals "
        "of: its column, or its only row dimension",
    )

    @api.depends("pivot_col_is_date_field", "pivot_dimension_ids.is_date_field")
    def _compute_pivot_fills_dates(self):
        for record in self:
            dimensions = record.pivot_dimension_ids
            record.pivot_fills_dates = record.pivot_col_is_date_field or (
                len(dimensions) == 1 and dimensions.is_date_field
            )

    # -------------------------------------------------------------------------
    # CRUD OVERRIDES
    # -------------------------------------------------------------------------

    @api.model
    def create_from_view(
        self,
        dashboard_id,
        name,
        model,
        view_type,
        domain,
        view_context,
        date_field=None,
    ):
        """A widget on a dashboard showing what a pivot or graph view shows,
        and the action opening its form, where the domain and the preview are
        adjusted before the dashboard is looked at.

        The view's state comes as the context keys the view itself puts in a
        favorite: ``pivot_row_groupby`` / ``pivot_column_groupby`` /
        ``pivot_measures`` or ``graph_groupbys`` / ``graph_measure`` /
        ``graph_mode`` / ``graph_stacked``. A measure is aggregated as its
        field declares, which is what the view showed.

        :param int dashboard_id: the dashboard the widget is put on
        :param str name: the widget's name
        :param str model: the records' model
        :param str view_type: ``pivot`` or ``graph``
        :param list domain: the records, as the view filtered them
        :param dict view_context: the view's own context keys (not ``context``:
            over RPC that name is the environment's)
        :param str date_field: the field of the view's active date filter;
            the widget follows the dashboard period on it instead, so the
            clauses on it are dropped from the domain
        :returns: the window action of the widget's form
        """
        dashboard = self.env["mystic.dashboard"].browse(dashboard_id)
        dashboard._check_editable()
        vals = {
            "name": name,
            "model_id": self.env["ir.model"]._get(model).id,
            "model_name": model,
            "domain": repr(self._domain_without_field(domain, date_field)),
            "date_field_id": (
                self.env["ir.model.fields"]._get(model, date_field).id
                if date_field
                else False
            ),
        }
        if view_type == "graph":
            vals.update(self._chart_vals_from_view(model, view_context))
        elif view_type == "pivot":
            vals.update(self._pivot_vals_from_view(model, view_context))
        else:
            raise exceptions.UserError(
                self.env._("A %s view cannot be put on a dashboard.", view_type)
            )
        widget = self.with_context(
            default_dashboard_id=dashboard.id,
            default_sequence=dashboard._get_next_sequence(),
        ).create(vals)
        return {
            "type": "ir.actions.act_window",
            "name": widget.name,
            "res_model": self._name,
            "res_id": widget.id,
            "views": [(False, "form")],
            "view_mode": "form",
            "target": "new",
        }

    @api.model
    def _domain_without_field(self, domain, field_name):
        """The domain without its clauses on the field, the operators around
        them resolved so that what is left reads as the user wrote it.

        A dropped clause counts as true, negated or not: ``&`` keeps its
        other operand, ``|`` is dropped whole.
        """
        if not field_name:
            return domain
        DROPPED = object()

        def resolve(terms):
            """One term of the prefix domain: (its value, the rest)."""
            term, rest = terms[0], terms[1:]
            if term == expression.NOT_OPERATOR:
                operand, rest = resolve(rest)
                if operand is DROPPED:
                    return DROPPED, rest
                return [expression.NOT_OPERATOR, *operand], rest
            if term in (expression.AND_OPERATOR, expression.OR_OPERATOR):
                left, rest = resolve(rest)
                right, rest = resolve(rest)
                if DROPPED in (left, right):
                    if term == expression.OR_OPERATOR:
                        return DROPPED, rest
                    return (right if left is DROPPED else left), rest
                return [term, *left, *right], rest
            if term[0] == field_name:
                return DROPPED, rest
            return [tuple(term)], rest

        normalized = expression.normalize_domain(domain)
        if not normalized:
            return []
        result, _ = resolve(normalized)
        return [] if result is DROPPED else result

    @api.model
    def _chart_vals_from_view(self, model, context):
        groupbys = context.get("graph_groupbys") or []
        if not groupbys:
            raise exceptions.UserError(
                self.env._(
                    "Group the graph by a field first: that is the chart's axis."
                )
            )
        if len(groupbys) > 2:
            raise exceptions.UserError(
                self.env._(
                    "A chart has an axis and one series: group by two fields at most."
                )
            )
        x_field, x_interval = self._split_groupby_spec(groupbys[0])
        vals = {
            "widget_type": "chart",
            "chart_type": context.get("graph_mode") or "bar",
            "x_axis_field_id": self.env["ir.model.fields"]._get(model, x_field).id,
            "x_axis_interval": x_interval,
            "show_stacked": bool(context.get("graph_stacked")) and len(groupbys) == 2,
        }
        if len(groupbys) == 2:
            series_field, series_interval = self._split_groupby_spec(groupbys[1])
            vals["series_field_id"] = (
                self.env["ir.model.fields"]._get(model, series_field).id
            )
            vals["series_interval"] = series_interval
        measure, aggregation = self._measure_from_view(
            model, context.get("graph_measure")
        )
        vals["y_axis_aggregation"] = aggregation
        vals["y_axis_measure_id"] = measure
        return vals

    @api.model
    def _pivot_vals_from_view(self, model, context):
        rows = context.get("pivot_row_groupby") or []
        cols = context.get("pivot_column_groupby") or []
        if not rows:
            raise exceptions.UserError(
                self.env._("Group the pivot's rows by a field first.")
            )
        if len(cols) > 1:
            raise exceptions.UserError(
                self.env._(
                    "A pivot table has one column field: group the columns by one field."
                )
            )
        fields_of = self.env["ir.model.fields"]
        vals = {
            "widget_type": "table",
            "table_mode": "pivot",
            "pivot_dimension_ids": [],
            "pivot_measure_ids": [],
        }
        for sequence, spec in enumerate(rows, start=1):
            field_name, interval = self._split_groupby_spec(spec)
            vals["pivot_dimension_ids"].append(
                (
                    0,
                    0,
                    {
                        "sequence": sequence,
                        "field_id": fields_of._get(model, field_name).id,
                        "date_granularity": interval,
                    },
                )
            )
        if cols:
            field_name, interval = self._split_groupby_spec(cols[0])
            vals["pivot_col_field_id"] = fields_of._get(model, field_name).id
            vals["pivot_col_date_granularity"] = interval
        for sequence, measure_name in enumerate(
            context.get("pivot_measures") or ["__count"], start=1
        ):
            measure, aggregation = self._measure_from_view(model, measure_name)
            vals["pivot_measure_ids"].append(
                (
                    0,
                    0,
                    {
                        "sequence": sequence,
                        "field_id": measure,
                        "aggregation": aggregation,
                    },
                )
            )
        return vals

    @api.model
    def _split_groupby_spec(self, spec):
        """``field:interval`` into (field, interval); the interval may be empty."""
        field_name, _, interval = spec.partition(":")
        return field_name, interval or False

    @api.model
    def _measure_from_view(self, model, measure_name):
        """(field id, aggregation) for a view's measure: the count, or a field
        with the aggregator it declares."""
        if not measure_name or measure_name == "__count":
            return False, "count"
        aggregator = self.env[model]._fields[measure_name].aggregator
        return (
            self.env["ir.model.fields"]._get(model, measure_name).id,
            aggregator if aggregator in ("sum", "avg", "min", "max") else "sum",
        )

    @api.constrains(
        "model_id",
        "widget_type",
        "chart_type",
        "x_axis_field_id",
        "x_axis_interval",
        "y_axis_measure_id",
        "y_axis_aggregation",
        "series_field_id",
    )
    def _check_chart_config(self):
        for record in self:
            record._validate_chart_config()

    @api.constrains(
        "model_id",
        "widget_type",
        "table_mode",
        "table_field_ids",
        "pivot_dimension_ids",
        "pivot_measure_ids",
    )
    def _check_table_config(self):
        for record in self:
            record._validate_table_config()

    def copy_data(self, default=None):
        """A legacy period type is copied as the period that replaced it."""
        vals_list = super().copy_data(default)
        legacy_mapping = {
            "day": "today",
            "week": "this_week",
            "month": "this_month",
            "year": "this_year",
        }
        for vals in vals_list:
            if vals.get("period_type") in legacy_mapping:
                vals["period_type"] = legacy_mapping[vals["period_type"]]
        return vals_list

    # -------------------------------------------------------------------------
    # ON A DASHBOARD
    # -------------------------------------------------------------------------

    def _dashboard_view_data(self, palette):
        return {
            **super()._dashboard_view_data(palette),
            "palette": self._chart_palette(palette),
        }

    def _dashboard_placeholder_values(self, dashboard, now=None):
        """The period of its figures, which may be its own."""
        # Without a date field the period filters none of its records
        if not self.sudo().date_field_id:
            return dashboard._placeholder_values(None, "", now)
        return dashboard._placeholder_values(
            self._period_bounds(),
            self._period_name(self._period_config()),
            now,
        )

    def _dashboard_preview_data(self, dashboard):
        if not self.model_id:
            return {"error": "Model is required for preview"}
        # A table previews its first rows only
        self.max_records = min(self.max_records or 5, 5)
        return {
            **super()._dashboard_preview_data(dashboard),
            "palette": self._chart_palette(dashboard._palette()),
        }

    def _dashboard_drilldown_action(self, target):
        """A pivot table's cell (``row_values``, ``col_value``,
        ``measure_idx``), or a chart's point (``x_value``, ``series_value``)."""
        self.env[self.model_name].check_access("read")
        if self.widget_type == "table":
            return self.get_cell_drilldown_action(
                target["row_values"],
                target.get("col_value"),
                target.get("measure_idx", 0),
            )
        return self.get_chart_drilldown_action(
            target["x_value"], target.get("series_value")
        )

    # No environment to translate with where a method is declared
    # pylint: disable-next=prefer-env-translation
    @widget_query(on_error=_lt("Opening the dataset failed"))
    def dashboard_dataset(self):
        """The action opening every record the widget is drawn from, for the
        dashboard period it is shown for."""
        self.env[self.model_name].check_access("read")
        return self.get_dataset_action()

    def _dashboard_type_label(self):
        if self.widget_type == "chart":
            return CHART_TYPE_DISPLAY.get(self.chart_type, "Chart")
        if self.widget_type == "table":
            return TABLE_MODE_DISPLAY.get(self.table_mode, "Table")
        return super()._dashboard_type_label()

    def _dashboard_sketch_kind(self):
        if self.widget_type == "table":
            return "table"
        return "line" if self.chart_type == "line" else "bar"

    def _dashboard_min_size(self):
        # A table scrolls inside its box, so a header and a line or two is a
        # usable table
        if self.widget_type == "table":
            return (4, 2)
        return super()._dashboard_min_size()

    def _dashboard_default_height(self, size):
        if self.widget_type == "table":
            return 6
        return super()._dashboard_default_height(size)

    # -------------------------------------------------------------------------
    # HELPER METHODS
    # -------------------------------------------------------------------------

    def get_widget_data(self):
        """Return widget data for frontend rendering.

        Overrides parent to return placeholder data for archived widgets.

        :return: Widget configuration and data
        :rtype: dict
        """
        self.ensure_one()

        # Return placeholder for archived widgets
        if not self.active:
            return {
                "id": self.id,
                "is_deleted": True,
                "widget_type": "deleted",
                "name": self.name,
            }

        return super().get_widget_data()

    # -------------------------------------------------------------------------
    # ACTIONS
    # -------------------------------------------------------------------------

    def action_convert_to_filter(self):
        """Open a new filter holding the widget's domain."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Convert to Filter"),
            "res_model": "mystic.filter",
            "views": [
                (
                    self.env.ref(
                        "mystic_reports_dashboard.mystic_filter_view_form_convert"
                    ).id,
                    "form",
                )
            ],
            "target": "new",
            "context": {
                "default_model_id": self.model_id.id,
                "default_domain": self.domain,
                "mystic_filter_convert_widget_id": self.id,
            },
        }
