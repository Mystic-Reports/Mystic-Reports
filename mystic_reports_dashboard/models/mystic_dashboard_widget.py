"""The dashboard's chart and table widget."""

from odoo import api, exceptions, fields, models
from odoo.osv import expression
from odoo.tools import LazyTranslate

from ..tools.drilldown import drilldown_action
from .mystic_dashboard_widget_mixin import widget_query

_lt = LazyTranslate(__name__)


class MysticDashboardWidget(models.Model):
    """A chart, a simple table or a pivot table of a model's records, on a
    dashboard.

    This file holds what every type shares: the widget's type, a helper for
    the types' checks, and what the dashboard asks of a widget (its data,
    the records behind its figures, its dataset), handed to each type's own
    code. A type's code extends this model in a file of
    its own, which holds its configuration (fields, onchanges, checks), its
    figures, and its part of what the dashboard asks: the chart
    (``mystic_dashboard_widget_chart``), what both tables share
    (``mystic_dashboard_widget_table``), the simple table
    (``mystic_dashboard_widget_table_simple``), the pivot table
    (``mystic_dashboard_widget_table_pivot``), and what the chart and the
    pivot share of their slots (``mystic_dashboard_widget_slots``). A method
    of one type is prefixed with it: ``_chart_``, ``_table_`` for both
    tables, ``_table_simple_``, ``_table_pivot_``; a shared one has no
    prefix.
    """

    _name = "mystic.dashboard.widget"
    _inherit = [
        "mystic.domain.builder.mixin",
        "mystic.field.helper.mixin",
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

    name = fields.Char(required=True, index=True)
    sequence = fields.Integer(default=10, index=True)

    # Switching widget type or table mode keeps the other configuration: the
    # form hides it, validation only checks the active one, and a switch is
    # often made just to compare, then undone
    widget_type = fields.Selection(
        [
            ("chart", "Chart"),
            ("table", "Data Table"),
        ],
        default="chart",
        required=True,
        index=True,
    )

    widget_display_name = fields.Char(
        string="Type",
        compute="_compute_widget_display_name",
        store=False,
    )

    # -------------------------------------------------------------------------
    # COMPUTES, ONCHANGES AND CHECKS
    # -------------------------------------------------------------------------

    @api.depends("widget_type", "chart_type", "table_mode")
    def _compute_widget_display_name(self):
        for record in self:
            if record.widget_type == "chart" and record.chart_type:
                record.widget_display_name = dict(
                    record._fields["chart_type"].selection
                ).get(record.chart_type, "")
            elif record.widget_type == "table" and record.table_mode:
                record.widget_display_name = dict(
                    record._fields["table_mode"].selection
                ).get(record.table_mode, "")
            else:
                record.widget_display_name = dict(
                    record._fields["widget_type"].selection
                ).get(record.widget_type, "")

    @api.onchange("model_id")
    def _onchange_model_id(self):
        """The date field is the old model's. Each type resets its own fields,
        whichever type is active."""
        self.date_field_id = False

    def _validate_groupable_fields(self, field_roles):
        """Refuse a group-by field the widget cannot group by, whichever type
        is active.

        The selectors' domains keep the form to groupable fields; this keeps
        the same guarantee for a write from elsewhere (RPC, import).

        :param field_roles: (field name, role) pairs, the role as the message
            names the field
        """
        for record in self:
            record_sudo = record.sudo()
            groupable = record_sudo.groupable_field_ids
            for fname, role in field_roles:
                field_rec = record_sudo[fname]
                if field_rec and field_rec not in groupable:
                    raise exceptions.ValidationError(
                        self.env._(
                            "Field '%(field)s' cannot be used as the %(role)s field: "
                            "it must be a stored field, or a related/inherited field "
                            "with compute_sudo enabled.",
                            field=field_rec.field_description,
                            role=role,
                        )
                    )

    # -------------------------------------------------------------------------
    # DATA
    # -------------------------------------------------------------------------

    @api.private
    def get_widget_data(self):
        """The widget's data, as its type computes them.

        :raise NotImplementedError: for a type nothing computes; an addon
            adding a type computes its own and leaves the others to
            ``super()``
        """
        self.ensure_one()
        if self.widget_type == "chart":
            return self._chart_data()
        if self.widget_type == "table":
            return self._table_data()
        raise NotImplementedError(f"No data for widget type {self.widget_type!r}")

    # -------------------------------------------------------------------------
    # FROM A VIEW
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

    # -------------------------------------------------------------------------
    # CRUD OVERRIDES
    # -------------------------------------------------------------------------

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
        view_type, view_context, slots = self._dataset_view()
        # Listed only draws the widget from the listed records alone; the
        # other policies draw it from every record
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
        """The view type and the context keys that lay it out like the widget,
        and the slots the widget groups its records by, as its type chooses
        them.

        :returns: (view type, context, slots)
        :raise NotImplementedError: for a type no view is chosen for
        """
        if self.widget_type == "chart":
            return self._chart_dataset_view()
        if self.widget_type == "table":
            return self._table_dataset_view()
        raise NotImplementedError(
            f"No dataset view for widget type {self.widget_type!r}"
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
