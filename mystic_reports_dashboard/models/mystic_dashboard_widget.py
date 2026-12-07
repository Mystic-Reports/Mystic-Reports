"""The dashboard's chart and table widget."""

from odoo import api, exceptions, fields, models
from odoo.osv import expression
from odoo.tools import LazyTranslate

from odoo.addons.mystic_reports_dataviz.tools.drilldown import (
    drilldown_action,
    group_domain,
)

from .mystic_dashboard_widget_mixin import widget_query

_lt = LazyTranslate(__name__)


class MysticDashboardWidget(models.Model):
    """A chart or a table on a dashboard: dataviz's widget, which configures
    it and computes its figures, with what the dashboard asks of it, the
    records behind its figures included (drill-down, dataset)."""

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
    _dashboard_kind = "data"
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
            vals.update(self._table_pivot_vals_from_view(model, view_context))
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
    def _table_pivot_vals_from_view(self, model, context):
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
            record._chart_validate_config()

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
            record._table_validate_config()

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

    def _palette_for(self, dashboard_palette):
        """The palette this widget is drawn with.

        A pivot colour scale with no palette of its own takes
        Red-Yellow-Green. A chart palette keeps categories apart; it is not
        a gradient from a small figure to a large one.
        """
        self.ensure_one()
        if (
            self.widget_type == "table"
            and self.table_mode == "pivot"
            and self.pivot_color_scale != "none"
            and not self.palette_id
        ):
            return self.env.ref("mystic_reports_dashboard.palette_red_yellow_green")
        return dashboard_palette

    def _dashboard_view_data(self, palette):
        return {
            **super()._dashboard_view_data(palette),
            "palette": self._chart_palette(self._palette_for(palette)),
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
            raise exceptions.UserError(self.env._("Model is required for preview"))
        # A table previews its first rows only
        self.max_records = min(self.max_records or 5, 5)
        return {
            **super()._dashboard_preview_data(dashboard),
            "palette": self._chart_palette(self._palette_for(dashboard._palette())),
        }

    def _dashboard_drilldown_action(self, target):
        """The widget's records in the group clicked, each value as the
        widget's data carry it (`group_domain`): a chart's point
        (``x_value``, ``series_value``) or a pivot table's cell
        (``row_values``, ``col_value``, ``measure_idx``). Any other type,
        the simple table included, has nothing to open (``super()``)."""
        if self.widget_type == "chart":
            clicked = self._chart_drilldown_domain(target)
        elif self.widget_type == "table" and self.table_mode == "pivot":
            clicked = self._table_pivot_drilldown_domain(target)
        else:
            return super()._dashboard_drilldown_action(target)
        return drilldown_action(
            self.env,
            self.model_name,
            expression.AND([self._build_domain(), clicked]),
            self.name,
        )

    def _table_pivot_drilldown_domain(self, target):
        """The records of a pivot table's cell, as its measure counts them."""
        settings = self._table_pivot_settings()
        # A subtotal's row carries the values of its outer dimensions only
        clicked = list(zip(settings.rows, target["row_values"], strict=False))
        if settings.column and target.get("col_value") is not None:
            clicked.append((settings.column, target["col_value"]))
        domains = [group_domain(slot.field_name, value) for slot, value in clicked]
        measure_idx = target.get("measure_idx", 0)
        # A measure with a condition opens the records it matches
        if 0 <= measure_idx < len(settings.measures):
            domains.append(settings.measures[measure_idx].condition or [])
        return expression.AND(domains)

    def _chart_drilldown_domain(self, target):
        """The records of a chart's point: its group on the axis and, of a
        chart in series, its series'."""
        settings = self._chart_settings()
        clicked = [(settings.axis, target["x_value"])]
        if settings.series:
            clicked.append((settings.series, target.get("series_value")))
        return expression.AND(
            [
                group_domain(slot.field_name, value)
                for slot, value in clicked
                if value is not None
            ]
        )

    # No environment to translate with where a method is declared
    # pylint: disable-next=prefer-env-translation
    @widget_query(on_error=_lt("Opening the dataset failed"))
    def dashboard_dataset(self):
        """The action opening every record the widget is drawn from, for the
        dashboard period it is shown for, in the view closest to the widget:
        a chart as a graph grouped as the chart is, a pivot table as a pivot
        with its rows, column and measures, a simple table as a list
        (`_dataset_view`).

        A starting point rather than a copy: Odoo aggregates a field with
        the field's own aggregator, and has no top N, display fields, shares
        or measure conditions.
        """
        view_type, view_context = self._dataset_view()
        # Listed only draws the widget from the listed records alone; the
        # other policies draw it from every record
        if view_type == "pivot":
            slots = self._table_pivot_settings().slots
        elif view_type == "graph":
            slots = self._chart_settings().slots
        else:
            slots = []
        domain = expression.AND(
            [
                self._build_domain(),
                [
                    (slot.field_name, "in", slot.listed_values)
                    for slot in slots
                    if slot.groups_policy == "listed"
                ],
            ]
        )
        return drilldown_action(
            self.env,
            self.model_name,
            domain,
            self.name,
            view_type=view_type,
            view_context=view_context,
        )

    def _dataset_view(self):
        """The view type and the context keys that lay it out like the widget.

        :returns: (view type, context)
        :raise NotImplementedError: for a type no view is chosen for
        """
        if self.widget_type == "chart":
            settings = self._chart_settings()
            context = {
                "graph_mode": settings.chart_type,
                "graph_groupbys": [slot.groupby for slot in settings.slots],
            }
            if settings.measure.aggregation != "count":
                context["graph_measure"] = settings.measure.field_name
            return "graph", context
        if self.widget_type == "table" and self.table_mode == "pivot":
            settings = self._table_pivot_settings()
            return "pivot", {
                "pivot_row_groupby": [slot.groupby for slot in settings.rows],
                "pivot_column_groupby": (
                    [settings.column.groupby] if settings.column else []
                ),
                "pivot_measures": [measure.field_name for measure in settings.measures],
            }
        if self.widget_type == "table" and self.table_mode == "simple":
            return "list", {}
        raise NotImplementedError(
            f"No dataset view for widget type {self.widget_type!r}, "
            f"table mode {self.table_mode!r}"
        )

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
