from dataclasses import replace

from odoo import models
from odoo.osv import expression

from ..tools.aggregates import settle
from ..tools.listed_groups import arrange_flat_keys, listed_groups_domain, others_groups
from ..tools.settings import ChartSettings, Measure


class DatavizDataFormatterMixin(models.AbstractModel):
    """Mixin providing data formatting for axis-based charts"""

    _name = "dataviz.widget.data.formatter.mixin"
    _description = "Data Visualization Data Formatter Mixin"
    _auto = False

    def _chart_settings(self):
        """The chart's settings, from its fields."""
        self.ensure_one()
        self_sudo = self.sudo()
        series_field = self_sudo.series_field_id
        measure_field = self_sudo.y_axis_measure_id
        return ChartSettings(
            axis=self._slot(
                self_sudo.x_axis_field_id,
                self.x_axis_groups_policy,
                self_sudo.x_axis_group_set_id,
                self.x_axis_others_label,
                granularity=self.x_axis_type == "date" and self.x_axis_interval,
                display_field=self_sudo.x_axis_display_field_id,
            ),
            series=(
                self._slot(
                    series_field,
                    self.series_groups_policy,
                    self_sudo.series_group_set_id,
                    self.series_others_label,
                    # Monthly when none is chosen, as Odoo would group a date
                    # anyway
                    granularity=series_field.ttype in ("date", "datetime")
                    and (self.series_interval or "month"),
                    display_field=self_sudo.series_display_field_id,
                )
                if series_field
                else None
            ),
            # Read like a pivot measure, so folded groups add up exactly
            measure=(
                Measure(
                    aggregation=self.y_axis_aggregation,
                    field_name=measure_field.name,
                )
                if measure_field
                else Measure()
            ),
            chart_type=self.chart_type,
            # A time axis is a sequence, not a ranking
            top_n=self.top_n if self.x_axis_type != "date" else 0,
            top_n_others=self.top_n_others,
            stacked=self.show_stacked,
            stacked_100=self.show_stacked_100,
            show_value_labels=self.show_value_labels,
            show_empty_dates=self.show_empty_dates,
            period_bounds=self._empty_dates_period(),
        )

    def _format_read_group_data(self):
        """The chart's labels and datasets, read and arranged as its
        settings (axis, series, measure) say."""
        self.ensure_one()

        if not self.sudo().model_id or not self.sudo().x_axis_field_id:
            return {
                "labels": [],
                "datasets": [],
                "record_count": 0,
            }

        settings = self._chart_settings()
        x_key = settings.axis.groupby

        groupby = [x_key]
        orderby = x_key
        if settings.series:
            groupby.insert(0, settings.series.groupby)
            # By category first, so the categories come in their own order;
            # the series are ranked apart
            orderby = f"{x_key},{settings.series.groupby}"

        measure = settings.measure
        fields = ["__count"] + measure.specs(0)

        base_domain = self._build_domain()
        # In the domain rather than filtered afterwards, so shares and the
        # Others groups see only the kept records
        domain = expression.AND([base_domain, listed_groups_domain(settings.slots)])
        target_model = self.env[self.model_name]

        try:
            # As the user: the chart shows what they may see, never more
            groups = target_model.read_group(
                domain, fields, groupby, orderby=orderby, lazy=False
            )
        except Exception as e:
            return {"error": f"read_group failed: {str(e)}"}

        # Top N ranks the categories a policy has not already chosen. The
        # kept categories then act as the axis's listed groups, Others
        # included when asked for.
        if settings.top_n > 0 and settings.axis.groups_policy == "found":
            groups = self._top_groups(groups, x_key, measure, settings.top_n)
            kept = []
            for group in groups:
                raw = group.get(x_key)
                if raw not in kept:
                    kept.append(raw)
            settings = replace(
                settings,
                axis=replace(
                    settings.axis,
                    listed=tuple(self._group_entry(raw) for raw in kept),
                    groups_policy=(
                        "listed_others" if settings.top_n_others else "listed"
                    ),
                ),
            )
        x_slot, series_slot = settings.axis, settings.series

        record_count = len(groups)
        try:
            groups += others_groups(target_model, base_domain, fields, settings.slots)
        except Exception as e:
            return {"error": f"read_group failed: {str(e)}"}

        x_ranges = self._date_ranges(groups, x_slot)
        series_ranges = self._date_ranges(groups, series_slot) if series_slot else {}
        # A pie has no slice to give a date without records
        filled = (
            self._empty_date_groups(target_model, x_slot, x_ranges, settings)
            if settings.chart_type != "pie"
            else []
        )
        if (
            not groups
            and not filled
            and not any(slot.listed for slot in settings.slots)
        ):
            return {"labels": [], "datasets": [], "record_count": 0}

        series_rank = (
            self._slot_rank(target_model, base_domain, series_slot)
            if series_slot
            else {}
        )
        # The Others series, read after the main query, would bring a
        # category no listed series has after all the rest
        x_rank = (
            self._slot_rank(target_model, base_domain, x_slot)
            if len(groups) > record_count
            and x_slot.groups_policy in ("found", "listed_found")
            else {}
        )
        # Side by side, a date without records would drop out of every group
        # unnoticed; stacked, or as a line, it would only add a legend entry
        # or a flat line
        filled_series = (
            self._empty_date_groups(target_model, series_slot, series_ranges, settings)
            if series_slot and settings.chart_type == "bar" and not settings.stacked
            else []
        )
        return self._format_chart_data(
            groups,
            settings,
            record_count,
            x_rank,
            series_rank,
            x_ranges,
            series_ranges,
            filled,
            filled_series,
        )

    def _top_groups(self, groups, x_key, measure, n):
        """The groups of the n categories with the largest values, largest
        first; with series, a category's value is taken over all of them."""
        totals = {}
        for group in groups:
            key = self._group_key(group.get(x_key))
            totals[key] = totals.get(key, 0) + measure.value(0, group)
        ranked = sorted(totals, key=lambda x: settle(totals[x]), reverse=True)
        rank = {x: position for position, x in enumerate(ranked[:n])}
        kept = [g for g in groups if self._group_key(g.get(x_key)) in rank]
        return sorted(kept, key=lambda g: rank[self._group_key(g.get(x_key))])

    def _format_chart_data(
        self,
        groups,
        settings,
        record_count,
        x_rank,
        series_rank,
        x_ranges,
        series_ranges,
        filled=(),
        filled_series=(),
    ):
        """Labels and datasets from the groups: categories in display order
        (listed first, then found, then Others), one dataset per series in
        the same order, zeros where a category or series has no group.

        :param settings: the chart's, its axis's listed groups those top N
            kept
        :param x_rank: the rank of each category, from ``_slot_rank``, or
            empty to keep the order of the groups
        :param series_rank: the rank of each series, from ``_slot_rank``
        :param x_ranges: the intervals of the axis's date groups, from
            ``_date_ranges``, the filled ones included
        :param series_ranges: likewise, of a date series
        :param filled: the groups of the dates on the axis no record falls
            on, from ``_empty_date_groups``
        :param filled_series: likewise, of the dates of a date series
        """
        x_slot, series_slot, measure = settings.axis, settings.series, settings.measure
        x_key = x_slot.groupby
        series_key = series_slot.groupby if series_slot else None

        values = {}
        x_order, x_raw = [], {}
        series_order, series_raw = [], {}
        for group in groups:
            raw_x = group.get(x_key, False)
            x_value, raw_x = self._fold_group_value(raw_x, x_slot)
            if x_value not in x_raw:
                x_order.append(x_value)
                x_raw[x_value] = raw_x
            series_value = None
            if series_slot:
                raw_series = group.get(series_key, False)
                series_value, raw_series = self._fold_group_value(
                    raw_series, series_slot
                )
                if series_value not in series_raw:
                    series_order.append(series_value)
                    series_raw[series_value] = raw_series
            # Groups folded into one point add up
            point = (x_value, series_value)
            values[point] = values.get(point, 0) + measure.value(0, group)

        x_order.sort(key=lambda key: x_rank.get(key, len(x_rank)))
        if filled:
            for group in filled:
                x_value = self._group_key(group[x_key])
                x_order.append(x_value)
                x_raw[x_value] = group[x_key]
            x_order.sort(key=self._time_order(x_ranges))
        x_order, x_raw = arrange_flat_keys(x_order, x_raw, x_slot)
        x_display = self._read_display_values(x_slot, x_raw.values())
        result = {
            "labels": [
                self._get_display_value(x_raw[x], x_slot, x_display) for x in x_order
            ],
            "raw_x_values": [self._drill_value(x_raw[x], x_ranges) for x in x_order],
            "label_colors": [x_slot.colors.get(x) for x in x_order],
            "record_count": record_count,
            "show_value_labels": settings.show_value_labels,
        }

        if not series_slot:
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
            series_order.sort(key=self._time_order(series_ranges))
        series_order, series_raw = arrange_flat_keys(
            series_order, series_raw, series_slot
        )
        series_display = self._read_display_values(series_slot, series_raw.values())
        datasets = [
            {
                "label": self._get_display_value(
                    series_raw[series], series_slot, series_display
                ),
                "data": [settle(values.get((x, series), 0)) for x in x_order],
                "raw_series_value": self._drill_value(
                    series_raw[series], series_ranges
                ),
                "color": series_slot.colors.get(series),
            }
            for series in series_order
        ]
        result.update(
            {
                "datasets": datasets,
                "stacked": settings.stacked,
            }
        )
        if settings.stacked and settings.stacked_100:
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
