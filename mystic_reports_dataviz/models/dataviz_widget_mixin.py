import logging

from odoo import _, api, exceptions, fields, models
from odoo.fields import Command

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
        string="Widget Type",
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
        string="Chart Type",
        default="bar",
    )

    # Chart X-Axis Configuration
    x_axis_field_id = fields.Many2one(
        "ir.model.fields",
        string="X-Axis Field",
        domain="[('model_id', '=', model_id), ('store', '=', True)]",
        help="Primary grouping dimension (categories, dates, or numeric values)",
        ondelete="cascade",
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
        domain="[('model_id', '=', model_id), ('store', '=', True), "
        "('ttype', 'in', ['integer', 'float', 'monetary'])]",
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

    # Series/Grouping Configuration
    series_field_id = fields.Many2one(
        "ir.model.fields",
        string="Series/Group Field",
        domain="[('model_id', '=', model_id), ('store', '=', True)]",
        help="Optional: Creates multiple series (lines) or stacks (bars)",
        ondelete="cascade",
    )

    # Display options
    show_legend = fields.Boolean(string="Show Legend", default=True)
    legend_position = fields.Selection(
        [
            ("top", "Top"),
            ("bottom", "Bottom"),
            ("left", "Left"),
            ("right", "Right"),
        ],
        string="Legend Position",
        default="top",
    )
    show_grid = fields.Boolean(string="Show Grid", default=True)
    show_stacked = fields.Boolean(
        string="Stack Series",
        default=False,
        help="Stack series values on top of each other (requires Series field)",
    )
    x_axis_label = fields.Char(string="X-Axis Label", help="Custom label for X-axis")
    y_axis_label = fields.Char(string="Y-Axis Label", help="Custom label for Y-axis")

    # Table widget configuration
    table_mode = fields.Selection(
        [
            ("simple", "Table"),
            ("pivot", "Pivot Table"),
        ],
        string="Table Mode",
        default="simple",
        help="Table shows raw records, pivot table shows aggregated cross-tabulation",
    )

    # Note: table_field_ids must be defined in concrete model with correct relation

    simple_sort_field_id = fields.Many2one(
        "ir.model.fields",
        string="Sort By",
        domain="[('model_id', '=', model_id), ('store', '=', True)]",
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

    pivot_row_field_id = fields.Many2one(
        "ir.model.fields",
        string="Row Field",
        domain="[('model_id', '=', model_id), ('store', '=', True)]",
        help="Field to group by as rows in pivot table",
        ondelete="cascade",
    )

    pivot_row_relation_model_id = fields.Many2one(
        "ir.model",
        string="Row Field Related Model",
        compute="_compute_pivot_row_relation_model",
        store=True,
        help="The model referenced by the row field (for relational fields)",
    )

    pivot_row_display_field_id = fields.Many2one(
        "ir.model.fields",
        string="Row Display Field",
        domain="[('model_id', '=', pivot_row_relation_model_id), "
        "('ttype', 'in', ['char', 'text', 'selection']), ('store', '=', True)]",
        help="Field from the related model to use as display name",
        ondelete="cascade",
    )

    pivot_col_field_id = fields.Many2one(
        "ir.model.fields",
        string="Column Field",
        domain="[('model_id', '=', model_id), ('store', '=', True)]",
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
        ondelete="cascade",
    )

    pivot_measure_field_ids = fields.Many2many(
        "ir.model.fields",
        string="Measure Fields",
        domain="[('model_id', '=', model_id), ('store', '=', True), "
        "('ttype', 'in', ['integer', 'float', 'monetary'])]",
        help="Numeric fields to aggregate (leave empty for record count)",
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

    pivot_display_mode = fields.Selection(
        [
            ("flat", "Flat (All Levels Visible)"),
            ("hierarchical", "Hierarchical (Grouped with Subtotals)"),
        ],
        string="Display Mode",
        default="flat",
        help="How to display multi-dimensional row hierarchies",
    )

    pivot_hierarchy_style = fields.Selection(
        [
            ("compact", "Compact (Indent child values)"),
            ("outline", "Outline (Separate columns)"),
        ],
        string="Hierarchy Style",
        default="compact",
        help="Compact: indent child values. Outline: show each level in its own column",
    )

    max_records = fields.Integer(
        string="Max Records",
        default=10,
        help="Maximum number of records to display in the table view (0 = no limit)",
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

    @api.depends("pivot_row_field_id", "pivot_row_field_id.relation")
    def _compute_pivot_row_relation_model(self):
        """Compute the related model for the row field"""
        for record in self:
            relation = (
                record.sudo().pivot_row_field_id.relation
                if record.sudo().pivot_row_field_id
                else None
            )
            if relation and relation.strip():
                relation_model = (
                    self.sudo()
                    .env["ir.model"]
                    .search([("model", "=", relation.strip())], limit=1)
                )
                record.pivot_row_relation_model_id = (
                    relation_model if relation_model else False
                )
            else:
                record.pivot_row_relation_model_id = False

    @api.depends("pivot_col_field_id", "pivot_col_field_id.relation")
    def _compute_pivot_col_relation_model(self):
        """Compute the related model for the column field"""
        for record in self:
            relation = (
                record.sudo().pivot_col_field_id.relation
                if record.sudo().pivot_col_field_id
                else None
            )
            if relation and relation.strip():
                relation_model = (
                    self.sudo()
                    .env["ir.model"]
                    .search([("model", "=", relation.strip())], limit=1)
                )
                record.pivot_col_relation_model_id = (
                    relation_model if relation_model else False
                )
            else:
                record.pivot_col_relation_model_id = False

    @api.onchange("model_id")
    def _onchange_model_id(self):
        self._clear_domain_filter()
        self.date_field_id = False
        self.x_axis_field_id = False
        self.y_axis_measure_id = False
        self.series_field_id = False
        self.table_field_ids = [Command.clear()]
        self.simple_sort_field_id = False
        self.pivot_row_field_id = False
        self.pivot_row_display_field_id = False
        self.pivot_col_field_id = False
        self.pivot_col_display_field_id = False
        self.pivot_measure_field_ids = False

    @api.onchange("widget_type")
    def _onchange_widget_type(self):
        """Clear type-specific configuration when switching widget types"""
        if self.widget_type == "table":
            self.chart_type = False
            self.x_axis_field_id = False
            self.x_axis_type = False
            self.x_axis_interval = False
            self.y_axis_measure_id = False
            self.y_axis_aggregation = False
            self.series_field_id = False
            self.show_legend = False
            self.legend_position = False
            self.show_grid = False
            self.show_stacked = False
            self.x_axis_label = False
            self.y_axis_label = False
        elif self.widget_type == "chart":
            self.table_mode = False
            self.table_field_ids = [Command.clear()]
            self.simple_sort_field_id = False
            self.simple_sort_order = False
            self.pivot_row_field_id = False
            self.pivot_row_display_field_id = False
            self.pivot_col_field_id = False
            self.pivot_col_display_field_id = False
            self.pivot_measure_field_ids = False
            self.pivot_show_row_totals = False
            self.pivot_show_col_totals = False

    @api.onchange("chart_type")
    def _onchange_chart_type(self):
        if self.chart_type == "pie":
            self.show_stacked = False
            self.series_field_id = False

    @api.onchange("table_mode")
    def _onchange_table_mode(self):
        """Clear mode-specific fields when switching table modes"""
        if self.table_mode == "simple":
            # Clear legacy pivot fields
            self.pivot_row_field_id = False
            self.pivot_row_display_field_id = False
            self.pivot_col_field_id = False
            self.pivot_col_display_field_id = False
            self.pivot_measure_field_ids = False
            self.pivot_show_row_totals = False
            self.pivot_show_col_totals = False

            # Clear new multi-dimensional pivot fields
            if hasattr(self, "pivot_dimension_ids"):
                self.pivot_dimension_ids = [Command.clear()]
            if hasattr(self, "pivot_measure_ids"):
                self.pivot_measure_ids = [Command.clear()]

        elif self.table_mode == "pivot":
            self.table_field_ids = [Command.clear()]
            self.simple_sort_field_id = False
            self.simple_sort_order = False

    @api.onchange("pivot_row_field_id")
    def _onchange_pivot_row_field_id(self):
        """Clear display field when row field changes"""
        self.pivot_row_display_field_id = False

    @api.onchange("pivot_col_field_id")
    def _onchange_pivot_col_field_id(self):
        """Clear display field when column field changes"""
        self.pivot_col_display_field_id = False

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

    def _validate_chart_config(self):
        """Validate chart configuration - called explicitly on write/create"""
        self.ensure_one()

        if self.widget_type != "chart":
            return

        if not self.sudo().x_axis_field_id:
            raise exceptions.ValidationError(_("X-Axis Field is required for charts."))

        if self.x_axis_type == "date" and not self.x_axis_interval:
            raise exceptions.ValidationError(
                _("Date Interval is required when using date fields on X-axis.")
            )

        if self.y_axis_aggregation != "count" and not self.sudo().y_axis_measure_id:
            raise exceptions.ValidationError(
                _("Y-Axis Measure is required for %s aggregation.")
                % self.y_axis_aggregation
            )

        if self.chart_type == "pie" and self.sudo().series_field_id:
            raise exceptions.ValidationError(
                _("Pie charts do not support Series/Group fields.")
            )

    def _validate_table_config(self):
        """Validate table configuration - called explicitly on write/create"""
        self.ensure_one()

        if self.widget_type != "table":
            return

        if not self.table_mode:
            raise exceptions.ValidationError(_("Table Mode is required for tables."))

        if self.table_mode == "simple" and not self.sudo().table_field_ids:
            raise exceptions.ValidationError(
                _("At least one column is required for simple tables.")
            )

        if self.table_mode == "pivot":
            # Check for new multi-dimensional configuration
            has_dimensions = (
                hasattr(self, "pivot_dimension_ids") and self.sudo().pivot_dimension_ids
            )
            has_legacy_row = self.sudo().pivot_row_field_id

            # Require at least one row dimension (new OR legacy)
            if not has_dimensions and not has_legacy_row:
                raise exceptions.ValidationError(
                    _(
                        "At least one row dimension is required for pivot tables. "
                        "Add dimensions in 'Row Dimensions' or use legacy 'Row Field'."
                    )
                )

            # Validate dimension configurations
            if has_dimensions:
                self._validate_pivot_dimensions()

            # Validate measure configurations
            if hasattr(self, "pivot_measure_ids") and self.sudo().pivot_measure_ids:
                self._validate_pivot_measures()

    def _validate_pivot_dimensions(self):
        """Validate pivot dimension configurations"""
        self.ensure_one()

        if not hasattr(self, "pivot_dimension_ids"):
            return

        dimensions = self.sudo().pivot_dimension_ids

        for dim in dimensions:
            # Validate date interval for date fields
            if dim.field_id.ttype in ("date", "datetime"):
                if not dim.date_interval:
                    raise exceptions.ValidationError(
                        _("Date interval is required for date/datetime dimension: %s")
                        % dim.field_id.field_description
                    )
            else:
                # Clear date_interval for non-date fields
                if dim.date_interval:
                    raise exceptions.ValidationError(
                        _(
                            "Date interval can only be set for date/datetime fields, "
                            "not for: %s"
                        )
                        % dim.field_id.field_description
                    )

    def _validate_pivot_measures(self):
        """Validate pivot measure configurations"""
        self.ensure_one()

        if not hasattr(self, "pivot_measure_ids"):
            return

        measures = self.sudo().pivot_measure_ids

        for measure in measures:
            # Validate aggregation requires field (except count)
            if measure.aggregation != "count" and not measure.field_id:
                agg_label = dict(measure._fields["aggregation"].selection).get(
                    measure.aggregation, measure.aggregation
                )
                raise exceptions.ValidationError(
                    _("Measure with aggregation '%s' requires a field to be selected.")
                    % agg_label
                )

            # Validate count should not have field
            if measure.aggregation == "count" and measure.field_id:
                raise exceptions.ValidationError(
                    _(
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
        self.sudo()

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
