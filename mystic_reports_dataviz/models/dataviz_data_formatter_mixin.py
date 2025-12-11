from collections import defaultdict

from odoo import models


class DatavizDataFormatterMixin(models.AbstractModel):
    """Mixin providing data formatting for axis-based charts"""

    _name = "dataviz.widget.data.formatter.mixin"
    _description = "Data Visualization Data Formatter Mixin"
    _auto = False

    def _format_read_group_data(self):
        """Format chart data using axis-based configuration

        Uses x_axis_field_id, y_axis_measure_id, and series_field_id to build
        chart-ready data structure with labels and datasets.
        """
        self.ensure_one()

        if not self.sudo().model_id or not self.sudo().x_axis_field_id:
            return {
                "labels": [],
                "datasets": [],
                "record_count": 0,
                "has_period_type_mismatch": self.has_period_type_mismatch,
            }

        domain = self._build_domain()

        groupby = []
        x_field = self.sudo().x_axis_field_id.name
        if self.x_axis_type == "date" and self.x_axis_interval:
            x_key = f"{x_field}:{self.x_axis_interval}"
            groupby.append(x_key)
        else:
            x_key = x_field
            groupby.append(x_field)

        if self.series_field_id:
            groupby.insert(0, self.sudo().series_field_id.name)

        fields = []
        if self.sudo().y_axis_measure_id and self.y_axis_aggregation != "count":
            measure_name = self.sudo().y_axis_measure_id.name
            fields.append(f"{measure_name}:{self.y_axis_aggregation}")
        else:
            fields.append("__count")

        orderby = (
            x_key
            if self.sudo().series_field_id and self.x_axis_type == "date"
            else False
        )

        try:
            # TODO: Optionally apply sudo here.
            #       By default show only data that user has access to
            groups = self.env[self.model_name].read_group(
                domain, fields, groupby, orderby=orderby, lazy=False
            )
        except Exception as e:
            return {"error": f"read_group failed: {str(e)}"}

        if not groups:
            return {"labels": [], "datasets": [], "record_count": 0}

        agg_field = (
            "__count"
            if self.y_axis_aggregation == "count"
            else self.sudo().y_axis_measure_id.name
        )

        if self.sudo().series_field_id:
            return self._format_series_data(groups, x_key, agg_field)

        return self._format_single_series_data(groups, x_key, agg_field)

    def _format_single_series_data(self, groups, x_key, agg_field):
        """Format data for charts without series grouping"""
        labels = []
        data = []
        raw_x_values = []

        for group in groups:
            raw_value = group.get(x_key, "Unknown")
            x_value = self._serialize_value(raw_value)
            x_label = self._get_field_label(
                self.sudo().model_id.model, self.sudo().x_axis_field_id.name, x_value
            )

            agg_value = group.get(agg_field, 0)
            labels.append(x_label)
            data.append(agg_value)

            # Preserve raw values for drill-down
            if isinstance(raw_value, tuple):
                raw_x_values.append(list(raw_value))
            else:
                raw_x_values.append(raw_value)

        return {
            "labels": labels,
            "datasets": [{"data": data}],
            "raw_x_values": raw_x_values,
            "record_count": len(groups),
            "has_period_type_mismatch": self.has_period_type_mismatch,
        }

    def _format_series_data(self, groups, x_key, agg_field):
        """Format data for charts with series grouping (multiple lines/stacked bars)"""
        series_data = defaultdict(dict)
        x_values_ordered = []
        seen_x_values = set()
        raw_x_values = []
        raw_series_map = {}

        for group in groups:
            raw_series = group.get(self.sudo().series_field_id.name, "Unknown")
            raw_x = group.get(x_key, "Unknown")

            series_value = self._serialize_value(raw_series)
            x_value = self._serialize_value(raw_x)

            if x_value not in seen_x_values:
                x_values_ordered.append(x_value)
                seen_x_values.add(x_value)

                # Preserve raw x values
                if isinstance(raw_x, tuple):
                    raw_x_values.append(list(raw_x))
                else:
                    raw_x_values.append(raw_x)

            # Preserve raw series values
            if series_value not in raw_series_map:
                if isinstance(raw_series, tuple):
                    raw_series_map[series_value] = list(raw_series)
                else:
                    raw_series_map[series_value] = raw_series

            agg_value = group.get(agg_field, 0)
            series_data[series_value][x_value] = agg_value

        labels = x_values_ordered

        datasets = []
        for series_value, x_dict in series_data.items():
            series_label = self._get_field_label(
                self.sudo().model_id.model,
                self.sudo().series_field_id.name,
                series_value,
            )

            data = [x_dict.get(x_val, 0) for x_val in x_values_ordered]
            datasets.append(
                {
                    "label": series_label,
                    "data": data,
                    "raw_series_value": raw_series_map.get(series_value),
                }
            )

        return {
            "labels": labels,
            "datasets": datasets,
            "raw_x_values": raw_x_values,
            "stacked": self.show_stacked,
            "record_count": len(groups),
            "has_period_type_mismatch": self.has_period_type_mismatch,
        }
