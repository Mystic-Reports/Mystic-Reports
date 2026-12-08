import logging

from odoo import api, exceptions, fields, models
from odoo.fields import Command

from ..tools.listed_groups import (
    GROUP_SET_HELP,
    GROUPS_POLICIES,
    GROUPS_POLICY_HELP,
    OTHERS_LABEL_HELP,
    check_groups_configuration,
)

_logger = logging.getLogger(__name__)


class DatavizWidgetMixin(models.AbstractModel):
    """A data widget: a chart, a simple table or a pivot table of a model's
    records.

    This file holds its configuration: the fields, their checks and
    onchanges, and ``get_widget_data``, which hands each type to its own
    code. That code extends this model, a file per type: the chart
    (``dataviz_widget_chart``), the simple table
    (``dataviz_widget_table_simple``), the pivot table
    (``dataviz_widget_table_pivot``), and what the chart and the pivot share
    of their slots (``dataviz_widget_slots``). A method of one type is
    prefixed with it: ``_chart_``, ``_table_`` for both tables,
    ``_table_simple_``, ``_table_pivot_``; a shared one has no prefix.

    The model inheriting it declares the lines its tables are made of,
    ``table_field_ids``, ``pivot_dimension_ids`` and ``pivot_measure_ids``,
    on its own models of the line mixins.
    """

    _name = "dataviz.widget.mixin"
    _description = "Data Visualization Widget Mixin"
    _inherit = [
        "mystic.domain.builder.mixin",
        "mystic.field.helper.mixin",
    ]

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

    # Note: table_field_ids must be defined in concrete model with correct relation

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

    # NEW: Multi-dimensional pivot configuration
    # Note: pivot_dimension_ids and pivot_measure_ids must be defined in concrete model
    # with correct comodel_name (e.g., mystic.dashboard.widget.pivot.dimension)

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

    def _chart_validate_config(self):
        """Refuse a chart configuration the chart cannot be drawn from."""
        self.ensure_one()

        if self.widget_type != "chart":
            return

        if not self.sudo().x_axis_field_id:
            raise exceptions.ValidationError(
                self.env._("X-Axis Field is required for charts.")
            )

        if self.x_axis_type == "date" and not self.x_axis_interval:
            raise exceptions.ValidationError(
                self.env._(
                    "Date Interval is required when using date fields on X-axis."
                )
            )

        if self.y_axis_aggregation != "count" and not self.sudo().y_axis_measure_id:
            raise exceptions.ValidationError(
                self.env._(
                    "Y-Axis Measure is required for %s aggregation.",
                    self.y_axis_aggregation,
                )
            )

        if self.chart_type == "pie" and self.sudo().series_field_id:
            raise exceptions.ValidationError(
                self.env._("Pie charts do not support Series/Group fields.")
            )

    def _table_validate_config(self):
        """Refuse a table configuration the table cannot be built from."""
        self.ensure_one()

        if self.widget_type != "table":
            return

        if not self.table_mode:
            raise exceptions.ValidationError(
                self.env._("Table Mode is required for tables.")
            )

        if self.table_mode == "simple":
            columns = self.sudo().table_field_ids
            if not columns:
                raise exceptions.ValidationError(
                    self.env._("At least one column is required for simple tables.")
                )
            foreign = columns.field_id.filtered(
                lambda field: field.model_id != self.sudo().model_id
            )
            if foreign:
                raise exceptions.ValidationError(
                    self.env._(
                        "Column '%s' is not a field of the widget's model.",
                        foreign[0].field_description,
                    )
                )

        if self.table_mode == "pivot":
            # Check for multi-dimensional configuration
            has_dimensions = self.sudo().pivot_dimension_ids

            # Require at least one row dimension
            if not has_dimensions:
                raise exceptions.ValidationError(
                    self.env._(
                        "At least one row dimension is required for pivot tables. "
                        "Add dimensions in 'Row Dimensions'."
                    )
                )

            # Validate dimension configurations
            self._table_pivot_validate_dimensions()

            # Validate measure configurations
            if self.sudo().pivot_measure_ids:
                self._table_pivot_validate_measures()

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
