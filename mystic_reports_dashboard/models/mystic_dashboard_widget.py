"""The dashboard's chart and table widget."""

from odoo import Command, api, exceptions, fields, models
from odoo.osv import expression
from odoo.tools import LazyTranslate

from ..tools.drilldown import drilldown_action, group_domain
from ..tools.listed_groups import (
    GROUP_SET_HELP,
    GROUPS_POLICIES,
    GROUPS_POLICY_HELP,
    OTHERS_LABEL_HELP,
    check_groups_configuration,
)
from .mystic_dashboard_widget_mixin import widget_query

_lt = LazyTranslate(__name__)


class MysticDashboardWidget(models.Model):
    """A chart, a simple table or a pivot table of a model's records, on a
    dashboard.

    This file holds its configuration (the fields, their checks and
    onchanges), ``get_widget_data``, which hands each type to its own code,
    and what the dashboard asks of it, the records behind its figures
    included (drill-down, dataset). The computing code extends this model, a
    file per type: the chart (``mystic_dashboard_widget_chart``), the simple
    table (``mystic_dashboard_widget_table_simple``), the pivot table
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

    widget_type = fields.Selection(
        [
            ("chart", "Chart"),
            ("table", "Data Table"),
        ],
        default="chart",
        required=True,
        index=True,
    )

    chart_type = fields.Selection(
        [
            ("bar", "Bar Chart"),
            ("line", "Line Chart"),
            ("pie", "Pie Chart"),
        ],
        default="bar",
    )

    # Chart X-Axis Configuration
    x_axis_field_id = fields.Many2one(
        "ir.model.fields",
        string="X-Axis Field",
        domain="[('id', 'in', groupable_field_ids)]",
        help="Primary grouping dimension (categories, dates, or numeric values)",
        ondelete="cascade",
    )

    x_axis_relation_model_id = fields.Many2one(
        "ir.model",
        compute="_compute_relation_models",
        store=True,
        help="The model the X-axis field refers to, when it is relational",
    )
    x_axis_display_field_id = fields.Many2one(
        "ir.model.fields",
        string="X-Axis Display Field",
        domain="[('model_id', '=', x_axis_relation_model_id), "
        "('ttype', 'in', ['char', 'text', 'selection']), ('store', '=', True)]",
        help="Field of the related record to label the categories with, "
        "instead of its display name",
        ondelete="set null",
    )

    x_axis_field_type = fields.Selection(
        related="x_axis_field_id.ttype",
        string="X-Axis Field Type",
        readonly=True,
    )
    x_axis_groups_policy = fields.Selection(
        GROUPS_POLICIES,
        string="X-Axis Groups Shown",
        default="found",
        required=True,
        help=GROUPS_POLICY_HELP,
    )
    x_axis_others_label = fields.Char(
        string="X-Axis Others Label",
        help=OTHERS_LABEL_HELP,
    )
    x_axis_group_set_id = fields.Many2one(
        "dataviz.group.set",
        string="X-Axis Group Set",
        ondelete="restrict",
        help=GROUP_SET_HELP,
    )

    x_axis_type = fields.Selection(
        [
            ("category", "Category"),
            ("date", "Date/Time"),
            ("numeric", "Numeric"),
        ],
        string="X-Axis Type",
        compute="_compute_x_axis_type",
        store=True,
        help="Automatically determined from field type",
    )

    x_axis_interval = fields.Selection(
        [
            ("day", "Day"),
            ("week", "Week"),
            ("month", "Month"),
            ("quarter", "Quarter"),
            ("year", "Year"),
        ],
        string="Date Interval",
        help="Grouping interval for date fields (X-axis)",
    )
    show_empty_dates = fields.Boolean(
        default=True,
        help="Show the dates without records too, as zero: every interval of "
        "the period up to now, and, grouped by another date than the period's, "
        "up to the dates found outside it. On a chart, for a date on the "
        "axis, and for a date series of bars side by side; in a pivot table, "
        "for a date in the columns or as the only row dimension.",
    )

    # Chart Y-Axis Configuration
    y_axis_measure_id = fields.Many2one(
        "ir.model.fields",
        string="Measure Field",
        domain="[('id', 'in', aggregatable_field_ids)]",
        help="Field to aggregate for Y-axis values (leave empty to count records)",
        ondelete="cascade",
    )

    y_axis_aggregation = fields.Selection(
        [
            ("count", "Count"),
            ("sum", "Sum"),
            ("avg", "Average"),
            ("max", "Maximum"),
            ("min", "Minimum"),
        ],
        string="Aggregation Function",
        default="count",
        help="How to calculate Y-axis values (aggregates records grouped by X-axis)",
    )

    y_axis_decimals = fields.Selection(
        [
            ("0", "0"),
            ("1", "1"),
            ("2", "2"),
            ("3", "3"),
        ],
        string="Decimals",
        help="Digits after the decimal point of the values. Leave empty to "
        "print whole numbers as such and anything else with two.",
    )

    # Series/Grouping Configuration
    series_field_id = fields.Many2one(
        "ir.model.fields",
        string="Series/Group Field",
        domain="[('id', 'in', groupable_field_ids)]",
        help="Optional: Creates multiple series (lines) or stacks (bars)",
        ondelete="cascade",
    )
    series_relation_model_id = fields.Many2one(
        "ir.model",
        compute="_compute_relation_models",
        store=True,
        help="The model the series field refers to, when it is relational",
    )
    series_display_field_id = fields.Many2one(
        "ir.model.fields",
        domain="[('model_id', '=', series_relation_model_id), "
        "('ttype', 'in', ['char', 'text', 'selection']), ('store', '=', True)]",
        help="Field of the related record to name the series with, instead "
        "of its display name",
        ondelete="set null",
    )
    series_field_type = fields.Selection(
        related="series_field_id.ttype",
        string="Series Field Type",
        readonly=True,
    )
    series_groups_policy = fields.Selection(
        GROUPS_POLICIES,
        default="found",
        required=True,
        help=GROUPS_POLICY_HELP,
    )
    series_others_label = fields.Char(
        help=OTHERS_LABEL_HELP,
    )
    series_group_set_id = fields.Many2one(
        "dataviz.group.set",
        ondelete="restrict",
        help=GROUP_SET_HELP,
    )
    series_interval = fields.Selection(
        [
            ("day", "Day"),
            ("week", "Week"),
            ("month", "Month"),
            ("quarter", "Quarter"),
            ("year", "Year"),
        ],
        string="Series Date Interval",
        help="Grouping interval for a date series: one series per day, week, "
        "month, quarter or year",
    )

    # Display options
    show_legend = fields.Boolean(default=True)
    legend_position = fields.Selection(
        [
            ("top", "Top"),
            ("bottom", "Bottom"),
            ("left", "Left"),
            ("right", "Right"),
        ],
        default="top",
    )
    show_grid = fields.Boolean(default=True)
    show_stacked = fields.Boolean(
        string="Stack Series",
        default=False,
        help="Stack series values on top of each other (requires Series field)",
    )
    show_stacked_100 = fields.Boolean(
        string="100% Stacked",
        default=False,
        help="Show each series as a share of its category, so every bar fills "
        "the full height (requires Stack Series)",
    )
    show_value_labels = fields.Boolean(
        string="Value Labels",
        default=False,
        help="Print each bar's value inside it. A bar too small to hold its "
        "label is left blank rather than drawn over its neighbours.",
    )
    x_axis_label = fields.Char(string="X-Axis Label", help="Custom label for X-axis")
    y_axis_label = fields.Char(string="Y-Axis Label", help="Custom label for Y-axis")

    # Table widget configuration
    table_mode = fields.Selection(
        [
            ("simple", "Table"),
            ("pivot", "Pivot Table"),
        ],
        default="simple",
        help="Table shows raw records, pivot table shows aggregated cross-tabulation",
    )

    table_field_ids = fields.One2many(
        "mystic.dashboard.widget.table.field",
        "widget_id",
        string="Table Columns",
        copy=True,
        help="Column configuration for simple table widgets",
    )

    simple_sort_field_id = fields.Many2one(
        "ir.model.fields",
        string="Sort By",
        domain="[('id', 'in', groupable_field_ids)]",
        help="Field to sort records by",
        ondelete="cascade",
    )

    simple_sort_order = fields.Selection(
        [
            ("asc", "Ascending (smallest/oldest first)"),
            ("desc", "Descending (largest/newest first)"),
        ],
        string="Sort Order",
        default="desc",
        help="Sort direction for the selected field",
    )

    pivot_col_field_id = fields.Many2one(
        "ir.model.fields",
        string="Column Field",
        domain="[('id', 'in', groupable_field_ids)]",
        help="Field to group by as columns in pivot table",
        ondelete="cascade",
    )

    pivot_col_relation_model_id = fields.Many2one(
        "ir.model",
        string="Column Field Related Model",
        compute="_compute_pivot_col_relation_model",
        store=True,
        help="The model referenced by the column field (for relational fields)",
    )

    pivot_col_display_field_id = fields.Many2one(
        "ir.model.fields",
        string="Column Display Field",
        domain="[('model_id', '=', pivot_col_relation_model_id), "
        "('ttype', 'in', ['char', 'text', 'selection']), ('store', '=', True)]",
        help="Field from the related model to use as display name",
        ondelete="set null",
    )

    # Date/datetime field detection and granularity for column field
    pivot_col_is_date_field = fields.Boolean(
        string="Column Field Is Date",
        compute="_compute_pivot_col_is_date_field",
        store=True,
        help="True if the column field is date or datetime type",
    )

    pivot_col_date_granularity = fields.Selection(
        [
            ("day", "Day"),
            ("week", "Week"),
            ("month", "Month"),
            ("quarter", "Quarter"),
            ("year", "Year"),
        ],
        string="Column Date Granularity",
        help="Grouping interval for date/datetime column field. "
        "Leave empty for default.",
    )

    pivot_col_field_type = fields.Selection(
        related="pivot_col_field_id.ttype",
        string="Column Field Type",
        readonly=True,
    )

    pivot_col_groups_policy = fields.Selection(
        GROUPS_POLICIES,
        string="Column Groups Shown",
        default="found",
        required=True,
        help=GROUPS_POLICY_HELP,
    )

    pivot_col_others_label = fields.Char(
        string="Column Others Label",
        help=OTHERS_LABEL_HELP,
    )

    pivot_col_group_set_id = fields.Many2one(
        "dataviz.group.set",
        string="Column Group Set",
        ondelete="restrict",
        help=GROUP_SET_HELP,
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

    pivot_show_row_totals = fields.Boolean(
        string="Show Row Totals",
        default=True,
        help="Display total column summing values across each row",
    )

    pivot_show_col_totals = fields.Boolean(
        string="Show Column Totals",
        default=True,
        help="Display total row summing values down each column",
    )

    pivot_color_scale = fields.Selection(
        [
            ("none", "None"),
            ("row", "Relative to the row"),
            ("column", "Relative to the column"),
            ("table", "Relative to the dataset"),
        ],
        string="Color Scale",
        default="none",
        required=True,
        help="Shade each figure from the first colour of the palette to the "
        "last, by where its value sits between the smallest and the largest: "
        "of its row, of its column, or of every figure in the dataset. Each "
        "measure is scaled on its own. Totals, subtotals and blank cells stay "
        "plain.",
    )

    pivot_measure_headers = fields.Selection(
        [
            ("auto", "When needed"),
            ("always", "Always"),
            ("never", "Never for a single measure"),
        ],
        string="Measure Headers",
        default="auto",
        required=True,
        help="Whether a column header names the measure under the column "
        "value. When needed: only for a share or a titled measure. Never: a "
        "single measure gets no header row of its own, whatever it is. "
        "Several measures are always named.",
    )

    table_header_orientation = fields.Selection(
        [
            ("horizontal", "Horizontal"),
            ("vertical", "Vertical (90°)"),
        ],
        default="horizontal",
        help="Turn column headers to fit more columns on screen. Only headers "
        "over a single column turn; a header spanning several already has the "
        "width.",
    )

    table_row_label_width = fields.Selection(
        [
            ("wrap", "Wrap"),
            ("full", "Full Width"),
            ("truncate", "Truncate"),
        ],
        default="wrap",
        help="How much room row labels get: wrap them within a capped width, "
        "let the column grow to the longest label, or keep one line and cut "
        "what does not fit (the full text stays in the tooltip).",
    )

    max_records = fields.Integer(
        default=10,
        help="Rows a table shows; 0 shows every row its filters select",
    )
    top_n = fields.Integer(
        default=0,
        help="Keep only the N categories with the highest values on a chart, "
        "highest first; 0 shows every category. Time axes are never cut.",
    )
    top_n_others = fields.Boolean(
        string="Group the rest as Others",
        help="Show the categories Top N leaves out as one last category, so "
        "the chart still describes the whole. Records with the field unset "
        "count among them.",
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

    @api.depends("x_axis_field_id", "x_axis_field_id.ttype")
    def _compute_x_axis_type(self):
        """Auto-detect axis type from field type"""
        for record in self:
            if not record.sudo().x_axis_field_id:
                record.x_axis_type = False
                continue

            field_type = record.sudo().x_axis_field_id.ttype

            if field_type in ("date", "datetime"):
                record.x_axis_type = "date"
            elif field_type in ("integer", "float", "monetary"):
                record.x_axis_type = "numeric"
            else:
                record.x_axis_type = "category"

    @api.depends("pivot_col_field_id", "pivot_col_field_id.relation")
    def _compute_pivot_col_relation_model(self):
        for record in self:
            record.pivot_col_relation_model_id = record._relation_model(
                record.sudo().pivot_col_field_id
            )

    @api.depends("x_axis_field_id", "series_field_id")
    def _compute_relation_models(self):
        for record in self:
            record.x_axis_relation_model_id = record._relation_model(
                record.sudo().x_axis_field_id
            )
            record.series_relation_model_id = record._relation_model(
                record.sudo().series_field_id
            )

    def _relation_model(self, field):
        """The model a relational field refers to, or an empty record."""
        relation = (field.relation or "").strip()
        if not relation:
            return self.env["ir.model"]
        return self.env["ir.model"].sudo().search([("model", "=", relation)], limit=1)

    @api.depends("pivot_col_field_id", "pivot_col_field_id.ttype")
    def _compute_pivot_col_is_date_field(self):
        """Detect if the column field is a date/datetime field"""
        for record in self:
            field_type = (
                record.sudo().pivot_col_field_id.ttype
                if record.pivot_col_field_id
                else False
            )
            record.pivot_col_is_date_field = field_type in ("date", "datetime")

    @api.depends("pivot_col_is_date_field", "pivot_dimension_ids.is_date_field")
    def _compute_pivot_fills_dates(self):
        for record in self:
            dimensions = record.pivot_dimension_ids
            record.pivot_fills_dates = record.pivot_col_is_date_field or (
                len(dimensions) == 1 and dimensions.is_date_field
            )

    @api.onchange("model_id")
    def _onchange_model_id(self):
        self._clear_domain_filter()
        self.date_field_id = False
        self.x_axis_field_id = False
        self.y_axis_measure_id = False
        self.series_field_id = False
        self._chart_reset_x_axis_groups()
        self._chart_reset_series_groups()
        self.table_field_ids = [Command.clear()]
        self.simple_sort_field_id = False
        # Rows and measures name the old model's fields; without measures a
        # pivot counts
        self.pivot_dimension_ids = [Command.clear()]
        self.pivot_measure_ids = [Command.clear()]
        self.pivot_col_field_id = False
        self.pivot_col_display_field_id = False
        self.pivot_col_date_granularity = False
        self._table_pivot_reset_col_groups()

    # Switching widget type or table mode keeps the other configuration: the
    # form hides it, validation only checks the active one, and a switch is
    # often made just to compare, then undone
    @api.onchange("chart_type")
    def _onchange_chart_type(self):
        if self.chart_type == "pie":
            self.show_stacked = False
            self.show_stacked_100 = False
            self.show_value_labels = False
            self.series_field_id = False

    @api.onchange("pivot_col_field_id")
    def _onchange_pivot_col_field_id(self):
        """Clear display field and date granularity when column field changes"""
        self.pivot_col_display_field_id = False
        if not self.pivot_col_is_date_field:
            self.pivot_col_date_granularity = False
        self._table_pivot_reset_col_groups()

    def _table_pivot_reset_col_groups(self):
        """Another column field means other values: the group set belongs to
        the previous one."""
        self.pivot_col_groups_policy = "found"
        self.pivot_col_group_set_id = False

    @api.constrains(
        "pivot_col_field_id", "pivot_col_groups_policy", "pivot_col_group_set_id"
    )
    def _check_pivot_col_groups(self):
        for record in self:
            check_groups_configuration(
                self.env,
                record.sudo().pivot_col_field_id,
                record.pivot_col_groups_policy,
                record.pivot_col_group_set_id,
            )

    @api.onchange("x_axis_field_id")
    def _onchange_x_axis_field_id(self):
        self.x_axis_display_field_id = False
        self._chart_reset_x_axis_groups()

    @api.onchange("series_field_id")
    def _onchange_series_field_id(self):
        self.series_display_field_id = False
        if self.series_field_type not in ("date", "datetime"):
            self.series_interval = False
        self._chart_reset_series_groups()

    # Another field means other values: the group set belongs to the
    # previous one
    def _chart_reset_x_axis_groups(self):
        self.x_axis_groups_policy = "found"
        self.x_axis_group_set_id = False

    def _chart_reset_series_groups(self):
        self.series_groups_policy = "found"
        self.series_group_set_id = False

    @api.constrains("x_axis_field_id", "x_axis_groups_policy", "x_axis_group_set_id")
    def _check_x_axis_groups(self):
        for record in self:
            check_groups_configuration(
                self.env,
                record.sudo().x_axis_field_id,
                record.x_axis_groups_policy,
                record.x_axis_group_set_id,
            )

    @api.constrains("series_field_id", "series_groups_policy", "series_group_set_id")
    def _check_series_groups(self):
        for record in self:
            check_groups_configuration(
                self.env,
                record.sudo().series_field_id,
                record.series_groups_policy,
                record.series_group_set_id,
            )

    @api.onchange("x_axis_type")
    def _onchange_x_axis_type(self):
        """Clear interval when not a date field"""
        if self.x_axis_type != "date":
            self.x_axis_interval = False

    @api.onchange("y_axis_aggregation")
    def _onchange_y_axis_aggregation(self):
        """Clear measure field when switching to count"""
        if self.y_axis_aggregation == "count":
            self.y_axis_measure_id = False

    @api.constrains(
        "model_id",
        "x_axis_field_id",
        "series_field_id",
        "pivot_col_field_id",
        "simple_sort_field_id",
        "y_axis_measure_id",
    )
    def _check_selectable_fields(self):
        """Defend against group-by/measure fields set outside the UI (RPC, import).

        The selector domains already restrict the UI to valid fields; this keeps
        the same guarantee for programmatic writes.
        """
        for record in self:
            record_sudo = record.sudo()
            groupable = record_sudo.groupable_field_ids
            for fname, role in (
                ("x_axis_field_id", self.env._("X-Axis")),
                ("series_field_id", self.env._("Series/Group")),
                ("pivot_col_field_id", self.env._("Pivot Column")),
                ("simple_sort_field_id", self.env._("Sort")),
            ):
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

            measure = record_sudo.y_axis_measure_id
            if measure and measure not in record_sudo.aggregatable_field_ids:
                raise exceptions.ValidationError(
                    self.env._(
                        "Field '%(field)s' cannot be used as a measure: it must be a "
                        "stored or compute_sudo related numeric field.",
                        field=measure.field_description,
                    )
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
        """Refuse a chart configuration the chart cannot be drawn from."""
        for record in self.filtered(lambda widget: widget.widget_type == "chart"):
            if not record.sudo().x_axis_field_id:
                raise exceptions.ValidationError(
                    self.env._("X-Axis Field is required for charts.")
                )

            if record.x_axis_type == "date" and not record.x_axis_interval:
                raise exceptions.ValidationError(
                    self.env._(
                        "Date Interval is required when using date fields on X-axis."
                    )
                )

            if (
                record.y_axis_aggregation != "count"
                and not record.sudo().y_axis_measure_id
            ):
                raise exceptions.ValidationError(
                    self.env._(
                        "Y-Axis Measure is required for %s aggregation.",
                        record.y_axis_aggregation,
                    )
                )

            if record.chart_type == "pie" and record.sudo().series_field_id:
                raise exceptions.ValidationError(
                    self.env._("Pie charts do not support Series/Group fields.")
                )

    @api.constrains(
        "model_id",
        "widget_type",
        "table_mode",
        "table_field_ids",
        "pivot_dimension_ids",
        "pivot_measure_ids",
    )
    def _check_table_config(self):
        """Refuse a table configuration the table cannot be built from."""
        for record in self.filtered(lambda widget: widget.widget_type == "table"):
            if not record.table_mode:
                raise exceptions.ValidationError(
                    self.env._("Table Mode is required for tables.")
                )

            if record.table_mode == "simple":
                columns = record.sudo().table_field_ids
                if not columns:
                    raise exceptions.ValidationError(
                        self.env._("At least one column is required for simple tables.")
                    )
                foreign = columns.field_id.filtered_domain(
                    [("model_id", "!=", record.sudo().model_id.id)]
                )
                if foreign:
                    raise exceptions.ValidationError(
                        self.env._(
                            "Column '%s' is not a field of the widget's model.",
                            foreign[0].field_description,
                        )
                    )

            if record.table_mode == "pivot":
                if not record.sudo().pivot_dimension_ids:
                    raise exceptions.ValidationError(
                        self.env._(
                            "At least one row dimension is required for pivot "
                            "tables. Add dimensions in 'Row Dimensions'."
                        )
                    )
                record._table_pivot_validate_dimensions()
                if record.sudo().pivot_measure_ids:
                    record._table_pivot_validate_measures()

    def _table_pivot_validate_dimensions(self):
        """Validate pivot dimension configurations"""
        self.ensure_one()

        # Dimensions need a field_id (enforced by required=True) that read_group
        # can group by.
        groupable = self.sudo().groupable_field_ids
        for dimension in self.sudo().pivot_dimension_ids:
            field_rec = dimension.field_id
            if field_rec and field_rec not in groupable:
                raise exceptions.ValidationError(
                    self.env._(
                        "Pivot dimension field '%(field)s' cannot be grouped by: "
                        "it must be a stored field, or a related/inherited field "
                        "with compute_sudo enabled.",
                        field=field_rec.field_description,
                    )
                )

    def _table_pivot_validate_measures(self):
        """Validate pivot measure configurations"""
        self.ensure_one()

        measures = self.sudo().pivot_measure_ids
        aggregatable = self.sudo().aggregatable_field_ids

        for measure in measures:
            # Validate the chosen field can actually be aggregated.
            if measure.field_id and measure.field_id not in aggregatable:
                raise exceptions.ValidationError(
                    self.env._(
                        "Measure field '%(field)s' cannot be aggregated: it must be a "
                        "stored or compute_sudo related numeric field.",
                        field=measure.field_id.field_description,
                    )
                )

            # Validate aggregation requires field (except count and share)
            if measure.aggregation not in ("count", "share") and not measure.field_id:
                agg_label = dict(measure._fields["aggregation"].selection).get(
                    measure.aggregation, measure.aggregation
                )
                raise exceptions.ValidationError(
                    self.env._(
                        "Measure with aggregation '%s' requires a field to be selected.",
                        agg_label,
                    )
                )

            # Validate count should not have field
            if measure.aggregation == "count" and measure.field_id:
                raise exceptions.ValidationError(
                    self.env._(
                        "Count aggregation should not have a field selected. "
                        "Use the field's aggregation (sum, avg, etc.) instead."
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

    def _table_data(self):
        """The table's data, as its mode computes them.

        :raise NotImplementedError: for a mode nothing computes
        """
        self.ensure_one()
        if self.table_mode == "simple":
            return self._table_simple_data()
        if self.table_mode == "pivot":
            return self._table_pivot_data()
        raise NotImplementedError(f"No data for table mode {self.table_mode!r}")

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
        and the slots the widget groups its records by.

        :returns: (view type, context, slots)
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
            return "graph", context, settings.slots
        if self.widget_type == "table" and self.table_mode == "pivot":
            settings = self._table_pivot_settings()
            context = {
                "pivot_row_groupby": [slot.groupby for slot in settings.rows],
                "pivot_column_groupby": (
                    [settings.column.groupby] if settings.column else []
                ),
                "pivot_measures": [measure.field_name for measure in settings.measures],
            }
            return "pivot", context, settings.slots
        if self.widget_type == "table" and self.table_mode == "simple":
            return "list", {}, ()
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
