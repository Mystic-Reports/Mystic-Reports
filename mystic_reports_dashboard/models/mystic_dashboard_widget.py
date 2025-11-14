import logging

from odoo import _, api, fields, models

_logger = logging.getLogger(__name__)


class MysticDashboardWidget(models.Model):
    """
    Dashboard widget model - inherits all visualization logic from dataviz.widget.mixin.

    This model only adds dashboard-specific fields and relationships.
    All chart/table configuration and data fetching logic comes from the mixin.
    """

    _name = "mystic.dashboard.widget"
    _inherit = ["dataviz.widget.mixin"]
    _description = "Dashboard Visualization Widget"
    _order = "dashboard_id,sequence,id"

    # Dashboard-specific fields
    dashboard_id = fields.Many2one(
        "mystic.dashboard",
        string="Dashboard",
        required=True,
        ondelete="cascade",
        index=True,
    )

    # Table field configuration (concrete implementation)
    table_field_ids = fields.One2many(
        "mystic.dashboard.widget.table.field",
        "widget_id",
        string="Table Columns",
        help="Fields to display as columns",
    )

    # Pivot table configuration (multi-dimensional)
    pivot_dimension_ids = fields.One2many(
        "mystic.dashboard.widget.pivot.dimension",
        "widget_id",
        string="Pivot Dimensions",
        help="Row dimensions for hierarchical grouping",
    )

    pivot_measure_ids = fields.One2many(
        "mystic.dashboard.widget.pivot.measure",
        "widget_id",
        string="Pivot Measures",
        help="Measures to calculate at row/column intersections",
    )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for record in records:
            record._validate_chart_config()
            record._validate_table_config()

            # Auto-create dashboard.item wrapper if widget has a dashboard
            if record.dashboard_id:
                self.env["mystic.dashboard.item"].create(
                    {
                        "dashboard_id": record.dashboard_id.id,
                        "sequence": record.sequence,
                        "item_model": "mystic.dashboard.widget",
                        "item_id": record.id,
                        "size": "2",  # Default 50% width
                    }
                )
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
            "pivot_dimension_ids",
            "pivot_measure_ids",
        }
        if chart_fields & set(vals.keys()):
            for record in self:
                record._validate_chart_config()
        if table_fields & set(vals.keys()):
            for record in self:
                record._validate_table_config()
        return result

    def action_duplicate_widget(self):
        """Duplicate the widget with all its configuration"""
        self.ensure_one()
        copy_name = _("%s (Copy)") % self.name
        return self.copy({"name": copy_name})
