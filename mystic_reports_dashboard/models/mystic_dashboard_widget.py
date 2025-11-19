"""Dashboard widget model with cloning and archiving support."""

import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)

# Widget layout constants
DEFAULT_WIDGET_SIZE = "2"  # 50% width for data widgets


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
    _inherit = ["dataviz.widget.mixin", "mystic.dashboard.widget.mixin"]
    _description = "Dashboard Visualization Widget"
    _order = "dashboard_id,sequence,id"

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
        """Override create to validate widget and auto-create dashboard item wrapper.

        :param list vals_list: List of value dictionaries for creating widgets
        :return: Created widget records
        :rtype: mystic.dashboard.widget
        """
        records = super().create(vals_list)
        for record in records:
            # Validate widget configuration before creating dashboard item
            record._validate_chart_config()
            record._validate_table_config()

            # Auto-create polymorphic dashboard.item wrapper
            if record.dashboard_id:
                self.env["mystic.dashboard.item"].create(
                    {
                        "dashboard_id": record.dashboard_id.id,
                        "sequence": record.sequence,
                        "item_model": self._name,
                        "item_id": record.id,
                        "size": DEFAULT_WIDGET_SIZE,
                    }
                )
        return records

    def write(self, vals):
        """Override write to revalidate widget configuration on relevant changes.

        :param dict vals: Values to update
        :return: Success status
        :rtype: bool
        """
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
        - Places copy immediately after original widget
        - Explicitly copies all O2M records (required for validation)
        - Auto-creates dashboard.item wrapper via create() hook

        :param dict default: Optional default values for copied record
        :return: Newly created widget copy
        :rtype: mystic.dashboard.widget
        """
        self.ensure_one()
        if default is None:
            default = {}

        # Generate smart copy name if not provided
        if "name" not in default:
            default["name"] = self._generate_copy_name(self.name, self.dashboard_id.id)

        # Calculate sequence to place copy after original
        if "sequence" not in default and self.dashboard_id:
            default["sequence"] = self._calculate_copy_sequence()

        # Explicitly copy O2M records to pass validation on create()
        # This is critical because pivot tables require at least one dimension
        self._copy_o2m_records_to_default(default)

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

    def _copy_o2m_records_to_default(self, default):
        """Explicitly copy O2M records into default dict for create().

        Critical for widgets with required O2M records (e.g., pivot tables).
        Ensures O2M records are present during validation in create().

        :param dict default: Default values dict to update (modified in place)
        """
        # Copy simple table columns
        if "table_field_ids" not in default and self.table_field_ids:
            default["table_field_ids"] = [
                (
                    0,
                    0,
                    {
                        "field_id": field.field_id.id,
                        "sequence": field.sequence,
                    },
                )
                for field in self.table_field_ids
            ]

        # Copy pivot dimensions (required for pivot table validation)
        if "pivot_dimension_ids" not in default and self.pivot_dimension_ids:
            default["pivot_dimension_ids"] = [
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
                        "sequence": dimension.sequence,
                    },
                )
                for dimension in self.pivot_dimension_ids
            ]

        # Copy pivot measures
        if "pivot_measure_ids" not in default and self.pivot_measure_ids:
            default["pivot_measure_ids"] = [
                (
                    0,
                    0,
                    {
                        "field_id": measure.field_id.id,
                        "aggregation": measure.aggregation,
                        "sequence": measure.sequence,
                    },
                )
                for measure in self.pivot_measure_ids
            ]
