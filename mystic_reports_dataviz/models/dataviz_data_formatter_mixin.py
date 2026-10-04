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

        # A time axis is a sequence, not a ranking
        if self.top_n > 0 and self.x_axis_type != "date":
            groups = self._top_groups(groups, x_key, agg_field, self.top_n)

        if self.sudo().series_field_id:
            return self._format_series_data(groups, x_key, agg_field)

        return self._format_single_series_data(groups, x_key, agg_field)

    def _top_groups(self, groups, x_key, agg_field, n):
        """The groups of the n categories with the largest totals, largest
        first; with series, a category's total is summed over them."""
        totals = defaultdict(float)
        for group in groups:
            totals[self._serialize_value(group.get(x_key))] += group.get(agg_field) or 0
        rank = {
            x: position
            for position, x in enumerate(
                sorted(totals, key=totals.get, reverse=True)[:n]
            )
        }
        kept = [g for g in groups if self._serialize_value(g.get(x_key)) in rank]
        return sorted(kept, key=lambda g: rank[self._serialize_value(g.get(x_key))])

    def _display_field_label(self, raw_value, field, display_field, label):
        """The label a chosen display field gives a grouped record, else the
        label as it was.

        :param raw_value: the group's value, ``(id, display_name)`` for a
            relational field
        :param field: the ``ir.model.fields`` grouped by
        :param display_field: ``ir.model.fields`` of the record it refers to,
            possibly empty; one left over from another field is ignored
            rather than looked up by id in the wrong model
        """
        if not display_field or display_field.model_id.model != field.relation:
            return label
        custom = self._try_custom_display(raw_value, display_field.name, field.relation)
        return custom or label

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
            x_label = self._label_group_value(
                raw_value, x_label, self.sudo().x_axis_field_id.ttype
            )
            x_label = self._display_field_label(
                raw_value,
                self.sudo().x_axis_field_id,
                self.sudo().x_axis_display_field_id,
                x_label,
            )

            agg_value = group.get(agg_field, 0)
            labels.append(x_label)
            data.append(agg_value)

            # Preserve raw values for drill-down
            raw_x_values.append(self._serialize_for_json(raw_value))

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
                raw_x_values.append(self._serialize_for_json(raw_x))

            # Preserve raw series values
            if series_value not in raw_series_map:
                raw_series_map[series_value] = self._serialize_for_json(raw_series)

            agg_value = group.get(agg_field, 0)
            series_data[series_value][x_value] = agg_value

        x_field = self.sudo().x_axis_field_id
        x_display_field = self.sudo().x_axis_display_field_id
        labels = [
            self._display_field_label(raw_x, x_field, x_display_field, x_value)
            for raw_x, x_value in zip(raw_x_values, x_values_ordered, strict=True)
        ]

        datasets = []
        for series_value, x_dict in series_data.items():
            series_label = self._get_field_label(
                self.sudo().model_id.model,
                self.sudo().series_field_id.name,
                series_value,
            )
            series_label = self._label_group_value(
                raw_series_map.get(series_value),
                series_label,
                self.sudo().series_field_id.ttype,
            )
            series_label = self._display_field_label(
                raw_series_map.get(series_value),
                self.sudo().series_field_id,
                self.sudo().series_display_field_id,
                series_label,
            )

            data = [x_dict.get(x_val, 0) for x_val in x_values_ordered]
            datasets.append(
                {
                    "label": series_label,
                    "data": data,
                    "raw_series_value": raw_series_map.get(series_value),
                }
            )

        result = {
            "labels": labels,
            "datasets": datasets,
            "raw_x_values": raw_x_values,
            "stacked": self.show_stacked,
            "show_value_labels": self.show_value_labels,
            "record_count": len(groups),
            "has_period_type_mismatch": self.has_period_type_mismatch,
        }

        if self.show_stacked and self.show_stacked_100:
            self._normalize_datasets_to_percent(datasets, len(labels))
            result["value_format"] = "percent"

        return result

    def _normalize_datasets_to_percent(self, datasets, label_count):
        """Rewrite dataset values as a share of their own x-axis category.

        Absolute values move to ``data_absolute``, which the tooltip shows
        alongside the share.
        """
        for dataset in datasets:
            dataset["data_absolute"] = list(dataset["data"])

        for index in range(label_count):
            total = sum(dataset["data_absolute"][index] for dataset in datasets)
            for dataset in datasets:
                value = dataset["data_absolute"][index]
                # An empty category has no share to report
                dataset["data"][index] = round(value / total * 100, 2) if total else 0.0
