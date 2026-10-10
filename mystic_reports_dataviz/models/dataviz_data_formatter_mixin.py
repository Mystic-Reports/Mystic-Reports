from collections import defaultdict

from odoo import models
from odoo.osv import expression

from ..tools.listed_groups import (
    arrange_flat_keys,
    combine_aggregates,
    is_folded,
    is_others,
    listed_groups_domain,
    others_groups,
)


class DatavizDataFormatterMixin(models.AbstractModel):
    """Mixin providing data formatting for axis-based charts"""

    _name = "dataviz.widget.data.formatter.mixin"
    _description = "Data Visualization Data Formatter Mixin"
    _auto = False

    def _chart_slots(self):
        """The chart's slot configs: the axis, then the series when there is
        one (see ``tools.listed_groups`` for the shape)."""
        self.ensure_one()
        self_sudo = self.sudo()
        x_field = self_sudo.x_axis_field_id
        x_key = x_field.name
        if self.x_axis_type == "date" and self.x_axis_interval:
            x_key = f"{x_field.name}:{self.x_axis_interval}"
        slots = [
            {
                "name": x_field.name,
                "groupby_field": x_key,
                **self._groups_config(
                    x_field,
                    self.x_axis_groups_policy,
                    self_sudo.x_axis_group_set_id,
                    self.x_axis_others_label,
                ),
            }
        ]
        series_field = self_sudo.series_field_id
        if series_field:
            slots.append(
                {
                    "name": series_field.name,
                    "groupby_field": self._series_groupby_key(),
                    **self._groups_config(
                        series_field,
                        self.series_groups_policy,
                        self_sudo.series_group_set_id,
                        self.series_others_label,
                    ),
                }
            )
        return slots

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

        slots = self._chart_slots()
        x_config = slots[0]
        series_config = slots[1] if len(slots) > 1 else None
        x_key = x_config["groupby_field"]

        groupby = [x_key]
        if series_config:
            groupby.insert(0, series_config["groupby_field"])

        fields = []
        if self.sudo().y_axis_measure_id and self.y_axis_aggregation != "count":
            measure_name = self.sudo().y_axis_measure_id.name
            fields.append(f"{measure_name}:{self.y_axis_aggregation}")
            fields += self._folding_specs(
                slots,
                [{"aggregation": self.y_axis_aggregation, "field_name": measure_name}],
            )
        else:
            fields.append("__count")

        orderby = x_key if series_config and self.x_axis_type == "date" else False

        base_domain = self._build_domain()
        # In the domain rather than filtered afterwards, so shares and the
        # Others groups see only the kept records
        domain = expression.AND([base_domain, listed_groups_domain(slots)])
        target_model = self.env[self.model_name]

        try:
            # As the user: the chart shows what they may see, never more
            groups = target_model.read_group(
                domain, fields, groupby, orderby=orderby, lazy=False
            )
        except Exception as e:
            return {"error": f"read_group failed: {str(e)}"}

        agg_field = (
            "__count"
            if self.y_axis_aggregation == "count"
            else self.sudo().y_axis_measure_id.name
        )

        # Top N ranks the categories a policy has not already chosen; a time
        # axis is a sequence, not a ranking. The kept categories then act as
        # the axis's listed groups, Others included when asked for.
        if (
            self.top_n > 0
            and self.x_axis_type != "date"
            and x_config["groups_policy"] == "found"
        ):
            groups = self._top_groups(groups, x_key, agg_field, self.top_n)
            kept = []
            for group in groups:
                raw = group.get(x_key)
                if raw not in kept:
                    kept.append(raw)
            x_config["listed"] = [self._group_entry(raw) for raw in kept]
            x_config["groups_policy"] = (
                "listed_others" if self.top_n_others else "listed"
            )

        record_count = len(groups)
        try:
            groups += others_groups(target_model, base_domain, fields, slots)
        except Exception as e:
            return {"error": f"read_group failed: {str(e)}"}

        if not groups and not any(config["listed"] for config in slots):
            return {"labels": [], "datasets": [], "record_count": 0}

        return self._format_chart_data(
            groups, x_config, series_config, agg_field, record_count
        )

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

    def _group_label(self, raw_value, field, display_field, config):
        """The label of one grouped value of the axis or the series."""
        if is_others(raw_value):
            return config["others_label"] or self.env._("Others")
        if is_folded(raw_value):
            return raw_value["label"]
        serialized = self._serialize_value(raw_value)
        label = config.get("labels", {}).get(serialized)
        if label:
            return label
        label = self._get_field_label(
            self.sudo().model_id.model, field.name, serialized
        )
        label = self._label_group_value(raw_value, label, field.ttype)
        return self._display_field_label(raw_value, field, display_field, label)

    def _format_chart_data(
        self, groups, x_config, series_config, agg_field, record_count
    ):
        """Labels and datasets from the groups: categories in display order
        (listed first, then found, then Others), one dataset per series in
        the same order, zeros where a category or series has no group."""
        x_key = x_config["groupby_field"]
        series_key = series_config["groupby_field"] if series_config else None

        values = {}
        avg_parts = {}
        x_order, x_raw = [], {}
        series_order, series_raw = [], {}
        aggregation = self.y_axis_aggregation
        for group in groups:
            raw_x = group.get(x_key, False)
            x_value, raw_x = self._fold_group_value(raw_x, x_config)
            if x_value not in x_raw:
                x_order.append(x_value)
                x_raw[x_value] = raw_x
            series_value = None
            if series_config:
                raw_series = group.get(series_key, False)
                series_value, raw_series = self._fold_group_value(
                    raw_series, series_config
                )
                if series_value not in series_raw:
                    series_order.append(series_value)
                    series_raw[series_value] = raw_series
            # Groups folded into one point combine; an average is rebuilt
            # from the sum and count fetched for it
            point = (x_value, series_value)
            if aggregation == "avg" and "__fold_sum_0" in group:
                total, count = avg_parts.get(point, (0.0, 0))
                avg_parts[point] = (
                    total + (group["__fold_sum_0"] or 0),
                    count + (group["__fold_count_0"] or 0),
                )
                continue
            value = group.get(agg_field, 0) or 0
            if point in values:
                value = combine_aggregates(aggregation, values[point], value)
            values[point] = value
        for point, (total, count) in avg_parts.items():
            values[point] = total / count if count else 0

        x_order, x_raw = arrange_flat_keys(x_order, x_raw, x_config)
        x_field = self.sudo().x_axis_field_id
        result = {
            "labels": [
                self._group_label(
                    x_raw[x], x_field, self.sudo().x_axis_display_field_id, x_config
                )
                for x in x_order
            ],
            "raw_x_values": [self._serialize_for_json(x_raw[x]) for x in x_order],
            "label_colors": [x_config["colors"].get(x) for x in x_order],
            "record_count": record_count,
            "has_period_type_mismatch": self.has_period_type_mismatch,
        }

        if not series_config:
            result["datasets"] = [{"data": [values.get((x, None), 0) for x in x_order]}]
            return result

        series_order, series_raw = arrange_flat_keys(
            series_order, series_raw, series_config
        )
        series_field = self.sudo().series_field_id
        datasets = [
            {
                "label": self._group_label(
                    series_raw[series],
                    series_field,
                    self.sudo().series_display_field_id,
                    series_config,
                ),
                "data": [values.get((x, series), 0) for x in x_order],
                "raw_series_value": self._serialize_for_json(series_raw[series]),
                "color": series_config["colors"].get(series),
            }
            for series in series_order
        ]
        result.update(
            {
                "datasets": datasets,
                "stacked": self.show_stacked,
                "show_value_labels": self.show_value_labels,
            }
        )
        if self.show_stacked and self.show_stacked_100:
            self._normalize_datasets_to_percent(datasets, len(x_order))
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
