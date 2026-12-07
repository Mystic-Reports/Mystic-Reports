from collections import defaultdict
from datetime import date, datetime, timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.osv import expression

from ..tools.aggregates import Share, settle
from ..tools.date_groups import empty_date_groups
from ..tools.drilldown import drilldown_action
from ..tools.listed_groups import (
    OTHERS,
    arrange_flat_keys,
    arrange_keys,
    excluding,
    group_value,
    is_folded,
    is_others,
    listed_groups_domain,
    lists_groups,
    others_groups,
)
from ..tools.settings import (
    Column,
    ListedGroup,
    Measure,
    PivotSettings,
    Slot,
    TableSettings,
)


class PivotToListAdapter(models.AbstractModel):
    _name = "dataviz.widget.table.adapter.mixin"
    _description = "Data Visualization Table Data Adapter"
    _auto = False

    def _serialize_for_json(self, value):
        """
        Convert value for JSON serialization.

        Many2one tuples (id, name) must be converted to lists for JSON transport.
        All other values pass through unchanged.
        """
        return list(value) if isinstance(value, tuple) else value

    def _read_display_values(self, slot, raws):
        """A slot's display field read at once for every record among some of
        its grouped values, as the user: ``{record id: value}``. An archived
        record is read too, since its group is shown as the others are. A
        record they cannot read is left out and keeps its name."""
        if not slot.display_field:
            return {}
        ids = {
            raw[0]
            for raw in raws
            if isinstance(raw, (list, tuple))
            and len(raw) == 2
            and isinstance(raw[0], int)
        }
        if not ids:
            return {}
        try:
            rows = (
                self.env[slot.relation]
                .with_context(active_test=False)
                .search_read([("id", "in", list(ids))], [slot.display_field])
            )
        except AccessError:
            return {}
        return {row["id"]: row[slot.display_field] for row in rows}

    @staticmethod
    def _custom_display(raw_value, display_values):
        """A grouped record's display field value, from those read for its
        slot; ``None`` when it has none."""
        if isinstance(raw_value, (list, tuple)) and len(raw_value) == 2:
            value = display_values.get(raw_value[0])
            if value:
                return str(value).strip()
        return None

    def _label_group_value(self, raw_value, label, field_type):
        """Final label for one grouped value.

        A boolean is never unset — Odoo reads NULL as False — so its False is
        "No" rather than a missing value. Emptiness elsewhere is tested by
        identity, not truthiness: a dimension grouped on a number has a
        legitimate 0, and ``0 == False`` in Python.
        """
        if field_type == "boolean":
            return self.env._("Yes") if raw_value else self.env._("No")
        if label is False or label is None or label == "":
            return self.env._("Not set")
        return label

    def _get_display_value(self, raw_value, slot, display_values, display_cache=None):
        """
        Get display value with optional caching.

        Pivot tables often repeat the same values (e.g., same country appears in many
        rows). Caching avoids redundant conversions for improved performance.

        :param display_values: the slot's display field values, from
            ``_read_display_values``
        """
        if is_others(raw_value):
            return slot.others_label or self.env._("Others")
        if is_folded(raw_value):
            return raw_value["label"]

        # A name the group set gives the group replaces whatever the field
        # or the display field would say
        key = self._group_key(raw_value)
        label = slot.labels.get(key)
        if label:
            return label

        # Check cache first
        if display_cache is not None:
            cache_key = (key, slot.field_name)
            if cache_key in display_cache:
                return display_cache[cache_key]

        custom = self._custom_display(raw_value, display_values)
        if custom:
            result = custom
        else:
            serialized = self._serialize_value(raw_value)
            result = self._get_field_label(self.model_name, slot.field_name, serialized)

        field = self.env[self.model_name]._fields.get(slot.field_name)
        result = self._label_group_value(
            raw_value, result, field.type if field else None
        )

        # Store in cache if provided
        if display_cache is not None:
            display_cache[cache_key] = result

        return result

    def _table_settings(self):
        """The simple table's settings, from its fields."""
        self.ensure_one()
        self_sudo = self.sudo()
        sort_field = self_sudo.simple_sort_field_id
        return TableSettings(
            # Validation keeps a simple table from having no columns
            columns=tuple(
                Column(
                    field_name=line.field_id.name,
                    field_type=line.field_id.ttype,
                    label=line.title or line.field_id.field_description,
                )
                for line in self_sudo.table_field_ids.sorted("sequence")
            ),
            order=(
                f"{sort_field.name} {(self.simple_sort_order or 'desc').upper()}"
                if sort_field
                else "id DESC"
            ),
            limit=self.max_records,
            header_orientation=self.table_header_orientation,
        )

    def _simple_to_table_data(self):
        self.ensure_one()
        settings = self._table_settings()
        target_model = self.env[self.model_name]

        records = target_model.search(
            self._build_domain(),
            limit=settings.limit or None,
            order=settings.order,
        )

        # A selection's labels, in the user's language, by value
        labels = {
            column.field_name: dict(
                target_model._fields[column.field_name]._description_selection(self.env)
            )
            for column in settings.columns
            if column.field_type == "selection"
        }
        rows = []
        for record in records:
            cells = []
            for column in settings.columns:
                try:
                    value = record[column.field_name]
                    if column.field_type == "boolean":
                        cell = self._label_group_value(value, None, "boolean")
                    else:
                        # With its field's type, a value object (e.g. a
                        # coordinate) serializes to its text rather than to
                        # nothing
                        cell = self._serialize_value(
                            value, field_type=column.field_type
                        )
                        if column.field_type == "selection":
                            cell = labels[column.field_name].get(value, cell)
                    cells.append(cell)
                except AccessError:
                    # A field, or a related record, the user may not read
                    cells.append("")
            rows.append({"id": record.id, "cells": cells})

        return {
            "type": "simple_table",
            "col_headers": [column.label for column in settings.columns],
            "rows": rows,
            "header_orientation": settings.header_orientation,
        }

    def _pivot_settings(self):
        """The pivot table's settings, from its fields."""
        self.ensure_one()
        self_sudo = self.sudo()
        col_field = self_sudo.pivot_col_field_id
        return PivotSettings(
            rows=tuple(
                self._slot(
                    dim.field_id,
                    dim.groups_policy,
                    dim.group_set_id,
                    dim.others_label,
                    granularity=dim.date_granularity,
                    title=dim.title,
                    display_field=dim.display_field_id,
                )
                for dim in self_sudo.pivot_dimension_ids.sorted("sequence")
            ),
            column=(
                self._slot(
                    col_field,
                    self.pivot_col_groups_policy,
                    self_sudo.pivot_col_group_set_id,
                    self.pivot_col_others_label,
                    granularity=self.pivot_col_date_granularity,
                    display_field=self_sudo.pivot_col_display_field_id,
                )
                if col_field
                else None
            ),
            # Without a measure, the records are counted
            measures=tuple(
                self._measure(measure)
                for measure in self_sudo.pivot_measure_ids.sorted("sequence")
            )
            or (Measure(),),
            show_row_totals=self.pivot_show_row_totals,
            show_col_totals=self.pivot_show_col_totals,
            measure_headers=self.pivot_measure_headers,
            header_orientation=self.table_header_orientation,
            row_label_width=self.table_row_label_width,
            color_scale=self.pivot_color_scale,
            show_empty_dates=self.show_empty_dates,
            period_bounds=self._empty_dates_period(),
        )

    def _measure(self, measure):
        """The settings of a pivot measure.

        :param measure: the measure's record, its field read as superuser
        """
        # A count's records are counted, never a duration, whatever its
        # field and time format were set to before it became a count
        counted = measure.aggregation in ("count", "share")
        return Measure(
            aggregation=measure.aggregation,
            field_name="__count" if counted else measure.field_id.name,
            condition=measure._condition_domain(),
            title=measure.title or "",
            decimals=measure.decimals or None,
            format_as_time=measure.format_as_time and not counted,
            show_values_as=measure.show_values_as,
            blank_zero=measure.blank_zero,
        )

    def _group_entry(self, raw_value):
        """One listed group of one value, as ``read_group`` returns it."""
        return ListedGroup(
            values=(group_value(raw_value),),
            raw=raw_value,
            key=self._group_key(raw_value),
        )

    def _slot(
        self,
        field,
        policy,
        group_set,
        others_label,
        granularity=None,
        title=None,
        display_field=None,
    ):
        """The slot grouping by a field, from the settings a widget has for
        it: the policy as it applies to the field, the listed groups in the
        set's order, and the names and colours the set gives them. An empty
        set lists nothing, so the groups are shown as found. A line of
        several values is one folded group.

        :param field: the ir.model.fields record grouped by, read as
            superuser
        :param group_set: the dataviz.group.set listing its groups, read as
            superuser, or an empty recordset
        :param granularity: a date's interval, or a false value
        :param title: the slot's header; without one, the field's name
        :param display_field: the ir.model.fields record of the related
            model labelling the groups. One left over from another model is
            dropped: looked up by id there, it would label wrongly.
        """
        listed, colors, labels = [], {}, {}
        if lists_groups(field, policy) and group_set:
            for line, raws, _total in group_set.sudo()._line_values():
                if not raws:
                    continue
                if line._is_folded():
                    raw = {
                        "group_of": [group_value(r) for r in raws],
                        "label": line.label or line.name,
                    }
                    entry = ListedGroup(
                        values=tuple(raw["group_of"]),
                        raw=raw,
                        key=f"__group__{line.id}",
                    )
                else:
                    entry = self._group_entry(raws[0])
                listed.append(entry)
                if line.color:
                    colors[entry.key] = line.color
                if line.label:
                    labels[entry.key] = line.label
        return Slot(
            field_name=field.name,
            granularity=granularity or None,
            label=title or field.field_description,
            relation=field.relation or None,
            display_field=(
                display_field.name
                if display_field and display_field.model == field.relation
                else None
            ),
            groups_policy=(
                policy if lists_groups(field, policy) and listed else "found"
            ),
            listed=tuple(listed),
            others_label=others_label or "",
            labels=labels,
            colors=colors,
        )

    def _group_key(self, raw_value):
        """The dict key of one grouped value: what it is, not what it reads
        as, so two records sharing a name stay two groups."""
        return OTHERS if is_others(raw_value) else group_value(raw_value)

    def _fold_group_value(self, raw_value, slot):
        """(key, raw value) of one grouped value under a slot: a value a set
        line folds into a group is keyed and carried as that group."""
        key = self._group_key(raw_value)
        group = slot.folding.get(key)
        if group:
            return group.key, group.raw
        return key, raw_value

    def _slot_rank(self, model, domain, slot):
        """The rank of each key of one slot, as Odoo sorts its groups alone.

        A query grouped by several slots sorts by one before the next, so the
        values of a later slot come as met: one the first group lacks would
        land last. A key without a rank (Others) goes last. ``domain`` is the
        widget's own, before any slot keeps only its listed values: a value
        found only in another slot's Others group ranks as the rest do.
        """
        groupby = slot.groupby
        rank = {}
        for group in model.read_group(
            domain, ["__count"], [groupby], orderby=groupby, lazy=False
        ):
            key = self._fold_group_value(group.get(groupby, False), slot)[0]
            rank.setdefault(key, len(rank))
        return rank

    def _date_ranges(self, groups, slot):
        """The intervals of a date slot's groups by label, as ``read_group``
        bounds them: ``from`` and ``to``, in UTC for a datetime. Empty for
        another slot."""
        groupby = slot.groupby
        return {
            group[groupby]: group["__range"][groupby]
            for group in groups
            if group.get("__range", {}).get(groupby)
        }

    def _empty_dates_period(self):
        """The period the dates without records are drawn over, when the
        widget draws them: its period filter's, or None without one."""
        # Without a date field, its period filters nothing
        if self.show_empty_dates and self.sudo().date_field_id:
            return self._period_bounds()
        return None

    def _empty_date_groups(self, model, slot, ranges, settings):
        """The groups of a date slot for the intervals no record falls in,
        when the settings show them; their intervals are added to
        ``ranges``.

        They run over the widget's period, up to now, when it filters by one,
        records or not, and from the first interval found to the last: a date
        other than the one the period filters may fall outside it, though
        most follow it (a flight's day, its moment filtered).

        :param ranges: the intervals of the slot's groups found, from
            ``_date_ranges``
        :param settings: the widget's, a chart's or a pivot's
        """
        field = model._fields.get(slot.field_name)
        if not (
            settings.show_empty_dates and field and field.type in ("date", "datetime")
        ):
            return []
        groupby = slot.groupby
        is_date = field.type == "date"
        try:
            if is_date:
                moments = [fields.Date.to_date(b["from"]) for b in ranges.values()]
            else:
                moments = [
                    self._utc_to_user_datetime(fields.Datetime.to_datetime(b["from"]))
                    for b in ranges.values()
                ]
        except ValueError:
            # A year before 1000 is bounded without its leading zero
            # ("202-05-01") and does not read back: a mistyped date, stretching
            # the range past what is filled anyway
            return []
        bounds = settings.period_bounds
        if bounds:
            now = self._utc_to_user_datetime(fields.Datetime.now())
            start = bounds[0]
            end = min(bounds[1] - timedelta(microseconds=1), now)
            if is_date:
                start, end = start.date(), end.date()
            if start <= end:
                moments += [start, end]
        if not moments:
            return []
        filled = [
            group
            for group in empty_date_groups(model, groupby, min(moments), max(moments))
            if group[groupby] not in ranges
        ]
        ranges.update(self._date_ranges(filled, slot))
        return filled

    def _drill_value(self, raw_value, ranges):
        """A grouped value as the client sends it back to drill into it: a
        date's group as its interval, since its label cannot be searched.

        :param ranges: the intervals of the slot's date groups
        """
        bounds = ranges.get(raw_value) if isinstance(raw_value, str) else None
        return bounds or self._serialize_for_json(raw_value)

    def _time_order(self, ranges):
        """A sort key putting a date slot's keys in time, the group of the
        records without a date last.

        :param ranges: the intervals of the slot's date groups
        """
        return lambda key: (key not in ranges, ranges.get(key, {}).get("from", ""))

    def _settle_cells(self, matrix_rows, row_totals, col_totals, grand_total):
        """Take the values cells and totals carry as parts; a row keeps the
        two counts behind each share in ``cells_ratio``, for its tooltip.

        :return: (row_totals, col_totals, grand_total), settled
        """

        def settled(values):
            return [settle(value, 2) for value in values]

        for row in matrix_rows:
            ratios = [
                [v.matched, v.total] if isinstance(v, Share) else None
                for v in row["cells"]
            ]
            if any(ratios):
                row["cells_ratio"] = ratios
            row["cells"] = settled(row["cells"])
            if "cells_absolute" in row:
                row["cells_absolute"] = settled(row["cells_absolute"])
        return (
            [settled(totals) for totals in row_totals],
            settled(col_totals),
            settled(grand_total),
        )

    def _blank_zero_cells(self, matrix_rows, measures):
        """Empty the zero cells of the *Blank when zero* measures.

        Runs after the totals are summed: they stay numbers, a total of
        nothing is still a total. The absolute values behind shares are
        emptied alike, so a blank cell has no tooltip of 0.
        """
        blank = [measure.blank_zero for measure in measures]
        if not any(blank):
            return
        num_measures = len(measures)
        for row in matrix_rows:
            for name in ("cells", "cells_absolute"):
                cells = row.get(name)
                if not cells:
                    continue
                for index, value in enumerate(cells):
                    if blank[index % num_measures] and not value:
                        cells[index] = None

    def _group_cell(self, group, settings):
        """Where one ``read_group`` group lands: (row key, row raw values,
        column key, column raw value), folded groups already folded."""
        col_slot = settings.column
        row_values = []
        row_raw_values = []
        for row_slot in settings.rows:
            # A date's groupby includes its interval (e.g., "date:month")
            raw_val = group.get(row_slot.groupby, False)
            key, raw_val = self._fold_group_value(raw_val, row_slot)
            row_raw_values.append(raw_val)
            row_values.append(key)
        col_key = col_raw = None
        if col_slot:
            col_raw = group.get(col_slot.groupby, False)
            col_key, col_raw = self._fold_group_value(col_raw, col_slot)
        return tuple(row_values), row_raw_values, col_key, col_raw

    def _parse_pivot_groups(self, groups, settings, filtered_groups=()):
        """
        Parse read_group results into pivot data structures.

        ``filtered_groups`` holds ``(measure indexes, groups)`` per condition,
        the groups those measures are read from.

        Returns:
            tuple: (row_key_tuples, col_keys, data_map, row_raw_data, col_raw_data)
        """
        row_key_tuples = []  # Preserve Odoo's order from read_group
        col_keys = []
        data_map = {}
        row_raw_data = {}
        col_raw_data = {}
        seen_row_keys = set()
        seen_col_keys = set()
        measures = settings.measures

        for group in groups:
            row_key_tuple, row_raw_values, col_key, col_raw = self._group_cell(
                group, settings
            )

            # Add to list only if not seen (preserves Odoo's order)
            if row_key_tuple not in seen_row_keys:
                row_key_tuples.append(row_key_tuple)
                seen_row_keys.add(row_key_tuple)
                row_raw_data[row_key_tuple] = row_raw_values

            # Add to list only if not seen (preserves Odoo's order)
            if settings.column and col_key not in seen_col_keys:
                col_keys.append(col_key)
                seen_col_keys.add(col_key)
                col_raw_data[col_key] = col_raw

            # Groups folded into one cell add up; a share's base is all the
            # cell's records
            for measure_idx, measure in enumerate(measures):
                if measure.aggregation == "share":
                    value = Share(0, group["__count"])
                elif measure.filtered:
                    continue
                else:
                    value = measure.value(measure_idx, group)
                cell = (row_key_tuple, col_key, measure_idx)
                data_map[cell] = data_map.get(cell, 0) + value

        for measure_indexes, found in filtered_groups:
            for group in found:
                row_key_tuple, _, col_key, _ = self._group_cell(group, settings)
                for measure_idx in measure_indexes:
                    cell = (row_key_tuple, col_key, measure_idx)
                    value = measures[measure_idx].value(measure_idx, group)
                    data_map[cell] = data_map.get(cell, 0) + value

        for cell, value in data_map.items():
            data_map[cell] = round(value, 2)

        # Return data in the order Odoo provided via orderby parameter
        return (
            row_key_tuples,
            col_keys,
            data_map,
            row_raw_data,
            col_raw_data,
        )

    def _measure_header_label(self, measure):
        """Column header for one measure: what is aggregated, and how it is shown.

        Measures can repeat the same aggregate over the same field, so a share
        names the base it is taken from. A configured title replaces the whole
        header, share included — otherwise a short one would be impossible.
        """
        if measure.title:
            return measure.title

        if measure.aggregation == "share":
            label = self.env._("% Matching")
        elif measure.aggregation == "count":
            label = self.env._("Count")
        else:
            field_name = measure.field_name
            try:
                field_description = self.env[self.model_name].fields_get([field_name])
                field_label = field_description.get(field_name, {}).get(
                    "string", field_name
                )
            except Exception:
                field_label = field_name

            agg_labels = {
                "sum": self.env._("Sum"),
                "avg": self.env._("Average"),
                "min": self.env._("Min"),
                "max": self.env._("Max"),
            }
            agg = measure.aggregation
            agg_label = agg_labels.get(agg, agg.capitalize())
            label = f"{agg_label}: {field_label}"

        if measure.condition and measure.aggregation != "share":
            label = f"{label} ({self.env._('filtered')})"

        share_labels = {
            "pct_col": self.env._("% of column"),
            "pct_row": self.env._("% of row"),
            "pct_total": self.env._("% of total"),
            "pct_parent": self.env._("% of parent group"),
        }
        share_label = share_labels.get(measure.show_values_as)
        return f"{label} ({share_label})" if share_label else label

    def _build_pivot_headers(
        self, settings, col_keys, col_raw_data, col_display, display_cache
    ):
        """
        Build row and column headers for pivot table.

        Header generation logic is independent from matrix building and easier
        to test in isolation.

        Returns:
            tuple: (row_headers, col_headers, measure_labels)
        """
        col_slot, measures = settings.column, settings.measures
        row_headers = [slot.label for slot in settings.rows]

        measure_labels = [self._measure_header_label(measure) for measure in measures]

        col_headers = []
        if col_slot:
            # Several measures must be named. A lone one is implied by its
            # column value, unless it is a share or carries a title — or the
            # widget says otherwise
            if len(measures) > 1:
                name_the_measure = True
            elif settings.measure_headers == "always":
                name_the_measure = True
            elif settings.measure_headers == "never":
                name_the_measure = False
            else:
                name_the_measure = any(
                    measure.show_values_as != "absolute" or measure.title
                    for measure in measures
                )

            for col_key in col_keys:
                display_val = self._get_display_value(
                    col_raw_data[col_key], col_slot, col_display, display_cache
                )
                if not name_the_measure:
                    col_headers.append([display_val])
                    continue

                # [column_value, measure_label] creates 2-level header
                # Frontend should render column_value with colspan=num_measures
                for measure_label in measure_labels:
                    col_headers.append([display_val, measure_label])
        else:
            # No columns: show meaningful measure headers (e.g., "Sum: Amount" or "Count")
            col_headers = [[measure_label] for measure_label in measure_labels]

        return row_headers, col_headers, measure_labels

    def _measure_total_axes(self, measure):
        """Along which axes a measure can be totalled.

        A percentage of a base adds up along that base only, to 100%; along
        the other axis it reads a number that means nothing. A share of the
        whole table adds up both ways, a share of the parent group neither
        (down a column every group reads 100% again).

        :return: (along_row, along_col)
        """
        mode = measure.show_values_as
        if mode == "pct_parent":
            return False, False
        if mode == "pct_row":
            return True, False
        if mode == "pct_col":
            return False, True
        return True, True

    def _totals_to_show(self, settings):
        """Which of the configured totals to show: an axis along which no
        measure has a total would be a column or row of blanks.

        :return: (show_row_totals, show_col_totals)
        """
        axes = [self._measure_total_axes(measure) for measure in settings.measures]
        show_row = settings.show_row_totals and any(a[0] for a in axes)
        show_col = settings.show_col_totals and any(a[1] for a in axes)
        return show_row, show_col

    def _pivot_totals(self, matrix_rows, num_cols, settings):
        """The totals of a pivot, each measure on its own: a row's total of
        each measure, each column's total, and the grand total of each
        measure where the two meet.

        A measure is totalled only along the axes where that means something;
        elsewhere its total is None, drawn blank. Column and grand totals are
        taken over the leaf rows: a subtotal row adds those up already. The
        grand total of a percentage is the whole table's share of itself,
        100%, or nothing on an empty base.

        :return: (row_totals, col_totals, grand_total, show_row, show_col)
            with one value per measure in each row total and in the grand
            total, one per column in the column totals
        """
        measures = settings.measures
        num_measures = len(measures)
        axes = [self._measure_total_axes(measure) for measure in measures]
        show_row, show_col = self._totals_to_show(settings)
        leaf_rows = [
            row for row in matrix_rows if not row["hierarchy_meta"].get("is_subtotal")
        ]

        def combined(values):
            return round(sum(values), 2)

        row_totals = []
        if show_row:
            for row in matrix_rows:
                row_totals.append(
                    [
                        (
                            combined(row["cells"][index::num_measures])
                            if along_row
                            else None
                        )
                        for index, (along_row, _along_col) in enumerate(axes)
                    ]
                )

        col_totals = []
        if show_col:
            for col_idx in range(num_cols):
                _along_row, along_col = axes[col_idx % num_measures]
                col_totals.append(
                    combined(
                        row["cells"][col_idx]
                        for row in leaf_rows
                        if col_idx < len(row["cells"])
                    )
                    if along_col
                    else None
                )

        grand_total = []
        if show_row and show_col:
            for index, (along_row, along_col) in enumerate(axes):
                if not (along_row or along_col):
                    grand_total.append(None)
                elif measures[index].show_values_as != "absolute":
                    base = sum(
                        value
                        for row in leaf_rows
                        for value in row["cells_absolute"][index::num_measures]
                    )
                    grand_total.append(100.0 if base else 0.0)
                else:
                    grand_total.append(
                        combined(
                            value
                            for row in leaf_rows
                            for value in row["cells"][index::num_measures]
                        )
                    )

        return row_totals, col_totals, grand_total, show_row, show_col

    def _apply_pivot_percentages(self, matrix_rows, col_keys, measures, data_map):
        """Rewrite the cells of percentage measures as a share of their base.

        Denominators are summed from ``data_map``, i.e. over leaf groups only,
        so a share depends neither on which totals the widget displays nor on
        subtotal rows. Absolute values stay in ``cells_absolute``.

        The parent group of a row is the row group one level up, in the same
        column: a top-level row's parent is the column itself, so with a
        single row dimension this mode reads as the share of the column.

        Mutates ``matrix_rows`` in place.
        """
        modes = [measure.show_values_as for measure in measures]
        if all(mode == "absolute" for mode in modes):
            return

        num_measures = len(measures)
        # Without a column dimension data_map keys the single column as None
        col_positions = list(col_keys) if col_keys else [None]

        col_denominators = defaultdict(float)
        total_denominators = defaultdict(float)
        # Every prefix of a row key, down to the empty one (the column total)
        group_denominators = defaultdict(float)
        for (row_key, col_key, measure_idx), value in data_map.items():
            col_denominators[(col_key, measure_idx)] += value
            total_denominators[measure_idx] += value
            for depth in range(len(row_key) + 1):
                group_denominators[(row_key[:depth], col_key, measure_idx)] += value

        for row in matrix_rows:
            cells = row["cells"]
            row["cells_absolute"] = list(cells)
            parent_key = tuple(row["hierarchy_meta"]["group_key"][:-1])

            row_denominators = defaultdict(float)
            for index, value in enumerate(cells):
                row_denominators[index % num_measures] += value

            for index, value in enumerate(cells):
                measure_idx = index % num_measures
                mode = modes[measure_idx]
                if mode == "absolute":
                    continue
                if mode == "pct_col":
                    col_key = col_positions[index // num_measures]
                    denominator = col_denominators[(col_key, measure_idx)]
                elif mode == "pct_row":
                    denominator = row_denominators[measure_idx]
                elif mode == "pct_parent":
                    col_key = col_positions[index // num_measures]
                    denominator = group_denominators[(parent_key, col_key, measure_idx)]
                else:
                    denominator = total_denominators[measure_idx]
                # An empty base has no share to report
                cells[index] = (
                    round(value / denominator * 100, 2) if denominator else 0.0
                )

    # flake8: noqa: C901
    def _pivot_multidim_to_list_data(self):
        """
        Multi-dimensional pivot table with hierarchical rows and multiple measures.

        Pivot tables inherently require building cross-tabulated data structures from
        linear read_group results. This method orchestrates that transformation.

        TODO Some Performance opportunities (not implemented to avoid over-engineering):
        look into these only if performance is an issue:
        - Memoize read_group calls
        - Lazy row generation
        """
        self.ensure_one()

        settings = self._pivot_settings()
        if not settings.rows:
            raise UserError(self.env._("At least one row dimension required"))

        row_slots, col_slot = settings.rows, settings.column
        measures, slots = settings.measures, settings.slots
        groupby, measure_specs = settings.groupby, settings.measure_specs
        base_domain = self._build_domain()
        # In the domain rather than filtered afterwards, so shares, totals
        # and record counts see only the kept rows
        domain = expression.AND([base_domain, listed_groups_domain(slots)])
        target_model = self.env[self.model_name]

        # Order by groupby fields for chronological sorting
        # For date:month, date:quarter, etc., Odoo sorts by the underlying date
        orderby = ",".join(groupby)
        groups = target_model.read_group(
            domain,
            fields=measure_specs,
            groupby=groupby,
            orderby=orderby,
            lazy=False,
        )
        main_count = len(groups)
        groups += others_groups(target_model, base_domain, measure_specs, slots)
        # One query per condition, for every measure naming it
        by_condition = {}
        for index, measure in enumerate(measures):
            if measure.filtered:
                by_condition.setdefault(repr(measure.condition), []).append(index)
        filtered_groups = []
        for indexes in by_condition.values():
            condition = measures[indexes[0]].condition
            specs = ["__count"]
            for index in indexes:
                specs += measures[index].specs(index)
            found = target_model.read_group(
                expression.AND([domain, condition]),
                fields=specs,
                groupby=groupby,
                lazy=False,
            )
            found += others_groups(
                target_model, expression.AND([base_domain, condition]), specs, slots
            )
            filtered_groups.append((indexes, found))

        (
            row_key_tuples,
            col_keys,
            data_map,
            row_raw_data,
            col_raw_data,
        ) = self._parse_pivot_groups(groups, settings, filtered_groups)
        if len(groups) > main_count:
            # The Others groups, read after the main query, would bring a row
            # the main query lacks after all the rest
            ranks = [
                (
                    self._slot_rank(target_model, base_domain, slot)
                    if slot.groups_policy in ("found", "listed_found")
                    else {}
                )
                for slot in row_slots
            ]
            row_key_tuples.sort(
                key=lambda keys: [
                    rank.get(key, len(rank)) for rank, key in zip(ranks, keys)
                ]
            )
        row_ranges = [self._date_ranges(groups, slot) for slot in row_slots]
        col_ranges = self._date_ranges(groups, col_slot) if col_slot else {}
        # Under another dimension, a date's empty intervals would be repeated
        # under each of its groups
        if len(row_slots) == 1:
            row_slot = row_slots[0]
            filled = self._empty_date_groups(
                target_model, row_slot, row_ranges[0], settings
            )
            for group in filled:
                raw = group[row_slot.groupby]
                row_key_tuples.append((self._group_key(raw),))
                row_raw_data[row_key_tuples[-1]] = [raw]
            if filled:
                in_time = self._time_order(row_ranges[0])
                row_key_tuples.sort(key=lambda keys: in_time(keys[0]))
        row_key_tuples = arrange_keys(row_key_tuples, row_raw_data, row_slots)
        if col_slot:
            # The query sorts by the rows first
            rank = self._slot_rank(target_model, base_domain, col_slot)
            col_keys.sort(key=lambda key: rank.get(key, len(rank)))
            filled = self._empty_date_groups(
                target_model, col_slot, col_ranges, settings
            )
            for group in filled:
                raw = group[col_slot.groupby]
                col_keys.append(self._group_key(raw))
                col_raw_data[col_keys[-1]] = raw
            if filled:
                col_keys.sort(key=self._time_order(col_ranges))
            col_keys, col_raw_data = arrange_flat_keys(col_keys, col_raw_data, col_slot)

        # Each slot's display field, read once for all its records
        row_display = [
            self._read_display_values(
                slot,
                (raws[level] for raws in row_raw_data.values() if len(raws) > level),
            )
            for level, slot in enumerate(row_slots)
        ]
        col_display = (
            self._read_display_values(col_slot, col_raw_data.values())
            if col_slot
            else {}
        )

        # Display value cache: reduces redundant conversions for repeated values
        # (e.g., same country name converted once instead of 50 times)
        display_cache = {}

        row_headers, col_headers, measure_labels = self._build_pivot_headers(
            settings, col_keys, col_raw_data, col_display, display_cache
        )

        # Build matrix rows - always use hierarchical mode
        matrix_rows = self._build_hierarchical_rows(
            row_key_tuples,
            row_raw_data,
            settings,
            row_ranges,
            row_display,
            col_keys,
            data_map,
            display_cache,
        )

        # Before the totals below, so a total along a share's own base reads 100%
        self._apply_pivot_percentages(matrix_rows, col_keys, measures, data_map)

        (
            row_totals,
            col_totals,
            grand_total,
            show_row_totals,
            show_col_totals,
        ) = self._pivot_totals(matrix_rows, len(col_headers), settings)
        row_totals, col_totals, grand_total = self._settle_cells(
            matrix_rows, row_totals, col_totals, grand_total
        )

        self._blank_zero_cells(matrix_rows, measures)

        # Prepare raw column values for drill-down (parallel to col_keys)
        col_raw_values = []
        if col_keys:
            for col_key in col_keys:
                raw_val = col_raw_data.get(col_key, False)
                col_raw_values.append(self._drill_value(raw_val, col_ranges))

        return {
            "type": "pivot_table",
            "row_headers": row_headers,
            "col_headers": col_headers,
            "rows": matrix_rows,
            "row_totals": row_totals,
            "col_totals": col_totals,
            "grand_total": grand_total,
            "show_row_totals": show_row_totals,
            "show_col_totals": show_col_totals,
            "header_orientation": settings.header_orientation,
            "row_label_width": settings.row_label_width,
            # How figures are shaded; the page picks the palette's colours
            "color_scale": settings.color_scale,
            # Drill-down metadata
            "model_name": self.model_name,
            "col_keys": list(col_keys) if col_keys else [],
            "col_raw_values": col_raw_values,  # Raw values parallel to col_keys
            "measure_count": len(measures),
            "measure_formats": [measure.formatting for measure in measures],
            # Headers of the Total column, one per measure
            "measure_labels": measure_labels,
        }

    def _build_hierarchy_tree(self, row_key_tuples):
        """
        Build hierarchical tree from flat row keys.

        Tree structure enables efficient subtotal calculation at each grouping level
        and natural parent-child traversal for hierarchical display.

        Note:
            row_key_tuples is already sorted (by Odoo's orderby parameter in read_group).
            Don't re-sort here to preserve chronological ordering for date fields.

        Example:
            [('Brazil', 'Bob'), ('Brazil', 'Alice'), ('USA', 'John')]
            -> {'Brazil': {children: {'Bob': {}, 'Alice': {}}}, 'USA': {children: {'John': {}}}}
        """
        tree = {}
        for key_tuple in row_key_tuples:
            current = tree
            for i, value in enumerate(key_tuple):
                if value not in current:
                    current[value] = {
                        "children": {},
                        "child_keys": [],
                        "full_key": key_tuple[: i + 1],
                    }
                if i == len(key_tuple) - 1:
                    current[value]["child_keys"].append(key_tuple)
                else:
                    current = current[value]["children"]
        return tree

    def _calculate_subtotal(self, child_keys, col_keys, measures, data_map):
        """Calculate subtotal cells for a group by summing all child rows."""
        subtotal_cells = []
        num_measures = len(measures)

        if col_keys:
            for col_key in col_keys:
                for measure_idx in range(num_measures):
                    total = sum(
                        data_map.get((child_key, col_key, measure_idx), 0)
                        for child_key in child_keys
                    )
                    subtotal_cells.append(round(total, 2))
        else:
            for measure_idx in range(num_measures):
                total = sum(
                    data_map.get((child_key, None, measure_idx), 0)
                    for child_key in child_keys
                )
                subtotal_cells.append(round(total, 2))

        return subtotal_cells

    def _collect_all_leaf_keys(self, node):
        """
        Recursively collect all leaf key tuples under this node.

        Subtotals must include nested levels (e.g., "Brazil" total includes
        all salespeople under Brazil, not just immediate children).
        """
        leaf_keys = []
        if node["child_keys"]:
            leaf_keys.extend(node["child_keys"])
        for child in node["children"].values():
            leaf_keys.extend(self._collect_all_leaf_keys(child))
        return leaf_keys

    def _process_hierarchy_node(
        self,
        node_dict,
        parent_labels,
        indent_level,
        hierarchical_rows,
        row_raw_data,
        settings,
        row_ranges,
        row_display,
        col_keys,
        data_map,
        display_cache,
    ):
        """
        Recursively process tree nodes to build hierarchical rows.

        ``row_ranges`` and ``row_display`` are each row slot's date intervals
        and display field values, in the order of the slots.

        Recursive logic is clearer as a named method rather than a nested function,
        and can be tested independently.

        Note:
            node_dict preserves insertion order (Python 3.7+), which matches Odoo's
            orderby sorting from read_group. Don't re-sort the keys.
        """
        row_slots, measures = settings.rows, settings.measures
        for key in node_dict.keys():
            node = node_dict[key]

            if node["children"]:
                all_leaf_keys = self._collect_all_leaf_keys(node)
                subtotal_cells = self._calculate_subtotal(
                    all_leaf_keys, col_keys, measures, data_map
                )

                sample_raw = row_raw_data[all_leaf_keys[0]]
                display_label = self._get_display_value(
                    sample_raw[indent_level],
                    row_slots[indent_level],
                    row_display[indent_level],
                    display_cache,
                )
                row_labels = parent_labels + [display_label]
                row_labels.extend([""] * (len(row_slots) - len(row_labels)))

                hierarchical_rows.append(
                    {
                        "id": f"subtotal_{len(hierarchical_rows)}",
                        "row_labels": row_labels,
                        "cells": subtotal_cells,
                        "hierarchy_meta": {
                            "level": indent_level,
                            "is_subtotal": True,
                            "group_key": list(node["full_key"]),
                        },
                    }
                )

                self._process_hierarchy_node(
                    node["children"],
                    parent_labels + [display_label],
                    indent_level + 1,
                    hierarchical_rows,
                    row_raw_data,
                    settings,
                    row_ranges,
                    row_display,
                    col_keys,
                    data_map,
                    display_cache,
                )
            else:
                row_key_tuple = node["child_keys"][0]
                raw_values = row_raw_data[row_key_tuple]

                # Parent values already shown in subtotal rows - leave empty
                # to avoid repetition in the hierarchy display. A listed
                # group the data has nothing for stops at its own level.
                row_labels = []
                for idx in range(len(row_slots)):
                    if idx < indent_level or idx >= len(raw_values):
                        row_labels.append("")
                    else:
                        display_val = self._get_display_value(
                            raw_values[idx],
                            row_slots[idx],
                            row_display[idx],
                            display_cache,
                        )
                        row_labels.append(display_val)

                cells = []
                num_measures = len(measures)
                if col_keys:
                    for col_key in col_keys:
                        for measure_idx in range(num_measures):
                            val = data_map.get((row_key_tuple, col_key, measure_idx), 0)
                            cells.append(val)
                else:
                    for measure_idx in range(num_measures):
                        val = data_map.get((row_key_tuple, None, measure_idx), 0)
                        cells.append(val)

                # Find which column contains the leaf label (for highlighting)
                highlight_column = indent_level

                # Store raw values for drill-down (preserve tuples as lists for JSON)
                raw_values_list = [
                    self._drill_value(raw, ranges)
                    for raw, ranges in zip(raw_values, row_ranges)
                ]

                hierarchical_rows.append(
                    {
                        "id": len(hierarchical_rows),
                        "row_labels": row_labels,
                        "cells": cells,
                        "raw_values": raw_values_list,  # Store raw values for drill-down
                        "hierarchy_meta": {
                            "level": indent_level,
                            "highlight_column": highlight_column,
                            "is_subtotal": False,
                            "group_key": list(row_key_tuple),
                        },
                    }
                )

    def _build_hierarchical_rows(
        self,
        row_key_tuples,
        row_raw_data,
        settings,
        row_ranges,
        row_display,
        col_keys,
        data_map,
        display_cache,
    ):
        """Build hierarchical rows with subtotals at each dimension level."""
        hierarchical_rows = []
        tree = self._build_hierarchy_tree(row_key_tuples)

        self._process_hierarchy_node(
            tree,
            [],
            0,
            hierarchical_rows,
            row_raw_data,
            settings,
            row_ranges,
            row_display,
            col_keys,
            data_map,
            display_cache,
        )

        return hierarchical_rows

    def _build_drilldown_dimension_domain(self, dimension_filters):
        """
        Build domain clauses from dimension filters with validation.

        Args:
            dimension_filters: List of dicts with 'field_name' and 'value' keys
                Example: [{"field_name": "country_id", "value": [5, "USA"]}, ...]

        Returns:
            list: Odoo domain clauses

        Note:
            A date's group comes as its interval, ``from`` and ``to``. Its
            label (e.g., "April 2025") cannot be searched and is skipped.
        """

        domain = []
        target_model = self.env[self.model_name]

        for dim_filter in dimension_filters:
            field_name = dim_filter["field_name"]
            raw_val = dim_filter["value"]

            # The Others category of a Top N chart: everything it did not keep
            if is_others(raw_val):
                domain.extend(excluding(field_name, raw_val["others_of"]))
                continue
            # A group a set line folds several values into
            if is_folded(raw_val):
                domain.append((field_name, "in", raw_val["group_of"]))
                continue
            # A date's group, sent as its interval
            if isinstance(raw_val, dict) and "from" in raw_val:
                domain.extend(
                    [
                        (field_name, ">=", raw_val["from"]),
                        (field_name, "<", raw_val["to"]),
                    ]
                )
                continue

            # Get field type to validate value compatibility
            field_obj = target_model._fields.get(field_name)

            # Skip date/datetime fields with invalid values (grouped display strings)
            if field_obj and field_obj.type in ("date", "datetime"):
                # Check if value is a valid date type or can be parsed
                if not isinstance(raw_val, (date, datetime)):
                    # Try to parse if it's a string in ISO format
                    if isinstance(raw_val, str):
                        try:
                            if field_obj.type == "date":
                                datetime.strptime(raw_val, "%Y-%m-%d")
                            else:
                                datetime.fromisoformat(raw_val)
                        except (ValueError, TypeError):
                            # Invalid date format - skip this dimension in drill-down
                            continue
                    else:
                        # Not a date and not a parseable string - skip
                        continue

            # Handle Many2one: [id, name] -> id
            if isinstance(raw_val, (list, tuple)) and len(raw_val) == 2:
                domain.append((field_name, "=", raw_val[0]))
            elif raw_val is False:
                domain.append((field_name, "=", False))
            else:
                domain.append((field_name, "=", raw_val))

        return domain

    def _make_drilldown_action(self, domain, name=None):
        """
        Create standard drill-down action dict.

        Args:
            domain: Odoo domain for filtering records
            name: Optional action name (defaults to widget name)

        Returns:
            dict: ir.actions.act_window configuration
        """
        self.ensure_one()
        return drilldown_action(self.env, self.model_name, domain, name or self.name)

    @api.private
    def get_dataset_action(self):
        """Every record the widget is drawn from, in the view closest to the
        widget: a chart as a graph grouped as the chart is, a pivot table as
        a pivot with its rows, column and measures, anything else as a list.

        A starting point rather than a copy: Odoo aggregates a field with
        the field's own aggregator, and has no top N, display fields, shares
        or measure conditions.
        """
        self.ensure_one()
        view_type, view_context = self._dataset_view()
        # Listed only draws the widget from the listed records alone; the
        # other policies draw it from every record
        if view_type == "pivot":
            slots = self._pivot_settings().slots
        elif view_type == "graph":
            slots = self._chart_settings().slots
        else:
            slots = []
        domain = expression.AND(
            [
                self._build_domain(),
                [
                    (slot.field_name, "in", slot.listed_values)
                    for slot in slots
                    if slot.groups_policy == "listed"
                ],
            ]
        )
        return drilldown_action(
            self.env,
            self.model_name,
            domain,
            self.name,
            view_type=view_type,
            view_context=view_context,
        )

    def _dataset_view(self):
        """The view type and the context keys that lay it out like the widget.

        :returns: (view type, context)
        """
        if self.widget_type == "chart":
            settings = self._chart_settings()
            context = {
                "graph_mode": settings.chart_type,
                "graph_groupbys": [slot.groupby for slot in settings.slots],
            }
            if settings.measure.aggregation != "count":
                context["graph_measure"] = settings.measure.field_name
            return "graph", context
        if self.widget_type == "table" and self.table_mode == "pivot":
            settings = self._pivot_settings()
            return "pivot", {
                "pivot_row_groupby": [slot.groupby for slot in settings.rows],
                "pivot_column_groupby": (
                    [settings.column.groupby] if settings.column else []
                ),
                "pivot_measures": [measure.field_name for measure in settings.measures],
            }
        return "list", {}

    @api.private
    def get_cell_drilldown_action(self, row_values, col_value=None, measure_idx=0):
        """
        Build domain for pivot table cell drill-down and return action.

        Args:
            row_values: List of raw dimension values [country_id, salesperson_id, ...]
            col_value: Raw column dimension value (optional)
            measure_idx: Measure index (for future multi-measure support)

        Returns:
            dict: ir.actions.act_window to open list view
        """
        self.ensure_one()

        # Get base domain (includes period filters + custom domain from widget config)
        base_domain = self._build_domain()

        settings = self._pivot_settings()
        col_slot, measures = settings.column, settings.measures

        # Build dimension filters list
        dimension_filters = []

        # Add row dimensions
        for idx, row_slot in enumerate(settings.rows):
            if idx < len(row_values):
                dimension_filters.append(
                    {
                        "field_name": row_slot.field_name,
                        "value": row_values[idx],
                    }
                )

        # Add column dimension if present
        if col_slot and col_value is not None:
            dimension_filters.append(
                {
                    "field_name": col_slot.field_name,
                    "value": col_value,
                }
            )

        # Build cell-specific domain using reusable helper
        cell_domain = self._build_drilldown_dimension_domain(dimension_filters)

        # Combine domains
        final_domain = expression.AND([base_domain, cell_domain])
        # A measure with a condition opens the records it matches
        if 0 <= measure_idx < len(measures):
            condition = measures[measure_idx].condition
            if condition:
                final_domain = expression.AND([final_domain, condition])

        return self._make_drilldown_action(final_domain)

    @api.private
    def get_chart_drilldown_action(self, x_value, series_value=None):
        """
        Build domain for chart drill-down and return action.

        Args:
            x_value: Value from X-axis field (date, category, etc.)
            series_value: Value from series field (optional)

        Returns:
            dict: ir.actions.act_window to open list view

        Note:
            The values are of the fields of the chart's axis and series, as
            its settings name them; any chart type.
        """
        self.ensure_one()

        # Get base domain (includes period filters + custom domain)
        base_domain = self._build_domain()
        settings = self._chart_settings()

        # Build dimension filters list
        dimension_filters = []

        # Add X-axis filter
        if x_value is not None:
            dimension_filters.append(
                {
                    "field_name": settings.axis.field_name,
                    "value": x_value,
                }
            )

        # Add series filter if present
        if settings.series and series_value is not None:
            dimension_filters.append(
                {
                    "field_name": settings.series.field_name,
                    "value": series_value,
                }
            )

        # Build chart-specific domain using reusable helper
        chart_domain = self._build_drilldown_dimension_domain(dimension_filters)

        # Combine domains
        final_domain = expression.AND([base_domain, chart_domain])

        return self._make_drilldown_action(final_domain)
