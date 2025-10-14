from collections import defaultdict

from odoo import models


class DashboardDataFormatterMixin(models.AbstractModel):
    """Mixin providing data formatting for categorical and time-series charts"""

    _name = "dashboard.data.formatter.mixin"
    _description = "Dashboard Data Formatter Mixin"
    _auto = False

    def _format_categorical_data(self):
        """Format data for categorical charts (pie/bar by category)

        Groups records by a categorical field and aggregates a measure.
        Returns chart-ready data with labels and datasets.
        """
        self.ensure_one()

        if not self.model_id or not self.groupby_field_id:
            return {"labels": [], "datasets": [], "record_count": 0}

        domain = self._get_widget_domain()
        groupby = [self.groupby_field_id.name]

        fields = []
        if self.measure_field_id and self.aggregation_function != "count":
            measure_name = self.measure_field_id.name
            fields.append(f"{measure_name}:{self.aggregation_function}")
        else:
            fields.append("__count")

        try:
            groups = (
                self.env[self.model_name]
                .sudo()
                .read_group(domain, fields, groupby, lazy=False)
            )
        except Exception as e:
            return {"error": f"read_group failed: {str(e)}"}

        if not groups:
            return {"labels": [], "datasets": [], "record_count": 0}

        agg_field = (
            "__count"
            if self.aggregation_function == "count"
            else self.measure_field_id.name
        )

        labels = []
        data = []

        for group in groups:
            groupby_value = self._serialize_value(
                group.get(self.groupby_field_id.name, "Unknown")
            )
            agg_value = group.get(agg_field, 0)
            labels.append(groupby_value)
            data.append(agg_value)

        return {
            "labels": labels,
            "datasets": [{"data": data}],
            "record_count": len(groups),
        }

    def _format_timeseries_data(self):
        """Format data for time-series charts (line/bar by date)

        Groups records by date intervals, optionally with multiple series.
        Returns chart-ready data with date labels and datasets.
        """
        self.ensure_one()

        if (
            not self.model_id
            or not self.date_field_id
            or not self.date_groupby_interval
        ):
            return {"labels": [], "datasets": [], "record_count": 0}

        domain = self._get_widget_domain()
        date_key = f"{self.date_field_name}:{self.date_groupby_interval}"

        groupby = []
        if self.groupby_field_id:
            groupby.append(self.groupby_field_id.name)
        groupby.append(date_key)

        fields = []
        if self.measure_field_id and self.aggregation_function != "count":
            measure_name = self.measure_field_id.name
            fields.append(f"{measure_name}:{self.aggregation_function}")
        else:
            fields.append("__count")

        try:
            groups = (
                self.env[self.model_name]
                .sudo()
                .read_group(domain, fields, groupby, lazy=False)
            )
        except Exception as e:
            return {"error": f"read_group failed: {str(e)}"}

        if not groups:
            return {"labels": [], "datasets": [], "record_count": 0}

        agg_field = (
            "__count"
            if self.aggregation_function == "count"
            else self.measure_field_id.name
        )

        if self.groupby_field_id:
            series_data = defaultdict(dict)
            all_dates = set()

            for group in groups:
                series_value = self._serialize_value(
                    group.get(self.groupby_field_id.name, "Unknown")
                )
                date_value = group.get(date_key, "Unknown")
                agg_value = group.get(agg_field, 0)

                series_data[series_value][date_value] = agg_value
                all_dates.add(date_value)

            sorted_dates = sorted(all_dates)
            labels = [str(d) for d in sorted_dates]

            datasets = []
            for series_value, date_dict in series_data.items():
                data = [date_dict.get(date, 0) for date in sorted_dates]
                datasets.append({"label": series_value, "data": data})

            return {
                "labels": labels,
                "datasets": datasets,
                "stacked": self.show_stacked,
                "record_count": len(groups),
            }

        labels = []
        data = []

        for group in groups:
            date_value = group.get(date_key, "Unknown")
            agg_value = group.get(agg_field, 0)
            labels.append(str(date_value))
            data.append(agg_value)

        return {
            "labels": labels,
            "datasets": [{"data": data}],
            "record_count": len(groups),
        }

    def _format_read_group_data(self):
        """Route to appropriate formatter based on chart mode"""
        self.ensure_one()

        if self.chart_mode == "categorical":
            return self._format_categorical_data()
        if self.chart_mode == "timeseries":
            return self._format_timeseries_data()
        return {"error": "Unknown chart mode"}
