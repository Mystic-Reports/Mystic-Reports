"""Dashboard widget model with cloning and archiving support."""

import logging

from odoo import api, exceptions, fields, models
from odoo.osv import expression
from odoo.tools import is_html_empty

_logger = logging.getLogger(__name__)


def drop_blank_note(vals):
    """Store no note rather than the empty paragraph an editor leaves
    behind when its text is deleted: a note that is there is drawn under the
    widget and takes a line."""
    if "note" in vals and is_html_empty(vals["note"]):
        vals["note"] = False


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
    ]
    _description = "Dashboard Visualization Widget"
    _order = "name,id"

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    table_field_ids = fields.One2many(
        "mystic.dashboard.widget.table.field",
        "widget_id",
        string="Table Columns",
        help="Column configuration for simple table widgets",
    )

    pivot_dimension_ids = fields.One2many(
        "mystic.dashboard.widget.pivot.dimension",
        "widget_id",
        string="Pivot Dimensions",
        help="Row dimensions for hierarchical grouping in pivot tables",
    )

    note = fields.Html(
        help="Shown under the widget, on screen and on paper: what the data "
        "includes, where it comes from, how to read it.",
    )

    pivot_measure_ids = fields.One2many(
        "mystic.dashboard.widget.pivot.measure",
        "widget_id",
        string="Pivot Measures",
        help="Calculated measures for pivot table cells",
    )

    # -------------------------------------------------------------------------
    # CRUD OVERRIDES
    # -------------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to validate widget configuration.

        :param list vals_list: List of value dictionaries for creating widgets
        :return: Created widget records
        :rtype: mystic.dashboard.widget
        """
        ctx_dashboard_id = self.env.context.get("default_dashboard_id")
        ctx_sequence = self.env.context.get("default_sequence", 10)

        for vals in vals_list:
            drop_blank_note(vals)
        records = super().create(vals_list)
        for record in records:
            record._validate_chart_config()
            record._validate_table_config()

        # Created from a dashboard, the widget gets its item on it
        if ctx_dashboard_id:
            self.env["mystic.dashboard.item"].create(
                [
                    {
                        "dashboard_id": ctx_dashboard_id,
                        "item_model": self._name,
                        "item_id": record.id,
                        "sequence": ctx_sequence,
                        "size": "2",
                    }
                    for record in records
                ]
            )

        return records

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

    def write(self, vals):
        """Override write to revalidate widget configuration on relevant changes.

        :param dict vals: Values to update
        :return: Success status
        :rtype: bool
        """
        drop_blank_note(vals)
        result = super().write(vals)

        # Fields that require chart validation
        chart_fields = {
            "widget_type",
            "chart_type",
            "x_axis_field_id",
            "x_axis_interval",
            "y_axis_measure_id",
            "y_axis_aggregation",
            "series_field_id",
        }

        # Fields that require table validation
        table_fields = {
            "widget_type",
            "table_mode",
            "table_field_ids",
            "pivot_row_field_id",
            "pivot_col_field_id",
            "pivot_dimension_ids",
            "pivot_measure_ids",
        }

        # Only validate if relevant fields were changed
        if chart_fields & set(vals.keys()):
            for record in self:
                record._validate_chart_config()

        if table_fields & set(vals.keys()):
            for record in self:
                record._validate_table_config()

        return result

    def copy(self, default=None):
        """Override copy to handle widget cloning with full configuration preservation.

        Implements smart cloning:
        - Generates unique name with (copy) or (copy N) suffix
          (skipped when copied as part of dashboard copy)
        - Explicitly copies all O2M records (required for validation)
        - Handles legacy period_type values (day/week/month/year -> new format)
        - System widgets are copied as regular (non-system) widgets

        :param dict default: Optional default values for copied record
        :return: Newly created widget copy
        :rtype: mystic.dashboard.widget
        """
        self.ensure_one()
        if default is None:
            default = {}

        # Generate smart copy name if not provided
        # Skip copy suffix when copying as part of dashboard copy
        if "name" not in default:
            if self.env.context.get("from_dashboard_copy"):
                default["name"] = self.name
            else:
                default["name"] = self._generate_copy_name(self.name)

        # Ensure copied widget is not marked as system
        if "system" not in default:
            default["system"] = False

        # Map legacy period_type values to new format
        if "period_type" not in default and self.period_type:
            legacy_mapping = {
                "day": "today",
                "week": "this_week",
                "month": "this_month",
                "year": "this_year",
            }
            if self.period_type in legacy_mapping:
                default["period_type"] = legacy_mapping[self.period_type]

        # O2M copying handled by copy_data() in dataviz.widget.mixin
        return super().copy(default)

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
