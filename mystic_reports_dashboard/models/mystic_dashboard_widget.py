"""The dashboard's chart, figure and table widget."""

from odoo import api, exceptions, fields, models
from odoo.osv import expression
from odoo.tools import LazyTranslate

from odoo.addons.mystic_reports_utils.models.mystic_period import previous_bounds

from ..tools.drilldown import drilldown_action
from .mystic_dashboard_widget_mixin import widget_query

_lt = LazyTranslate(__name__)


class MysticDashboardWidget(models.Model):
    """A chart, a big number, a simple table or a pivot table of a model's
    records, on a dashboard.

    This file holds what every type shares: the widget's type, the checks
    of a field the types group by or aggregate, and what the dashboard asks
    of a widget (its data, the records behind its figures, its dataset),
    with no type's answer. A type's code extends this model in a file of its
    own, which holds its configuration (fields, onchanges, checks), its
    figures, and its answers to what the dashboard asks: each answers for
    its own type and leaves any other to ``super()``. The files: the chart
    (``mystic_dashboard_widget_chart``), the big number
    (``mystic_dashboard_widget_number``), what both tables share
    (``mystic_dashboard_widget_table``), the simple table
    (``mystic_dashboard_widget_table_simple``), the pivot table
    (``mystic_dashboard_widget_table_pivot``), and what the chart and the
    pivot share of their slots (``mystic_dashboard_widget_slots``). A method
    of one type is prefixed with it: ``_chart_``, ``_number_``, ``_table_`` for
    both tables, ``_table_simple_``, ``_table_pivot_``; a shared one has no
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
        "bar_orientation",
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

    sequence = fields.Integer(default=10, index=True)

    # Switching widget type or table mode keeps the other configuration: the
    # form hides it, validation only checks the active one, and a switch is
    # often made just to compare, then undone
    widget_type = fields.Selection(
        [
            ("chart", "Chart"),
            ("number", "Big Number"),
            ("table", "Data Table"),
        ],
        default="chart",
        required=True,
        index=True,
    )

    # -------------------------------------------------------------------------
    # ONCHANGES AND CHECKS
    # -------------------------------------------------------------------------

    @api.onchange("model_id")
    def _onchange_model_id(self):
        """The date field is the old model's. Each type resets its own fields,
        whichever type is active."""
        self.date_field_id = False

    # The selectors' domains keep the form to the fields below; these checks
    # keep the same guarantee for a write from elsewhere (RPC, import), and
    # are made whichever type is active

    def _validate_groupable(self, field, role):
        """Refuse a field the widget cannot group its records by.

        :param field: an ``ir.model.fields`` record, or an empty one
        :param str role: what the field is for, as the message names it
        """
        self.ensure_one()
        if field and field not in self.sudo().groupable_field_ids:
            raise exceptions.ValidationError(
                self.env._(
                    "Field '%(field)s' cannot be used as the %(role)s field: "
                    "it must be a stored field, or a related/inherited field "
                    "with compute_sudo enabled.",
                    field=field.field_description,
                    role=role,
                )
            )

    def _validate_aggregatable(self, field):
        """Refuse a measure field the widget cannot aggregate.

        :param field: an ``ir.model.fields`` record, or an empty one
        """
        self.ensure_one()
        if field and field not in self.sudo().aggregatable_field_ids:
            raise exceptions.ValidationError(
                self.env._(
                    "Field '%(field)s' cannot be used as a measure: it must be a "
                    "stored or compute_sudo related numeric field.",
                    field=field.field_description,
                )
            )

    def _validate_distinct_countable(self, field):
        """Refuse a field whose different records the widget cannot count.

        :param field: an ``ir.model.fields`` record, or an empty one
        """
        # Counted in SQL as a groupby is read: stored, or related with
        # compute_sudo
        self._validate_groupable(field, self.env._("Distinct Count"))
        if field and field.ttype != "many2one":
            raise exceptions.ValidationError(
                self.env._(
                    "A distinct count counts the records a Many2one "
                    "field refers to; %(field)s is a %(type)s field.",
                    field=field.field_description,
                    type=field.ttype,
                )
            )

    # -------------------------------------------------------------------------
    # DATA
    # -------------------------------------------------------------------------

    def _compared_bounds(self, period):
        """The period a figure of the widget is compared with, half-open, in
        the user's timezone; ``None`` when the widget is shown for no period
        to count it from.

        :param period: the ``mystic.period`` compared with, or an empty one
            for the period just before
        """
        bounds = self._period_bounds()
        if not bounds:
            return None
        # A month is compared with the month before, not with as many days
        # before it
        return (
            period.get_bounds(bounds)
            if period
            else previous_bounds(bounds, calendar_months=True)
        )

    @api.private
    def get_widget_data(self):
        """The widget's data, as its type computes them.

        :raise NotImplementedError: for a type nothing computes
        """
        self.ensure_one()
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
        ``graph_mode`` / ``graph_stacked``. A measure is aggregated as the
        view showed it: as its field declares, and a many2one by its distinct
        records, which only a pivot table counts.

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
        """(field id, aggregation) for a view's measure: the count, a
        many2one's distinct records, which is how the views count it, or a
        field with the aggregator it declares."""
        if not measure_name or measure_name == "__count":
            return False, "count"
        field = self.env[model]._fields[measure_name]
        if field.type == "many2one":
            aggregation = "count_distinct"
        elif field.aggregator in ("sum", "avg", "min", "max"):
            aggregation = field.aggregator
        else:
            aggregation = "sum"
        return self.env["ir.model.fields"]._get(model, measure_name).id, aggregation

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
            raise exceptions.UserError(self.env._("Model is required for preview"))
        return {
            **super()._dashboard_preview_data(dashboard),
            "palette": self._chart_palette(dashboard._palette()),
        }

    def _records_action(
        self, domain, view_type=None, view_context=None, period_domain=None
    ):
        """The action opening the widget's records that ``domain`` matches,
        for the period it is shown for: a type's drill-down, and the
        dataset.

        :param view_type: the view to open first (`drilldown_action`)
        :param view_context: the context keys the view reads
        :param period_domain: the records' period, as a domain, for records
            of another period than the one shown
        """
        if period_domain is None:
            period_domain = self._build_period_domain()
        return drilldown_action(
            self.env,
            self.model_name,
            expression.AND([period_domain, self._build_custom_domain(), domain]),
            self.name,
            view_type=view_type,
            view_context=view_context,
        )

    # No environment to translate with where a method is declared
    # pylint: disable-next=prefer-env-translation
    @widget_query(on_error=_lt("Opening the dataset failed"))
    def dashboard_dataset(self):
        """The action opening every record the widget is drawn from, for the
        dashboard period it is shown for, in the view closest to the widget,
        as its type chooses it (`_dataset_view`).

        A starting point rather than a copy: Odoo aggregates a field with
        the field's own aggregator, and has no top N, display fields, shares
        or measure conditions.
        """
        view_type, view_context, slots = self._dataset_view()
        # Listed only draws the widget from the listed records alone; the
        # other policies draw it from every record
        return self._records_action(
            [
                (slot.field_name, "in", slot.listed_values)
                for slot in slots
                if slot.groups_policy == "listed"
            ],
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
        raise NotImplementedError(
            f"No dataset view for widget type {self.widget_type!r}"
        )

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
