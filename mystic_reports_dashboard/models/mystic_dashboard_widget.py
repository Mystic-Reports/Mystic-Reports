import logging

from odoo import _, api, exceptions, fields, models

_logger = logging.getLogger(__name__)


class MysticDashboardWidget(models.Model):
    _name = "mystic.dashboard.widget"
    _inherit = [
        "dashboard.field.helper.mixin",
        "dashboard.domain.filter.mixin",
        "dashboard.data.formatter.mixin",
    ]
    _description = "Dashboard Visualization Widget"
    _order = "dashboard_id,sequence,id"

    name = fields.Char(required=True, index=True)
    dashboard_id = fields.Many2one(
        "mystic.dashboard",
        string="Dashboard",
        required=True,
        ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(default=10, index=True)
    active = fields.Boolean(default=True, index=True)

    widget_type = fields.Selection(
        [
            ("chart", "Chart"),
            # ("stat_card", "Stat Card"),  # TODO: Not yet implemented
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
            # Commented out chart types - can be enabled when needed:
            # ("area", "Area Chart"),
            # ("doughnut", "Doughnut Chart"),
            # ("radar", "Radar Chart"),
            # ("polarArea", "Polar Area Chart"),
            # ("scatter", "Scatter Plot"),
        ],
        string="Chart Type",
        default="bar",
    )

    # Configuration
    model_id = fields.Many2one(
        "ir.model", string="Model", domain="[('transient', '=', False)]"
    )
    model_name = fields.Char(
        related="model_id.model",
        string="Model Technical Name",
        readonly=True,
        store=True,
    )

    period_type = fields.Selection(
        [
            ("day", "Day"),
            ("week", "Week"),
            ("month", "Month"),
            ("year", "Year"),
            ("fixed_start", "Fixed Start Date"),
        ],
        string="Period Type",
        default="week",
    )
    fixed_start_date = fields.Date(string="Start Date")

    date_field_id = fields.Many2one(
        "ir.model.fields",
        string="Date Field",
        domain="[('model_id', '=', model_id),"
        " ('ttype', '=', 'datetime'), ('store', '=', True)]",
        ondelete="cascade",
    )
    date_field_name = fields.Char(
        related="date_field_id.name",
        string="Date Field Name",
        readonly=True,
        store=True,
    )

    show_oldest_first = fields.Boolean(string="Show Oldest First", default=False)

    # Chart Mode Configuration (auto-computed from chart_type)
    chart_mode = fields.Selection(
        [
            ("categorical", "Categorical (Pie/Bar by category)"),
            ("timeseries", "Time Series (Line/Bar by date)"),
        ],
        string="Chart Mode",
        compute="_compute_chart_mode",
        store=True,
        help="Automatically determined by chart type. "
        "Line/Bar = time-series, Pie = categorical.",
    )

    # Grouping and Aggregation Configuration
    groupby_field_id = fields.Many2one(
        "ir.model.fields",
        string="Group By / Series Field",
        domain="[('model_id', '=', model_id), ('store', '=', True)]",
        help="Categorical: group by this field. "
        "Time-series: optional field for multiple lines (one per value).",
        ondelete="cascade",
    )

    date_groupby_interval = fields.Selection(
        [
            ("day", "Day"),
            ("week", "Week"),
            ("month", "Month"),
            ("year", "Year"),
        ],
        string="Date Interval",
        help="Time interval for grouping date field (X-axis for time-series charts)",
    )

    measure_field_id = fields.Many2one(
        "ir.model.fields",
        string="Measure Field",
        domain="[('model_id', '=', model_id), ('store', '=', True),"
        " ('ttype', 'in', ['integer', 'float', 'monetary'])]",
        help="Numeric field to aggregate (leave empty to count records)",
        ondelete="cascade",
    )

    aggregation_function = fields.Selection(
        [
            ("count", "Count"),
            ("sum", "Sum"),
            ("avg", "Average"),
            ("max", "Maximum"),
            ("min", "Minimum"),
        ],
        string="Aggregation",
        default="count",
        required=True,
        help="How to aggregate the measure field",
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
        string="Stacked Bars",
        default=False,
        help="Stack bars on top of each other (only for bar charts with series)",
    )
    x_axis_label = fields.Char(string="X-Axis Label", help="Custom label for X-axis")
    y_axis_label = fields.Char(string="Y-Axis Label", help="Custom label for Y-axis")

    # Table widget configuration
    table_mode = fields.Selection(
        [
            ("simple", "Simple List"),
            ("pivot", "Pivot Table"),
        ],
        string="Table Mode",
        default="simple",
        help="Type of table view: simple list or pivot aggregation",
    )

    table_field_ids = fields.Many2many(
        "ir.model.fields",
        relation="dashboard_widget_table_fields",
        string="Table Columns",
        domain="[('model_id', '=', model_id), ('store', '=', True)]",
        help="Fields to display as columns (optional, leave empty for default view)",
    )

    pivot_row_field_ids = fields.Many2many(
        "ir.model.fields",
        relation="dashboard_widget_pivot_row_fields",
        string="Row Fields",
        domain="[('model_id', '=', model_id), ('store', '=', True)]",
        help="Fields to group by as rows in pivot table",
    )

    pivot_col_field_ids = fields.Many2many(
        "ir.model.fields",
        relation="dashboard_widget_pivot_col_fields",
        string="Column Fields",
        domain="[('model_id', '=', model_id), ('store', '=', True)]",
        help="Fields to group by as columns in pivot table",
    )

    pivot_measure_field_ids = fields.Many2many(
        "ir.model.fields",
        relation="dashboard_widget_pivot_measure_fields",
        string="Measure Fields",
        domain="[('model_id', '=', model_id), ('store', '=', True), "
        "('ttype', 'in', ['integer', 'float', 'monetary'])]",
        help="Numeric fields to aggregate (leave empty for record count)",
    )

    # Domain filtering
    domain = fields.Text(
        string="Custom Domain",
        default="[]",
        help="Optional domain filter as Python expression. "
        "Available variables: time, datetime, user, env. "
        "Example: [('state', '=', 'done'), ('user_id', '=', user.id)]",
    )

    # Layout
    size = fields.Selection(
        [
            ("1", "Small (1 column)"),
            ("2", "Medium (2 columns)"),
            ("3", "Large (3 columns)"),
        ],
        string="Size",
        default="2",
        required=True,
    )

    # Progressive disclosure helpers
    show_data_config = fields.Boolean(
        compute="_compute_progressive_steps", help="Show data configuration section"
    )
    show_period_config = fields.Boolean(
        compute="_compute_progressive_steps", help="Show period filtering section"
    )
    show_advanced_config = fields.Boolean(
        compute="_compute_progressive_steps", help="Show advanced configuration options"
    )

    @api.depends(
        "model_id",
        "widget_type",
        "chart_type",
        "groupby_field_id",
        "date_field_id",
        "date_groupby_interval",
        "table_mode",
        "table_field_ids",
        "pivot_row_field_ids",
    )
    def _compute_progressive_steps(self):
        """Compute which configuration steps should be visible"""
        for record in self:
            # Step 1: Show data config after model selected
            record.show_data_config = bool(record.model_id)

            # Step 2: Show period config after basic data config complete
            if record.widget_type == "chart":
                # Charts: need chart type and appropriate grouping
                if record.chart_mode == "categorical":
                    record.show_period_config = bool(
                        record.model_id and record.groupby_field_id
                    )
                else:  # timeseries
                    record.show_period_config = bool(
                        record.model_id and record.date_groupby_interval
                    )
            elif record.widget_type == "table":
                # Tables: need mode selected and basic config
                if record.table_mode == "simple":
                    record.show_period_config = bool(record.model_id)
                else:  # pivot
                    record.show_period_config = bool(
                        record.model_id and record.pivot_row_field_ids
                    )
            else:
                record.show_period_config = bool(record.model_id)

            # Step 3: Show advanced config after period configured
            record.show_advanced_config = bool(
                record.show_period_config and record.date_field_id
            )

    @api.depends("chart_type")
    def _compute_chart_mode(self):
        """Auto-determine chart mode based on chart type"""
        for record in self:
            if record.chart_type in ["line", "bar"]:
                record.chart_mode = "timeseries"
            else:
                record.chart_mode = "categorical"

    @api.onchange("model_id")
    def _onchange_model_id(self):
        self.date_field_id = False
        self.groupby_field_id = False
        self.measure_field_id = False
        self.table_field_ids = False
        self.pivot_row_field_ids = False
        self.pivot_col_field_ids = False
        self.pivot_measure_field_ids = False

    @api.onchange("aggregation_function")
    def _onchange_aggregation_function(self):
        """Clear measure field when switching to count"""
        if self.aggregation_function == "count":
            self.measure_field_id = False

    @api.onchange("chart_type")
    def _onchange_chart_type(self):
        """Clear timeseries-specific fields when switching to non-timeseries charts"""
        if self.chart_type not in ["line", "bar"]:
            self.date_groupby_interval = False

    @api.constrains(
        "widget_type",
        "chart_type",
        "chart_mode",
        "groupby_field_id",
        "date_field_id",
        "date_groupby_interval",
        "measure_field_id",
        "aggregation_function",
    )
    def _check_chart_configuration(self):
        """Validate chart configuration"""
        for record in self:
            if record.widget_type != "chart":
                continue

            # Categorical mode: require groupby field
            if record.chart_mode == "categorical" and not record.groupby_field_id:
                raise exceptions.ValidationError(
                    _("Group By Field is required for categorical charts.")
                )

            # Time-series mode: require date field and interval
            if record.chart_mode == "timeseries":
                if not record.date_field_id:
                    raise exceptions.ValidationError(
                        _("Date Field is required for time-series charts.")
                    )
                if not record.date_groupby_interval:
                    raise exceptions.ValidationError(
                        _("Date Interval is required for time-series charts.")
                    )

            # For non-count aggregations, need a measure field
            if record.aggregation_function != "count" and not record.measure_field_id:
                raise exceptions.ValidationError(
                    _("Measure Field is required for %s aggregation.")
                    % record.aggregation_function
                )

    def _get_inline_data_records(self):
        """Fetch records for inline configuration"""
        self.ensure_one()
        if not self.model_id:
            return []

        domain = self._get_widget_domain()
        order = (
            f"{self.date_field_name} {'ASC' if self.show_oldest_first else 'DESC'}"
            if self.date_field_id
            else "id DESC"
        )
        return self.env[self.model_name].sudo().search(domain, order=order)

    def get_widget_data(self):
        """Fetch and format data for widget visualization"""
        self.ensure_one()

        if self.widget_type == "chart":
            return self._format_read_group_data()

        elif self.widget_type == "table":
            return self._get_table_config()

        return {"error": "Unsupported widget type"}

    def _get_table_config(self):
        """Return config for list or pivot view based on table_mode"""
        self.ensure_one()

        domain = self._get_widget_domain()

        config = {
            "resModel": self.model_name,
            "domain": domain,
            "context": {},
            "table_mode": self.table_mode,
        }

        # Only provide arch+fields together (Odoo View component requirement)
        # If fields_get() fails or arch generation fails, fallback to server-loaded view
        try:
            target_model = self.env[self.model_name]
            fields = target_model.fields_get()

            if not fields:
                _logger.warning(
                    f"fields_get() returned empty for model {self.model_name}, "
                    "falling back to server-loaded view"
                )
                return config

            if self.table_mode == "pivot":
                rows_xml = "".join(
                    f'<field name="{field.name}" type="row"/>'
                    for field in self.pivot_row_field_ids
                )
                cols_xml = "".join(
                    f'<field name="{field.name}" type="col"/>'
                    for field in self.pivot_col_field_ids
                )
                measures_xml = "".join(
                    f'<field name="{field.name}" type="measure"/>'
                    for field in self.pivot_measure_field_ids
                )
                config["arch"] = f"<pivot>{rows_xml}{cols_xml}{measures_xml}</pivot>"
                config["fields"] = fields

            elif self.table_mode == "simple" and self.table_field_ids:
                fields_xml = "".join(
                    f'<field name="{field.name}"/>' for field in self.table_field_ids
                )
                config["arch"] = f"<tree>{fields_xml}</tree>"
                config["fields"] = fields

        except Exception as e:
            _logger.error(
                f"Failed to generate view arch for widget {self.id} "
                f"(model: {self.model_name}): {e}. Falling back to server-loaded view."
            )

        return config
