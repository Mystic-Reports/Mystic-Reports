from odoo import models


class ChartDataAdapterMixin(models.AbstractModel):
    """Adapter mixin for converting axis-based chart configuration to read_group params

    This mixin translates user-friendly axis configuration (X-axis field, Y-axis measure,
    series grouping) into Odoo's read_group() parameters, providing a clean separation
    between configuration and data fetching logic.
    """

    _name = "dataviz.widget.chart.adapter.mixin"
    _description = "Data Visualization Chart Data Adapter Mixin"
    _auto = False

    def _axis_config_to_read_group_params(self):
        """Convert axis configuration to read_group parameters

        Returns:
            dict: Parameters for read_group with keys:
                - groupby: list of field names/intervals for grouping
                - fields: list of measure field names with aggregation
                - domain: domain filter for records
        """
        self.ensure_one()

        if self.widget_type != "chart":
            return {}

        groupby = []
        fields = []

        if self.sudo().x_axis_field_id:
            x_field = self.sudo().x_axis_field_id.name
            if self.x_axis_type == "date" and self.x_axis_interval:
                groupby.append(f"{x_field}:{self.x_axis_interval}")
            else:
                groupby.append(x_field)

        if self.sudo().series_field_id:
            groupby.append(self.sudo().series_field_id.name)

        if self.y_axis_aggregation != "count" and self.y_axis_measure_id:
            measure = self.y_axis_measure_id.name
            fields.append(f"{measure}:{self.y_axis_aggregation}")

        return {
            "groupby": groupby,
            "fields": fields,
            "domain": self._build_domain(),
        }
