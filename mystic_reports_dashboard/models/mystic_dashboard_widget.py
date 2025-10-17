import logging

from odoo import _, api, exceptions, fields, models

_logger = logging.getLogger(__name__)


class MysticDashboardWidget(models.Model):
    _name = "mystic.dashboard.widget"
    _inherit = [
        "dashboard.field.helper.mixin",
        "dashboard.domain.filter.mixin",
        "dashboard.data.formatter.mixin",
        "pivot.to.list.adapter",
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
        " ('ttype', 'in', ['date', 'datetime']), ('store', '=', True)]",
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
            ("pivot", "Pivot"),
        ],
        string="Table Mode",
        default="simple",
        help="Simple list shows raw records, pivot shows aggregated cross-tabulation",
    )

    table_field_ids = fields.Many2many(
        "ir.model.fields",
        relation="dashboard_widget_table_fields",
        string="Table Columns",
        domain="[('model_id', '=', model_id), ('store', '=', True)]",
        help="Fields to display as columns (optional, leave empty for default view)",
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
        relation="dashboard_widget_pivot_measure_fields",
        string="Measure Fields",
        domain="[('model_id', '=', model_id), ('store', '=', True), "
        "('ttype', 'in', ['integer', 'float', 'monetary'])]",
        help="Numeric fields to aggregate (leave empty for record count)",
    )

    max_records = fields.Integer(
        string="Max Records",
        default=10,
        help="Maximum number of records to display in simple list view (0 = no limit)",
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
            ("1", "Quarter Width"),
            ("2", "Half Width"),
            ("3", "Three Quarters Width"),
            ("4", "Full Width"),
        ],
        string="Size",
        default="2",
        required=True,
    )

    @api.depends("chart_type")
    def _compute_chart_mode(self):
        """Auto-determine chart mode based on chart type"""
        for record in self:
            if record.chart_type in ["line", "bar"]:
                record.chart_mode = "timeseries"
            else:
                record.chart_mode = "categorical"

    @api.depends("pivot_row_field_id", "pivot_row_field_id.relation")
    def _compute_pivot_row_relation_model(self):
        """Compute the related model for the row field"""
        for record in self:
            relation = (
                record.pivot_row_field_id.relation
                if record.pivot_row_field_id
                else None
            )
            if relation and relation.strip():
                relation_model = self.env["ir.model"].search(
                    [("model", "=", relation.strip())], limit=1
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
                record.pivot_col_field_id.relation
                if record.pivot_col_field_id
                else None
            )
            if relation and relation.strip():
                relation_model = self.env["ir.model"].search(
                    [("model", "=", relation.strip())], limit=1
                )
                record.pivot_col_relation_model_id = (
                    relation_model if relation_model else False
                )
            else:
                record.pivot_col_relation_model_id = False

    @api.onchange("model_id")
    def _onchange_model_id(self):
        self.date_field_id = False
        self.groupby_field_id = False
        self.measure_field_id = False
        self.table_field_ids = False
        self.pivot_row_field_id = False
        self.pivot_row_display_field_id = False
        self.pivot_col_field_id = False
        self.pivot_col_display_field_id = False
        self.pivot_measure_field_ids = False

    @api.onchange("pivot_row_field_id")
    def _onchange_pivot_row_field_id(self):
        """Clear display field when row field changes"""
        self.pivot_row_display_field_id = False

    @api.onchange("pivot_col_field_id")
    def _onchange_pivot_col_field_id(self):
        """Clear display field when column field changes"""
        self.pivot_col_display_field_id = False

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

        if self.table_mode == "pivot":
            return self._pivot_to_list_data()

        domain = self._get_widget_domain()

        config = {
            "resModel": self.model_name,
            "domain": domain,
            "context": {},
            "table_mode": self.table_mode,
        }

        try:
            target_model = self.env[self.model_name]
            fields = target_model.fields_get()

            if not fields:
                _logger.warning(
                    f"fields_get() returned empty for model {self.model_name}, "
                    "falling back to server-loaded view"
                )
                return config

            if self.table_mode == "simple" and self.table_field_ids:
                fields_xml = "".join(
                    f'<field name="{field.name}" nolabel="1"/>'
                    for field in self.table_field_ids
                )
                limit = self.max_records if self.max_records > 0 else 10
                config["arch"] = (
                    f'<tree limit="{limit}" create="0" edit="0" delete="0" '
                    f'import="0" export_xlsx="0" default_order="id desc">'
                    f"{fields_xml}</tree>"
                )
                config["fields"] = fields

        except Exception as e:
            _logger.error(
                f"Failed to generate view arch for widget {self.id} "
                f"(model: {self.model_name}): {e}. Falling back to server-loaded view."
            )

        return config
