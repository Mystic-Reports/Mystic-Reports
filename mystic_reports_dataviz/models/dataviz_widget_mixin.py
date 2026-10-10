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
    """
    Abstract mixin providing reusable data visualization configuration and logic.

    This mixin provides:
    - Widget type configuration (chart, table)
    - Chart configuration (axes, aggregation, series)
    - Table configuration (simple table, pivot table)
    - Data fetching and formatting logic
    - Validation logic for widget configurations

    Concrete models must:
    - Define table_field_ids with appropriate relation
    - Implement any container-specific fields (e.g., dashboard_id, layout_id)
    """

    _name = "dataviz.widget.mixin"
    _description = "Data Visualization Widget Mixin"
    _inherit = [
        "mystic.domain.builder.mixin",
        "mystic.field.helper.mixin",
        "dataviz.widget.data.formatter.mixin",
        "dataviz.widget.table.adapter.mixin",
        "dataviz.widget.chart.adapter.mixin",
    ]

    name = fields.Char(required=True, index=True)
    sequence = fields.Integer(default=10, index=True)
    active = fields.Boolean(default=True, index=True)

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
        self._reset_x_axis_groups()
        self._reset_series_groups()
        self.table_field_ids = [Command.clear()]
        self.simple_sort_field_id = False
        self.pivot_col_field_id = False
        self.pivot_col_display_field_id = False
        self.pivot_col_date_granularity = False
        self._reset_pivot_col_groups()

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
        self._reset_pivot_col_groups()

    def _reset_pivot_col_groups(self):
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
        self._reset_x_axis_groups()

    @api.onchange("series_field_id")
    def _onchange_series_field_id(self):
        self.series_display_field_id = False
        if self.series_field_type not in ("date", "datetime"):
            self.series_interval = False
        self._reset_series_groups()

    # Another field means other values: the group set belongs to the
    # previous one
    def _reset_x_axis_groups(self):
        self.x_axis_groups_policy = "found"
        self.x_axis_group_set_id = False

    def _reset_series_groups(self):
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

    def _series_groupby_key(self):
        """The series field as ``read_group`` groups by it: a date carries its
        interval, monthly when none is chosen, as Odoo would group it anyway.
        """
        self.ensure_one()
        field = self.sudo().series_field_id
        if field.ttype in ("date", "datetime"):
            return f"{field.name}:{self.series_interval or 'month'}"
        return field.name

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

    def _validate_chart_config(self):
        """Validate chart configuration - called explicitly on write/create"""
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

    def _validate_table_config(self):
        """Validate table configuration - called explicitly on write/create"""
        self.ensure_one()

        if self.widget_type != "table":
            return

        if not self.table_mode:
            raise exceptions.ValidationError(
                self.env._("Table Mode is required for tables.")
            )

        if self.table_mode == "simple" and not self.sudo().table_field_ids:
            raise exceptions.ValidationError(
                self.env._("At least one column is required for simple tables.")
            )

        if self.table_mode == "pivot":
            # Check for multi-dimensional configuration
            has_dimensions = (
                hasattr(self, "pivot_dimension_ids") and self.sudo().pivot_dimension_ids
            )

            # Require at least one row dimension
            if not has_dimensions:
                raise exceptions.ValidationError(
                    self.env._(
                        "At least one row dimension is required for pivot tables. "
                        "Add dimensions in 'Row Dimensions'."
                    )
                )

            # Validate dimension configurations
            self._validate_pivot_dimensions()

            # Validate measure configurations
            if hasattr(self, "pivot_measure_ids") and self.sudo().pivot_measure_ids:
                self._validate_pivot_measures()

    def _validate_pivot_dimensions(self):
        """Validate pivot dimension configurations"""
        self.ensure_one()

        if not hasattr(self, "pivot_dimension_ids"):
            return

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

    def _validate_pivot_measures(self):
        """Validate pivot measure configurations"""
        self.ensure_one()

        if not hasattr(self, "pivot_measure_ids"):
            return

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

    def _get_inline_data_records(self):
        """Fetch records for inline configuration"""
        self.ensure_one()
        if not self.sudo().model_id:
            return []

        domain = self._build_domain()
        order = (
            f"{self.date_field_name} DESC" if self.sudo().date_field_id else "id DESC"
        )
        return self.env[self.model_name].search(domain, order=order)

    def get_widget_data(self):
        """Fetch and format data for widget visualization"""
        self.ensure_one()

        if self.widget_type == "chart":
            return self._format_read_group_data()

        elif self.widget_type == "table":
            return self._get_table_config()

        return {"error": "Unsupported widget type"}

    def _get_table_config(self):
        """Return table data based on table_mode"""
        self.ensure_one()

        if self.table_mode == "pivot":
            return self._pivot_to_list_data()

        return self._simple_to_table_data()

    def copy_data(self, default=None):
        """Override copy_data to handle O2M records for pivot/table features.

        This method ensures that when a widget is copied, all pivot dimensions,
        measures, and table fields are properly duplicated with their full configuration
        including date granularity settings.

        :param dict default: Optional default values
        :return: List of value dicts for creating copies
        :rtype: list
        """
        if default is None:
            default = {}

        # Get base copy data from parent
        copy_data_list = super().copy_data(default)

        # Process each set of copy values
        for values in copy_data_list:
            # Copy table field configuration (for simple tables)
            if hasattr(self, "table_field_ids") and "table_field_ids" not in values:
                values["table_field_ids"] = self._prepare_table_fields_copy()

            # Copy pivot dimension configuration (includes date_granularity)
            if (
                hasattr(self, "pivot_dimension_ids")
                and "pivot_dimension_ids" not in values
            ):
                values["pivot_dimension_ids"] = self._prepare_pivot_dimensions_copy()

            # Copy pivot measure configuration
            if hasattr(self, "pivot_measure_ids") and "pivot_measure_ids" not in values:
                values["pivot_measure_ids"] = self._prepare_pivot_measures_copy()

        return copy_data_list

    def _prepare_table_fields_copy(self):
        """Prepare table field O2M values for copying.

        :return: List of (0, 0, values) tuples for O2M field
        :rtype: list
        """
        if not self.table_field_ids:
            return []

        return [
            (
                0,
                0,
                {
                    "field_id": field.field_id.id,
                    "sequence": field.sequence,
                    "title": field.title,
                },
            )
            for field in self.table_field_ids
        ]

    def _prepare_pivot_dimensions_copy(self):
        """Prepare pivot dimension O2M values for copying.

        Includes all dimension configuration: field, display field,
        date granularity, and sequence.

        :return: List of (0, 0, values) tuples for O2M field
        :rtype: list
        """
        if not self.pivot_dimension_ids:
            return []

        return [
            (
                0,
                0,
                {
                    "field_id": dimension.field_id.id,
                    "display_field_id": (
                        dimension.display_field_id.id
                        if dimension.display_field_id
                        else False
                    ),
                    "date_granularity": dimension.date_granularity,
                    "sequence": dimension.sequence,
                    "title": dimension.title,
                    "groups_policy": dimension.groups_policy,
                    "others_label": dimension.others_label,
                    "group_set_id": dimension.group_set_id.id,
                },
            )
            for dimension in self.pivot_dimension_ids
        ]

    def _prepare_pivot_measures_copy(self):
        """Prepare pivot measure O2M values for copying.

        :return: List of (0, 0, values) tuples for O2M field
        :rtype: list
        """
        if not self.pivot_measure_ids:
            return []

        return [
            (
                0,
                0,
                {
                    "field_id": measure.field_id.id,
                    "aggregation": measure.aggregation,
                    "sequence": measure.sequence,
                    "show_values_as": measure.show_values_as,
                    "format_as_time": measure.format_as_time,
                    "decimals": measure.decimals,
                    "blank_zero": measure.blank_zero,
                    "title": measure.title,
                },
            )
            for measure in self.pivot_measure_ids
        ]
