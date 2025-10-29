import logging

from odoo import _, api, exceptions, fields, models
from odoo.fields import Command

_logger = logging.getLogger(__name__)


class MysticDashboardWidget(models.Model):
    _name = "mystic.layout.widget"
    _inherit = [
        "mystic.domain.builder.mixin",
        "mystic.field.helper.mixin",
        "dashboard.data.formatter.mixin",
        "dashboard.table.data.adapter.mixin",
        "dashboard.chart.data.adapter.mixin",
    ]
    _description = "Dashboard Visualization Widget"
    _order = "layout_id,sequence,id"

    name = fields.Char(required=True, index=True)
    layout_id = fields.Many2one(
        "mystic.layout",
        string="Layout",
        required=True,
        ondelete="cascade",
        index=True,
    )

    res_id = fields.Many2oneReference(model_field='res_model')
    res_model = fields.Char()
    gridstack_item_id = fields.Char()

    widget_type = fields.Selection([
        ('header', _('Header')),
        ('text', _('Text')),
        ('table', _('Table')),
        ('chart', _('Chart'))
    ])

    width = fields.Integer()
    height = fields.Integer()
    x_position = fields.Integer()
    y_position = fields.Integer()


    sequence = fields.Integer(default=10, index=True)
    active = fields.Boolean(default=True, index=True)

    # widget_type = fields.Selection( # todo remove
    #     [
    #         ("chart", "Chart"),
    #         # ("stat_card", "Stat Card"),  # TODO: Not yet implemented
    #         ("table", "Data Table"),
    #     ],
    #     string="Widget Type",
    #     default="chart",
    #     required=True,
    #     index=True,
    # )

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

    # Configuration (model_id, model_name, period fields, date
    # fields inherited from domain.builder.mixin)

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

    table_field_ids = fields.One2many(
        "mystic.layout.widget.table.field",
        "widget_id",
        string="Table Columns",
        help="Fields to display as columns",
    )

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
        relation="layout_widget_pivot_measure_fields",
        string="Measure Fields",
        domain="[('model_id', '=', model_id), ('store', '=', True), "
        "('ttype', 'in', ['integer', 'float', 'monetary'])]",
        help="Numeric fields to aggregate (leave empty for record count)",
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

    max_records = fields.Integer(
        string="Max Records",
        default=10,
        help="Maximum number of records to display in the table view (0 = no limit)",
    )

    # Domain filtering (domain field inherited from domain.builder.mixin)

    # Layout
    size = fields.Selection(
        [
            ("1", "25%"),
            ("2", "50%"),
            ("3", "75%"),
            ("4", "100%"),
        ],
        string="Width",
        default="2",
        required=True,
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
            self.pivot_row_field_id = False
            self.pivot_row_display_field_id = False
            self.pivot_col_field_id = False
            self.pivot_col_display_field_id = False
            self.pivot_measure_field_ids = False
            self.pivot_show_row_totals = False
            self.pivot_show_col_totals = False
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
            if not self.sudo().pivot_row_field_id:
                raise exceptions.ValidationError(
                    _("Row Field is required for pivot tables.")
                )
            if not self.sudo().pivot_col_field_id:
                raise exceptions.ValidationError(
                    _("Column Field is required for pivot tables.")
                )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for record in records:
            record._validate_chart_config()
            record._validate_table_config()
        return records

    def write(self, vals):
        result = super().write(vals)
        chart_fields = {
            "widget_type",
            "chart_type",
            "x_axis_field_id",
            "x_axis_interval",
            "y_axis_measure_id",
            "y_axis_aggregation",
            "series_field_id",
        }
        table_fields = {
            "widget_type",
            "table_mode",
            "table_field_ids",
            "pivot_row_field_id",
            "pivot_col_field_id",
        }
        if chart_fields & set(vals.keys()):
            for record in self:
                record._validate_chart_config()
        if table_fields & set(vals.keys()):
            for record in self:
                record._validate_table_config()
        return result

    def _get_inline_data_records(self):
        """Fetch records for inline configuration"""
        self.ensure_one()
        if not self.sudo().model_id:
            return []

        domain = self._build_domain()
        order = (
            f"{self.date_field_name} 'DESC'" if self.sudo().date_field_id else "id DESC"
        )
        # TODO: Use sudo optionally here. Make it configurable on widget level.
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
