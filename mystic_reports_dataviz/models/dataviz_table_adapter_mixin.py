import itertools
import logging
from collections import defaultdict
from datetime import date, datetime

from odoo import models
from odoo.osv import expression

from ..tools.drilldown import drilldown_action
from ..tools.listed_groups import listed_group_values, lists_groups
from .dataviz_data_formatter_mixin import OTHERS, excluding


def is_others(raw_value):
    """Whether a grouped value is the Others group: everything a slot's group
    set did not list, carried as the values it did."""
    return isinstance(raw_value, dict) and "others_of" in raw_value


_logger = logging.getLogger(__name__)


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

    def _get_pivot_field_config(self, field_obj, display_field_obj):
        """Build field config dict for pivot dimensions."""
        if not field_obj:
            return None

        return {
            "name": field_obj.name,
            "label": field_obj.field_description,
            "relation": field_obj.relation,
            "display_field": display_field_obj.name if display_field_obj else None,
        }

    def _try_custom_display(self, raw_value, display_field, relation):
        """
        Fetch custom display value from the related record.

        Users can configure custom display fields (e.g., show 'code' instead of
        'name' for products) for more meaningful pivot labels.
        """
        if not display_field or not relation:
            return None

        if not isinstance(raw_value, (list, tuple)) or len(raw_value) != 2:
            return None

        record_id = raw_value[0]
        if not isinstance(record_id, int) or record_id <= 0:
            return None

        try:
            record = self.env[relation].browse(record_id).exists()
            if record:
                value = record[display_field]
                if value:
                    return str(value).strip()
        except Exception:
            _logger.info(
                "Failed to fetch custom display %s(%s)", relation, display_field
            )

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

    def _get_display_value(self, raw_value, config, display_cache=None):
        """
        Get display value with optional caching.

        Pivot tables often repeat the same values (e.g., same country appears in many
        rows). Caching avoids redundant conversions for improved performance.
        """
        if is_others(raw_value):
            return (config or {}).get("others_label") or self.env._("Others")

        if not config:
            return self._label_group_value(
                raw_value, self._serialize_value(raw_value), None
            )

        # Check cache first
        if display_cache is not None:
            cache_key = (self._serialize_value(raw_value), config.get("name"))
            if cache_key in display_cache:
                return display_cache[cache_key]

        custom = self._try_custom_display(
            raw_value, config.get("display_field"), config.get("relation")
        )
        if custom:
            result = custom
        else:
            serialized = self._serialize_value(raw_value)
            result = self._get_field_label(
                self.sudo().model_id.model, config["name"], serialized
            )

        field = self.env[self.model_name]._fields.get(config["name"])
        result = self._label_group_value(
            raw_value, result, field.type if field else None
        )

        # Store in cache if provided
        if display_cache is not None:
            cache_key = (self._serialize_value(raw_value), config.get("name"))
            display_cache[cache_key] = result

        return result

    def _simple_to_table_data(self):
        self.ensure_one()

        domain = self._build_domain()
        target_model = self.env[self.model_name]

        limit = self.max_records or None

        if self.sudo().simple_sort_field_id:
            sort_order = (
                self.simple_sort_order.upper() if self.simple_sort_order else "DESC"
            )
            order = f"{self.sudo().simple_sort_field_id.name} {sort_order}"
        else:
            order = "id DESC"

        try:
            records = target_model.search(domain, limit=limit, order=order)
        except Exception as e:
            return {"error": f"search failed: {str(e)}"}

        if not records:
            return {
                "type": "simple_table",
                "col_headers": [],
                "rows": [],
            }

        if self.sudo().table_field_ids:
            field_configs = [
                {
                    "name": f.field_id.name,
                    "label": f.title or f.field_id.field_description,
                }
                for f in self.sudo().table_field_ids.sorted("sequence")
            ]
        else:
            fields_get = target_model.fields_get()
            default_fields = ["name", "display_name", "create_date"]
            field_configs = [
                {"name": fname, "label": fdata.get("string", fname)}
                for fname, fdata in fields_get.items()
                if fname in default_fields and fdata.get("store", True)
            ]

        if not field_configs:
            return {"error": "No fields available for table display"}

        col_headers = [fc["label"] for fc in field_configs]

        rows = []
        for record in records:
            cells = []
            for field_config in field_configs:
                fname = field_config["name"]
                try:
                    value = record[fname]
                    serialized = self._serialize_value(value)
                    cell_value = self._get_field_label(
                        self.model_name, fname, serialized
                    )
                    cells.append(cell_value)
                except Exception:
                    cells.append("")
            rows.append({"id": record.id, "cells": cells})

        return {
            "type": "simple_table",
            "col_headers": col_headers,
            "rows": rows,
            "header_orientation": self.table_header_orientation,
            "has_period_type_mismatch": self.has_period_type_mismatch,
        }

    def _pivot_to_list_data(self):
        """
        Main pivot table data fetcher.

        Uses multi-dimensional pivot logic. Legacy single-row configuration
        should be migrated to pivot_dimension_ids via migration script.
        """
        self.ensure_one()
        return self._pivot_multidim_to_list_data()

    def _extract_multidim_config(self):
        """
        Extract a pivot configuration from widget settings.

        Config extraction is orthogonal to data processing and can be tested independently.
        Separating this makes the main pivot logic easier to follow.

        Returns:
            tuple: (row_configs, col_config, measure_configs, groupby, measure_specs)
        """
        row_dimensions = (
            self.sudo().pivot_dimension_ids.sorted("sequence")
            if hasattr(self, "pivot_dimension_ids")
            else []
        )
        measures = (
            self.sudo().pivot_measure_ids.sorted("sequence")
            if hasattr(self, "pivot_measure_ids")
            else []
        )

        row_configs = []
        groupby = []

        for dim in row_dimensions:
            field_name = dim.sudo().field_id.name

            # Apply date granularity if specified
            if dim.date_granularity:
                groupby_field = f"{field_name}:{dim.date_granularity}"
                groupby.append(groupby_field)
            else:
                groupby_field = field_name
                groupby.append(field_name)

            row_configs.append(
                {
                    "name": field_name,
                    "groupby_field": groupby_field,  # Track the actual groupby key
                    "label": dim.title or dim.sudo().field_id.field_description,
                    "relation": dim.sudo().field_id.relation,
                    "display_field": (
                        dim.sudo().display_field_id.name
                        if dim.sudo().display_field_id
                        else None
                    ),
                    **self._groups_config(
                        dim.sudo().field_id,
                        dim.groups_policy,
                        dim.sudo().group_set_id,
                        dim.others_label,
                    ),
                }
            )

        # Column dimension is optional - allows single-dimension pivots
        col_config = None
        col_field = self.sudo().pivot_col_field_id
        if col_field:
            col_field_name = col_field.name

            # Apply date granularity if specified
            if self.sudo().pivot_col_date_granularity:
                col_groupby_field = (
                    f"{col_field_name}:{self.sudo().pivot_col_date_granularity}"
                )
                groupby.append(col_groupby_field)
            else:
                col_groupby_field = col_field_name
                groupby.append(col_field_name)

            col_display_field = self.sudo().pivot_col_display_field_id
            col_config = {
                "name": col_field_name,
                "groupby_field": col_groupby_field,  # Track actual groupby key
                "label": col_field.field_description,
                "relation": col_field.relation,
                "display_field": col_display_field.name if col_display_field else None,
                **self._groups_config(
                    col_field,
                    self.pivot_col_groups_policy,
                    self.sudo().pivot_col_group_set_id,
                    self.pivot_col_others_label,
                ),
            }

        measure_specs = []
        measure_configs = []

        if measures:
            for measure in measures:
                if measure.aggregation == "count":
                    measure_specs.append("__count")
                    measure_configs.append(
                        {
                            "field_name": "__count",
                            "aggregation": "count",
                            "decimals": measure.decimals,
                            "show_values_as": measure.show_values_as,
                            "blank_zero": measure.blank_zero,
                            "title": measure.title,
                        }
                    )
                else:
                    field_obj = measure.sudo().field_id
                    field_name = field_obj.name
                    agg = measure.aggregation
                    measure_specs.append(f"{field_name}:{agg}")
                    measure_configs.append(
                        {
                            "field_name": field_name,
                            "aggregation": agg,
                            "field_type": field_obj.ttype,
                            "field_description": field_obj.field_description,
                            "format_as_time": measure.format_as_time,
                            "decimals": measure.decimals,
                            "show_values_as": measure.show_values_as,
                            "blank_zero": measure.blank_zero,
                            "title": measure.title,
                        }
                    )
        else:
            measure_specs.append("__count")
            measure_configs.append(
                {
                    "field_name": "__count",
                    "aggregation": "count",
                    "show_values_as": "absolute",
                }
            )

        return row_configs, col_config, measure_configs, groupby, measure_specs

    def _groups_config(self, field, policy, group_set, others_label):
        """The listed-groups part of a slot's config: the policy as it applies
        to the field, the listed groups in the set's order — a group's value
        is what a domain compares the field with, its key what read_group's
        value serializes to — and the name of the Others group. An empty set
        lists nothing, so the groups are shown as found."""
        listed = listed_group_values(field, policy, group_set)
        return {
            "groups_policy": (
                policy if lists_groups(field, policy) and listed else "found"
            ),
            "listed": [
                {
                    "value": raw[0] if isinstance(raw, tuple) else raw,
                    "raw": raw,
                    "key": self._serialize_value(raw),
                }
                for raw in listed
            ],
            "others_label": others_label or "",
        }

    def _listed_groups_domain(self, slots, as_others=()):
        """What the listed groups keep of the records.

        A slot (row dimension or column) whose policy drops unlisted values
        (*Listed only*, *Listed, rest as Others*) keeps only its listed
        values, so totals, shares and record counts see only the kept rows.
        The slots in ``as_others`` (indexes into ``slots``) keep the unlisted
        values instead: that is the Others group's share of the records,
        unset values included.
        """
        domain = []
        for index, config in enumerate(slots):
            if config["groups_policy"] not in ("listed", "listed_others"):
                continue
            values = [group["value"] for group in config["listed"]]
            if index in as_others:
                domain.extend(excluding(config["name"], values))
            else:
                domain.append((config["name"], "in", values))
        return domain

    def _pivot_others_groups(self, domain, measure_specs, slots):
        """The groups of the Others rows and columns, read from their own
        records.

        Adding up the displayed groups would be wrong for an average, a
        minimum or a maximum, so each Others group is one more ``read_group``
        over the records the listed groups left out, grouped by the other
        slots (the sub-rows of an Others row, the column of an Others row,
        the rows of an Others column). With several *Listed, rest as Others*
        slots every combination of them being Others is one such query; the
        main query is the combination where none is.

        :return: groups shaped like the main query's, the Others slots
            carrying ``{"others_of": [listed values]}``
        """
        others_slots = [
            index
            for index, config in enumerate(slots)
            if config["groups_policy"] == "listed_others"
        ]
        target_model = self.env[self.model_name]
        groups = []
        for size in range(1, len(others_slots) + 1):
            for as_others in itertools.combinations(others_slots, size):
                groupby = [
                    config["groupby_field"]
                    for index, config in enumerate(slots)
                    if index not in as_others
                ]
                found = target_model.read_group(
                    expression.AND(
                        [domain, self._listed_groups_domain(slots, as_others)]
                    ),
                    fields=measure_specs,
                    groupby=groupby,
                    orderby=",".join(groupby) or False,
                    lazy=False,
                )
                for group in found:
                    # Without groupby read_group reports one empty group
                    if not group.get("__count"):
                        continue
                    for index in as_others:
                        config = slots[index]
                        group[config["groupby_field"]] = {
                            "others_of": [g["value"] for g in config["listed"]]
                        }
                    groups.append(group)
        return groups

    def _group_key(self, raw_value):
        """The dict key of one grouped value."""
        return OTHERS if is_others(raw_value) else self._serialize_value(raw_value)

    def _arrange_keys(self, key_tuples, raw_data, configs):
        """The keys of the row dimensions (or of the column, as one-element
        tuples) in display order, listed groups included even when the data
        has none of their records.

        At each level: the listed groups in listed order, then the groups the
        data has that were not listed, as the data ordered them, then Others.
        A listed group with no data gets a key that stops at its own level, so
        it is drawn as one row of empty cells rather than as the parent of
        nothing. Raw values of the added keys are put in ``raw_data``.
        """

        def arrange(level, prefix, prefix_raw, keys):
            config = configs[level]
            found = []
            children = defaultdict(list)
            for key in keys:
                value = key[level]
                if value not in children:
                    found.append(value)
                children[value].append(key)

            listed = (
                {group["key"]: group["raw"] for group in config["listed"]}
                if config["groups_policy"] != "found"
                else {}
            )
            ordered = list(listed)
            ordered.extend(v for v in found if v not in listed and v != OTHERS)
            if OTHERS in found:
                ordered.append(OTHERS)

            arranged = []
            for value in ordered:
                if value in children:
                    raw = raw_data[children[value][0]][level]
                else:
                    raw = listed[value]
                sub_prefix = prefix + (value,)
                sub_raw = prefix_raw + [raw]
                if level + 1 < len(configs):
                    deeper = arrange(
                        level + 1, sub_prefix, sub_raw, children.get(value, [])
                    )
                    if deeper:
                        arranged.extend(deeper)
                        continue
                arranged.append(sub_prefix)
                raw_data.setdefault(sub_prefix, sub_raw)
            return arranged

        return arrange(0, (), [], key_tuples)

    def _arrange_col_keys(self, col_keys, col_raw_data, col_config):
        """The column keys in display order, through ``_arrange_keys``.

        :return: (col_keys, col_raw_data)
        """
        raw_by_tuple = {(key,): [col_raw_data[key]] for key in col_keys}
        arranged = self._arrange_keys(
            [(key,) for key in col_keys], raw_by_tuple, [col_config]
        )
        return (
            [key_tuple[0] for key_tuple in arranged],
            {key_tuple[0]: raw_by_tuple[key_tuple][0] for key_tuple in arranged},
        )

    def _blank_zero_cells(self, matrix_rows, measure_configs):
        """Empty the zero cells of the *Blank when zero* measures.

        Runs after the totals are summed: they stay numbers, a total of
        nothing is still a total. The absolute values behind shares are
        emptied alike, so a blank cell has no tooltip of 0.
        """
        blank = [bool(config.get("blank_zero")) for config in measure_configs]
        if not any(blank):
            return
        num_measures = len(measure_configs)
        for row in matrix_rows:
            for name in ("cells", "cells_absolute"):
                cells = row.get(name)
                if not cells:
                    continue
                for index, value in enumerate(cells):
                    if blank[index % num_measures] and not value:
                        cells[index] = None

    def _parse_pivot_groups(self, groups, row_configs, col_config, measure_configs):
        """
        Parse read_group results into pivot data structures.

        Dict keys must be hashable - raw values (tuples/lists from Odoo) aren't
        guaranteed stable. Serialization normalizes them for use as dict keys.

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

        for group in groups:
            row_values = []
            row_raw_values = []

            for idx, row_config in enumerate(row_configs):
                # Use groupby_field which includes interval (e.g., "date:month")
                raw_val = group.get(row_config["groupby_field"], False)

                row_raw_values.append(raw_val)
                row_values.append(self._group_key(raw_val))

            row_key_tuple = tuple(row_values)

            # Add to list only if not seen (preserves Odoo's order)
            if row_key_tuple not in seen_row_keys:
                row_key_tuples.append(row_key_tuple)
                seen_row_keys.add(row_key_tuple)
                row_raw_data[row_key_tuple] = row_raw_values

            col_key = None
            if col_config:
                # Use groupby_field for column too
                col_raw = group.get(col_config["groupby_field"], False)

                col_key = self._group_key(col_raw)

                # Add to list only if not seen (preserves Odoo's order)
                if col_key not in seen_col_keys:
                    col_keys.append(col_key)
                    seen_col_keys.add(col_key)
                    col_raw_data[col_key] = col_raw

            for measure_idx, measure_config in enumerate(measure_configs):
                field_name = measure_config["field_name"]
                measure_val = group.get(field_name, 0) or 0
                data_map[(row_key_tuple, col_key, measure_idx)] = round(measure_val, 2)

        # Return data in the order Odoo provided via orderby parameter
        return (
            row_key_tuples,
            col_keys,
            data_map,
            row_raw_data,
            col_raw_data,
        )

    def _measure_header_label(self, measure_config):
        """Column header for one measure: what is aggregated, and how it is shown.

        Measures can repeat the same aggregate over the same field, so a share
        names the base it is taken from. A configured title replaces the whole
        header, share included — otherwise a short one would be impossible.
        """
        if measure_config.get("title"):
            return measure_config["title"]

        if measure_config["aggregation"] == "count":
            label = self.env._("Count")
        else:
            field_name = measure_config["field_name"]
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
            agg = measure_config["aggregation"]
            agg_label = agg_labels.get(agg, agg.capitalize())
            label = f"{agg_label}: {field_label}"

        share_labels = {
            "pct_col": self.env._("% of column"),
            "pct_row": self.env._("% of row"),
            "pct_total": self.env._("% of total"),
        }
        share_label = share_labels.get(measure_config.get("show_values_as"))
        return f"{label} ({share_label})" if share_label else label

    def _build_pivot_headers(
        self,
        row_configs,
        col_config,
        col_keys,
        col_raw_data,
        measure_configs,
        display_cache,
    ):
        """
        Build row and column headers for pivot table.

        Header generation logic is independent from matrix building and easier
        to test in isolation.

        Returns:
            tuple: (row_headers, col_headers)
        """
        row_headers = [rc["label"] for rc in row_configs]

        measure_labels = [
            self._measure_header_label(measure_config)
            for measure_config in measure_configs
        ]

        col_headers = []
        if col_config:
            # A lone absolute measure is implied by its column value; a share
            # still has to say what it is a share of
            name_the_measure = len(measure_configs) > 1 or any(
                config.get("show_values_as", "absolute") != "absolute"
                or config.get("title")
                for config in measure_configs
            )

            for col_key in col_keys:
                display_val = self._get_display_value(
                    col_raw_data[col_key], col_config, display_cache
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

        return row_headers, col_headers

    def _totals_to_show(self, measure_configs):
        """Which of the configured totals are meaningful for these measures.

        Summed along its own base a share reads 100%; along the other axis it
        reads a number that means nothing, so that total is dropped rather than
        rendered as an authoritative-looking percentage.

        :return: (show_row_totals, show_col_totals)
        """
        show_row = self.pivot_show_row_totals
        show_col = self.pivot_show_col_totals

        modes = {config.get("show_values_as", "absolute") for config in measure_configs}
        if modes == {"pct_col"}:
            show_row = False
        elif modes == {"pct_row"}:
            show_col = False
        return show_row, show_col

    def _apply_pivot_percentages(
        self, matrix_rows, col_keys, measure_configs, data_map
    ):
        """Rewrite the cells of percentage measures as a share of their base.

        Denominators are summed from ``data_map``, i.e. over leaf groups only,
        so a share depends neither on which totals the widget displays nor on
        subtotal rows. Absolute values stay in ``cells_absolute``.

        Mutates ``matrix_rows`` in place.
        """
        modes = [config.get("show_values_as", "absolute") for config in measure_configs]
        if all(mode == "absolute" for mode in modes):
            return

        num_measures = len(measure_configs)
        # Without a column dimension data_map keys the single column as None
        col_positions = list(col_keys) if col_keys else [None]

        col_denominators = defaultdict(float)
        total_denominators = defaultdict(float)
        for (_row_key, col_key, measure_idx), value in data_map.items():
            col_denominators[(col_key, measure_idx)] += value
            total_denominators[measure_idx] += value

        for row in matrix_rows:
            cells = row["cells"]
            row["cells_absolute"] = list(cells)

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

        (
            row_configs,
            col_config,
            measure_configs,
            groupby,
            measure_specs,
        ) = self._extract_multidim_config()

        if not row_configs:
            return {"error": "At least one row dimension required"}

        slots = row_configs + ([col_config] if col_config else [])
        base_domain = self._build_domain()
        # In the domain rather than filtered afterwards, so shares, totals
        # and record counts see only the kept rows
        domain = expression.AND([base_domain, self._listed_groups_domain(slots)])
        target_model = self.env[self.model_name]

        try:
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
            groups += self._pivot_others_groups(base_domain, measure_specs, slots)
        except Exception as e:
            return {"error": f"read_group failed: {str(e)}"}

        (
            row_key_tuples,
            col_keys,
            data_map,
            row_raw_data,
            col_raw_data,
        ) = self._parse_pivot_groups(groups, row_configs, col_config, measure_configs)
        row_key_tuples = self._arrange_keys(row_key_tuples, row_raw_data, row_configs)
        if col_config:
            col_keys, col_raw_data = self._arrange_col_keys(
                col_keys, col_raw_data, col_config
            )

        # Display value cache: reduces redundant conversions for repeated values
        # (e.g., same country name converted once instead of 50 times)
        display_cache = {}

        row_headers, col_headers = self._build_pivot_headers(
            row_configs,
            col_config,
            col_keys,
            col_raw_data,
            measure_configs,
            display_cache,
        )

        # Build matrix rows - always use hierarchical mode
        matrix_rows = self._build_hierarchical_rows(
            row_key_tuples,
            row_raw_data,
            row_configs,
            col_keys,
            measure_configs,
            data_map,
            display_cache,
        )

        # Before the totals below, so a total along a share's own base reads 100%
        self._apply_pivot_percentages(matrix_rows, col_keys, measure_configs, data_map)

        # Calculate totals
        row_totals = []
        col_totals = []
        grand_total = 0
        show_row_totals, show_col_totals = self._totals_to_show(measure_configs)

        if show_row_totals:
            # Row total = sum of all cells in that row
            for row in matrix_rows:
                row_totals.append(round(sum(row["cells"]), 2))

        if show_col_totals:
            # Column totals: sum down each column (only data rows, not subtotals)
            num_cols = len(col_headers)
            for col_idx in range(num_cols):
                col_total = sum(
                    row["cells"][col_idx]
                    for row in matrix_rows
                    if col_idx < len(row["cells"])
                    and not row.get("hierarchy_meta", {}).get("is_subtotal", False)
                )
                col_totals.append(round(col_total, 2))
            grand_total = round(sum(col_totals), 2)
        elif show_row_totals:
            grand_total = round(sum(row_totals), 2)

        self._blank_zero_cells(matrix_rows, measure_configs)

        # Prepare raw column values for drill-down (parallel to col_keys)
        col_raw_values = []
        if col_keys:
            for col_key in col_keys:
                raw_val = col_raw_data.get(col_key, False)
                col_raw_values.append(self._serialize_for_json(raw_val))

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
            "header_orientation": self.table_header_orientation,
            "row_label_width": self.table_row_label_width,
            "has_period_type_mismatch": self.has_period_type_mismatch,
            # Drill-down metadata
            "model_name": self.model_name,
            "col_keys": list(col_keys) if col_keys else [],
            "col_raw_values": col_raw_values,  # Raw values parallel to col_keys
            "measure_count": len(measure_configs),
            "measure_configs": measure_configs,  # Pass measure metadata to frontend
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
                        "label": value,
                        "order": len(current),  # Preserve insertion order
                    }
                if i == len(key_tuple) - 1:
                    current[value]["child_keys"].append(key_tuple)
                else:
                    current = current[value]["children"]
        return tree

    def _calculate_subtotal(self, child_keys, col_keys, measure_configs, data_map):
        """Calculate subtotal cells for a group by summing all child rows."""
        subtotal_cells = []
        num_measures = len(measure_configs)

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
        row_configs,
        col_keys,
        measure_configs,
        data_map,
        display_cache,
    ):
        """
        Recursively process tree nodes to build hierarchical rows.

        Recursive logic is clearer as a named method rather than a nested function,
        and can be tested independently.

        Note:
            node_dict preserves insertion order (Python 3.7+), which matches Odoo's
            orderby sorting from read_group. Don't re-sort the keys.
        """
        for key in node_dict.keys():
            node = node_dict[key]

            if node["children"]:
                all_leaf_keys = self._collect_all_leaf_keys(node)
                subtotal_cells = self._calculate_subtotal(
                    all_leaf_keys, col_keys, measure_configs, data_map
                )

                sample_raw = row_raw_data[all_leaf_keys[0]]
                display_label = self._get_display_value(
                    sample_raw[indent_level],
                    row_configs[indent_level],
                    display_cache,
                )
                row_labels = parent_labels + [display_label]
                row_labels.extend([""] * (len(row_configs) - len(row_labels)))

                hierarchical_rows.append(
                    {
                        "id": f"subtotal_{len(hierarchical_rows)}",
                        "row_labels": row_labels,
                        "cells": subtotal_cells,
                        "hierarchy_meta": {
                            "level": indent_level,
                            "is_subtotal": True,
                        },
                    }
                )

                self._process_hierarchy_node(
                    node["children"],
                    parent_labels + [display_label],
                    indent_level + 1,
                    hierarchical_rows,
                    row_raw_data,
                    row_configs,
                    col_keys,
                    measure_configs,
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
                for idx in range(len(row_configs)):
                    if idx < indent_level or idx >= len(raw_values):
                        row_labels.append("")
                    else:
                        display_val = self._get_display_value(
                            raw_values[idx], row_configs[idx], display_cache
                        )
                        row_labels.append(display_val)

                cells = []
                num_measures = len(measure_configs)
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
                raw_values_list = [self._serialize_for_json(rv) for rv in raw_values]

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
                        },
                    }
                )

    def _build_hierarchical_rows(
        self,
        row_key_tuples,
        row_raw_data,
        row_configs,
        col_keys,
        measure_configs,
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
            row_configs,
            col_keys,
            measure_configs,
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
            Date/datetime fields with grouped display strings (e.g., "April 2025")
            are automatically skipped since they can't be used in equality filters.
        """

        domain = []
        target_model = self.env[self.model_name]

        for dim_filter in dimension_filters:
            field_name = dim_filter["field_name"]
            raw_val = dim_filter["value"]

            # The Others category of a Top N chart: everything it did not keep
            if isinstance(raw_val, dict) and "others_of" in raw_val:
                domain.extend(excluding(field_name, raw_val["others_of"]))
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

    def get_dataset_action(self):
        """Every record the widget is drawn from, in the view closest to the
        widget: a chart as a graph grouped as the chart is, a pivot table as
        a pivot with its rows, column and measures, anything else as a list.

        A starting point rather than a copy: Odoo aggregates a field with
        the field's own aggregator, and has no top N, display fields or
        shares of a total.
        """
        self.ensure_one()
        view_type, view_context = self._dataset_view()
        domain = self._build_domain()
        if view_type == "pivot":
            # Listed only draws the table from the listed records alone;
            # the other policies draw it from every record
            row_configs, col_config, _, _, _ = self._extract_multidim_config()
            slots = row_configs + ([col_config] if col_config else [])
            domain = expression.AND(
                [
                    domain,
                    [
                        (config["name"], "in", [g["value"] for g in config["listed"]])
                        for config in slots
                        if config["groups_policy"] == "listed"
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
        self_sudo = self.sudo()
        if self.widget_type == "chart":
            groupbys = []
            x_field = self_sudo.x_axis_field_id
            if x_field:
                interval = self.x_axis_interval
                groupbys.append(
                    f"{x_field.name}:{interval}"
                    if interval and x_field.ttype in ("date", "datetime")
                    else x_field.name
                )
            if self_sudo.series_field_id:
                groupbys.append(self._series_groupby_key())
            context = {"graph_mode": self.chart_type, "graph_groupbys": groupbys}
            if self.y_axis_aggregation != "count" and self_sudo.y_axis_measure_id:
                context["graph_measure"] = self_sudo.y_axis_measure_id.name
            return "graph", context
        if self.widget_type == "table" and self.table_mode == "pivot":
            row_configs, col_config, measure_configs, _, _ = (
                self._extract_multidim_config()
            )
            return "pivot", {
                "pivot_row_groupby": [row["groupby_field"] for row in row_configs],
                "pivot_column_groupby": (
                    [col_config["groupby_field"]] if col_config else []
                ),
                "pivot_measures": [
                    measure["field_name"] for measure in measure_configs
                ],
            }
        return "list", {}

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
        from odoo.osv import expression

        self.ensure_one()

        # Get base domain (includes period filters + custom domain from widget config)
        base_domain = self._build_domain()

        # Extract pivot configuration
        row_configs, col_config, _, _, _ = self._extract_multidim_config()

        # Build dimension filters list
        dimension_filters = []

        # Add row dimensions
        for idx, row_config in enumerate(row_configs):
            if idx < len(row_values):
                dimension_filters.append(
                    {
                        "field_name": row_config["name"],
                        "value": row_values[idx],
                    }
                )

        # Add column dimension if present
        if col_config and col_value is not None:
            dimension_filters.append(
                {
                    "field_name": col_config["name"],
                    "value": col_value,
                }
            )

        # Build cell-specific domain using reusable helper
        cell_domain = self._build_drilldown_dimension_domain(dimension_filters)

        # Combine domains
        final_domain = expression.AND([base_domain, cell_domain])

        return self._make_drilldown_action(final_domain)

    def get_chart_drilldown_action(self, x_value, series_value=None):
        """
        Build domain for chart drill-down and return action.

        Args:
            x_value: Value from X-axis field (date, category, etc.)
            series_value: Value from series field (optional)

        Returns:
            dict: ir.actions.act_window to open list view

        Note:
            For charts, x_axis_field_id and series_field_id are used.
            Works with bar, line, area, and pie charts.
        """
        from odoo.osv import expression

        self.ensure_one()

        # Get base domain (includes period filters + custom domain)
        base_domain = self._build_domain()

        # Build dimension filters list
        dimension_filters = []

        # Add X-axis filter
        if self.x_axis_field_id and x_value is not None:
            dimension_filters.append(
                {
                    "field_name": self.x_axis_field_id.name,
                    "value": x_value,
                }
            )

        # Add series filter if present
        if self.series_field_id and series_value is not None:
            dimension_filters.append(
                {
                    "field_name": self.series_field_id.name,
                    "value": series_value,
                }
            )

        # Build chart-specific domain using reusable helper
        chart_domain = self._build_drilldown_dimension_domain(dimension_filters)

        # Combine domains
        final_domain = expression.AND([base_domain, chart_domain])

        return self._make_drilldown_action(final_domain)
