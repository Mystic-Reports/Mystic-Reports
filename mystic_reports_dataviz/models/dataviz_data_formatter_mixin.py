from odoo import models
from odoo.osv import expression

from ..tools.aggregates import settle
from ..tools.listed_groups import (
    arrange_flat_keys,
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
        orderby = x_key
        if series_config:
            groupby.insert(0, series_config["groupby_field"])
            # By category first, so the categories come in their own order;
            # the series are ranked apart
            orderby = f"{x_key},{series_config['groupby_field']}"

        # Read like a pivot measure, so folded groups add up exactly
        measure_field = self.sudo().y_axis_measure_id
        measure = {
            "aggregation": (self.y_axis_aggregation if measure_field else "count"),
            "field_name": measure_field.name,
        }
        fields = ["__count"] + self._measure_specs(0, measure)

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

        # Top N ranks the categories a policy has not already chosen; a time
        # axis is a sequence, not a ranking. The kept categories then act as
        # the axis's listed groups, Others included when asked for.
        if (
            self.top_n > 0
            and self.x_axis_type != "date"
            and x_config["groups_policy"] == "found"
        ):
            groups = self._top_groups(groups, x_key, measure, self.top_n)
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

        for config in slots:
            config["ranges"] = self._date_ranges(groups, config)
        # A pie has no slice to give a date without records
        filled = (
            self._empty_date_groups(target_model, x_config)
            if self.chart_type != "pie"
            else []
        )
        if not groups and not filled and not any(config["listed"] for config in slots):
            return {"labels": [], "datasets": [], "record_count": 0}

        series_rank = (
            self._slot_rank(target_model, base_domain, series_config)
            if series_config
            else {}
        )
        # The Others series, read after the main query, would bring a
        # category no listed series has after all the rest
        x_rank = (
            self._slot_rank(target_model, base_domain, x_config)
            if len(groups) > record_count
            and x_config["groups_policy"] in ("found", "listed_found")
            else {}
        )
        # Side by side, a date without records would drop out of every group
        # unnoticed; stacked, or as a line, it would only add a legend entry
        # or a flat line
        filled_series = (
            self._empty_date_groups(target_model, series_config)
            if series_config and self.chart_type == "bar" and not self.show_stacked
            else []
        )
        return self._format_chart_data(
            groups,
            x_config,
            series_config,
            measure,
            record_count,
            x_rank,
            series_rank,
            filled,
            filled_series,
        )

    def _top_groups(self, groups, x_key, measure, n):
        """The groups of the n categories with the largest values, largest
        first; with series, a category's value is taken over all of them."""
        totals = {}
        for group in groups:
            key = self._group_key(group.get(x_key))
            totals[key] = totals.get(key, 0) + self._measure_value(0, measure, group)
        ranked = sorted(totals, key=lambda x: settle(totals[x]), reverse=True)
        rank = {x: position for position, x in enumerate(ranked[:n])}
        kept = [g for g in groups if self._group_key(g.get(x_key)) in rank]
        return sorted(kept, key=lambda g: rank[self._group_key(g.get(x_key))])

    def _group_label(self, raw_value, field, config, display_values):
        """The label of one grouped value of the axis or the series."""
        if is_others(raw_value):
            return config["others_label"] or self.env._("Others")
        if is_folded(raw_value):
            return raw_value["label"]
        label = config.get("labels", {}).get(self._group_key(raw_value))
        if label:
            return label
        label = self._get_field_label(
            self.sudo().model_id.model, field.name, self._serialize_value(raw_value)
        )
        label = self._label_group_value(raw_value, label, field.ttype)
        return self._custom_display(raw_value, display_values) or label

    def _format_chart_data(
        self,
        groups,
        x_config,
        series_config,
        measure,
        record_count,
        x_rank,
        series_rank,
        filled=(),
        filled_series=(),
    ):
        """Labels and datasets from the groups: categories in display order
        (listed first, then found, then Others), one dataset per series in
        the same order, zeros where a category or series has no group.

        :param x_rank: the rank of each category, from ``_slot_rank``, or
            empty to keep the order of the groups
        :param series_rank: the rank of each series, from ``_slot_rank``
        :param filled: the groups of the dates on the axis no record falls
            on, from ``_empty_date_groups``
        :param filled_series: likewise, of the dates of a date series
        """
        x_key = x_config["groupby_field"]
        series_key = series_config["groupby_field"] if series_config else None

        values = {}
        x_order, x_raw = [], {}
        series_order, series_raw = [], {}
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
            # Groups folded into one point add up
            point = (x_value, series_value)
            values[point] = values.get(point, 0) + self._measure_value(
                0, measure, group
            )

        x_order.sort(key=lambda key: x_rank.get(key, len(x_rank)))
        if filled:
            for group in filled:
                x_value = self._group_key(group[x_key])
                x_order.append(x_value)
                x_raw[x_value] = group[x_key]
            x_order.sort(key=self._time_order(x_config))
        x_order, x_raw = arrange_flat_keys(x_order, x_raw, x_config)
        x_field = self.sudo().x_axis_field_id
        x_display = self._read_display_values(
            self.sudo().x_axis_display_field_id, x_field.relation, x_raw.values()
        )
        result = {
            "labels": [
                self._group_label(x_raw[x], x_field, x_config, x_display)
                for x in x_order
            ],
            "raw_x_values": [self._drill_value(x_raw[x], x_config) for x in x_order],
            "label_colors": [x_config["colors"].get(x) for x in x_order],
            "record_count": record_count,
            "has_period_type_mismatch": self.has_period_type_mismatch,
            "show_value_labels": self.show_value_labels,
        }

        if not series_config:
            result["datasets"] = [
                {"data": [settle(values.get((x, None), 0)) for x in x_order]}
            ]
            return result

        series_order.sort(key=lambda key: series_rank.get(key, len(series_rank)))
        if filled_series:
            for group in filled_series:
                series_value = self._group_key(group[series_key])
                series_order.append(series_value)
                series_raw[series_value] = group[series_key]
            series_order.sort(key=self._time_order(series_config))
        series_order, series_raw = arrange_flat_keys(
            series_order, series_raw, series_config
        )
        series_field = self.sudo().series_field_id
        series_display = self._read_display_values(
            self.sudo().series_display_field_id,
            series_field.relation,
            series_raw.values(),
        )
        datasets = [
            {
                "label": self._group_label(
                    series_raw[series], series_field, series_config, series_display
                ),
                "data": [settle(values.get((x, series), 0)) for x in x_order],
                "raw_series_value": self._drill_value(
                    series_raw[series], series_config
                ),
                "color": series_config["colors"].get(series),
            }
            for series in series_order
        ]
        result.update(
            {
                "datasets": datasets,
                "stacked": self.show_stacked,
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
