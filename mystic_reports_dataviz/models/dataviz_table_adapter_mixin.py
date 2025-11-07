from odoo import models


class PivotToListAdapter(models.AbstractModel):
    _name = "dataviz.widget.table.adapter.mixin"
    _description = "Data Visualization Table Data Adapter"
    _auto = False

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
            pass

        return None

    def _get_display_value(self, raw_value, config, display_cache=None):
        """
        Get display value with optional caching.

        Pivot tables often repeat the same values (e.g., same country appears in many
        rows). Caching avoids redundant conversions for improved performance.
        """
        if not config:
            return self._serialize_value(raw_value)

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

        # Store in cache if provided
        if display_cache is not None:
            cache_key = (self._serialize_value(raw_value), config.get("name"))
            display_cache[cache_key] = result

        return result

    def _simple_to_table_data(self):
        self.ensure_one()

        domain = self._build_domain()
        target_model = self.env[self.model_name].sudo()

        limit = self.max_records if self.max_records > 0 else 10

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
                {"name": f.field_id.name, "label": f.field_id.field_description}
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
        }

    def _pivot_to_list_data(self):
        """
        Main pivot table data fetcher.

        Routes to multi-dimensional logic if pivot_dimension_ids/pivot_measure_ids are used,
        otherwise falls back to legacy single-field pivot logic.
        """
        self.ensure_one()

        # Check if using new multi-dimensional configuration
        has_dimensions = (
            hasattr(self, "pivot_dimension_ids") and self.sudo().pivot_dimension_ids
        )
        has_measures = (
            hasattr(self, "pivot_measure_ids") and self.sudo().pivot_measure_ids
        )

        if has_dimensions or has_measures:
            return self._pivot_multidim_to_list_data()

        # Legacy single-field pivot logic
        if not (self.pivot_row_field_id or self.pivot_col_field_id):
            return {"error": "At least one row or column field required"}

        domain = self._build_domain()
        target_model = self.env[self.model_name].sudo()

        # Extract pivot field configs
        row_config = self._get_pivot_field_config(
            self.sudo().pivot_row_field_id, self.sudo().pivot_row_display_field_id
        )
        col_config = self._get_pivot_field_config(
            self.sudo().pivot_col_field_id, self.sudo().pivot_col_display_field_id
        )

        measure_fields = [
            (f.name, f.field_description) for f in self.sudo().pivot_measure_field_ids
        ]

        groupby = [c["name"] for c in [row_config, col_config] if c]

        if measure_fields:
            fields = [f"{f[0]}:sum" for f in measure_fields]
        else:
            fields = ["__count"]

        try:
            groups = target_model.read_group(
                domain, fields=fields, groupby=groupby, lazy=False
            )
        except Exception as e:
            return {"error": f"read_group failed: {str(e)}"}

        # Extract unique serialized values and build data map
        row_keys = set()
        col_keys = set()
        measure_field = measure_fields[0][0] if measure_fields else "__count"
        data_map = {}
        row_data = {}
        col_data = {}

        for group in groups:
            row_raw = group.get(row_config["name"], False) if row_config else None
            col_raw = group.get(col_config["name"], False) if col_config else None

            row_key = self._serialize_value(row_raw) if row_config else None
            col_key = self._serialize_value(col_raw) if col_config else None

            if row_config:
                row_keys.add(row_key)
                row_data[row_key] = row_raw

            if col_config:
                col_keys.add(col_key)
                col_data[col_key] = col_raw

            measure_val = group.get(measure_field, 0)
            data_map[(row_key, col_key)] = (
                measure_val if measure_val not in (False, None) else 0
            )
        row_keys = sorted(row_keys)
        col_keys = sorted(col_keys)

        # Build matrix
        matrix_rows = []
        row_totals = []
        for row_key in row_keys:
            display_val = self._get_display_value(row_data[row_key], row_config)
            cells = [data_map.get((row_key, col_key), 0) for col_key in col_keys]
            matrix_rows.append(
                {"id": len(matrix_rows), "row_labels": [display_val], "cells": cells}
            )
            if self.pivot_show_row_totals:
                row_totals.append(sum(cells))

        # Build column headers
        col_headers = []
        for col_key in col_keys:
            display_val = self._get_display_value(col_data[col_key], col_config)
            col_headers.append([display_val])

        # Calculate column totals only if needed
        col_totals = []
        grand_total = 0
        if self.pivot_show_col_totals:
            for col_key in col_keys:
                col_total = sum(
                    data_map.get((row_key, col_key), 0) for row_key in row_keys
                )
                col_totals.append(col_total)
            grand_total = sum(col_totals)
        elif self.pivot_show_row_totals:
            grand_total = sum(row_totals)

        return {
            "type": "pivot_table",
            "row_headers": [row_config["label"]] if row_config else [],
            "col_headers": col_headers,
            "rows": matrix_rows,
            "row_totals": row_totals,
            "col_totals": col_totals,
            "grand_total": grand_total,
            "show_row_totals": self.pivot_show_row_totals,
            "show_col_totals": self.pivot_show_col_totals,
        }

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
            field_name = dim.field_id.name
            # Date intervals need special read_group syntax
            if dim.date_interval and dim.field_id.ttype in ("date", "datetime"):
                groupby.append(f"{field_name}:{dim.date_interval}")
            else:
                groupby.append(field_name)

            row_configs.append(
                {
                    "name": field_name,
                    "label": dim.field_id.field_description,
                    "relation": dim.field_id.relation,
                    "display_field": (
                        dim.display_field_id.name if dim.display_field_id else None
                    ),
                }
            )

        # Column dimension is optional - allows single-dimension pivots
        col_config = None
        col_field = self.sudo().pivot_col_field_id
        if col_field:
            groupby.append(col_field.name)
            col_display_field = self.sudo().pivot_col_display_field_id
            col_config = {
                "name": col_field.name,
                "label": col_field.field_description,
                "relation": col_field.relation,
                "display_field": col_display_field.name if col_display_field else None,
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
                            "label": measure.label or "Count",
                        }
                    )
                else:
                    field_name = measure.field_id.name
                    agg = measure.aggregation
                    measure_specs.append(f"{field_name}:{agg}")
                    measure_configs.append(
                        {
                            "field_name": field_name,
                            "aggregation": agg,
                            "label": measure.label
                            or f"{agg.title()} {measure.field_id.field_description}",
                        }
                    )
        else:
            measure_specs.append("__count")
            measure_configs.append(
                {
                    "field_name": "__count",
                    "aggregation": "count",
                    "label": "Count",
                }
            )

        return row_configs, col_config, measure_configs, groupby, measure_specs

    def _parse_pivot_groups(self, groups, row_configs, col_config, measure_configs):
        """
        Parse read_group results into pivot data structures.

        Dict keys must be hashable - raw values (tuples/lists from Odoo) aren't
        guaranteed stable. Serialization normalizes them for use as dict keys.

        Returns:
            tuple: (row_key_tuples, col_keys, data_map, row_raw_data, col_raw_data)
        """
        row_key_tuples = set()
        col_keys = set()
        data_map = {}
        row_raw_data = {}
        col_raw_data = {}

        for group in groups:
            row_values = []
            for row_config in row_configs:
                raw_val = group.get(row_config["name"], False)
                row_values.append(self._serialize_value(raw_val))

            row_key_tuple = tuple(row_values)
            row_key_tuples.add(row_key_tuple)

            if row_key_tuple not in row_raw_data:
                row_raw_data[row_key_tuple] = [
                    group.get(rc["name"], False) for rc in row_configs
                ]

            col_key = None
            if col_config:
                col_raw = group.get(col_config["name"], False)
                col_key = self._serialize_value(col_raw)
                col_keys.add(col_key)
                if col_key not in col_raw_data:
                    col_raw_data[col_key] = col_raw

            for measure_idx, measure_config in enumerate(measure_configs):
                field_name = measure_config["field_name"]
                measure_val = group.get(field_name, 0) or 0
                data_map[(row_key_tuple, col_key, measure_idx)] = measure_val

        return (
            sorted(row_key_tuples),
            sorted(col_keys),
            data_map,
            row_raw_data,
            col_raw_data,
        )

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

        col_headers = []
        if col_config:
            # When columns present: show column value (optionally with measure if multiple)
            for col_key in col_keys:
                display_val = self._get_display_value(
                    col_raw_data[col_key], col_config, display_cache
                )
                if len(measure_configs) > 1:
                    # Multiple measures: show both column value and measure label
                    for measure_config in measure_configs:
                        col_headers.append([display_val, measure_config["label"]])
                else:
                    # Single measure: just show column value
                    col_headers.append([display_val])
        else:
            # No columns: just show measure labels
            for measure_config in measure_configs:
                col_headers.append([measure_config["label"]])

        return row_headers, col_headers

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

        domain = self._build_domain()
        target_model = self.env[self.model_name].sudo()

        try:
            groups = target_model.read_group(
                domain, fields=measure_specs, groupby=groupby, lazy=False
            )
        except Exception as e:
            return {"error": f"read_group failed: {str(e)}"}

        (
            row_key_tuples,
            col_keys,
            data_map,
            row_raw_data,
            col_raw_data,
        ) = self._parse_pivot_groups(groups, row_configs, col_config, measure_configs)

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

        # Build matrix rows - hierarchical or flat based on display mode
        use_hierarchical = (
            hasattr(self, "pivot_display_mode")
            and self.pivot_display_mode == "hierarchical"
        )

        if use_hierarchical:
            matrix_rows = self._build_hierarchical_rows(
                row_key_tuples,
                row_raw_data,
                row_configs,
                col_keys,
                measure_configs,
                data_map,
                display_cache,
            )
        else:
            matrix_rows = []
            num_measures = len(measure_configs)
            for row_key_tuple in row_key_tuples:
                row_labels = []
                raw_values = row_raw_data[row_key_tuple]
                for idx, row_config in enumerate(row_configs):
                    display_val = self._get_display_value(
                        raw_values[idx], row_config, display_cache
                    )
                    row_labels.append(display_val)

                cells = []
                if col_config:
                    for col_key in col_keys:
                        for measure_idx in range(num_measures):
                            val = data_map.get((row_key_tuple, col_key, measure_idx), 0)
                            cells.append(val)
                else:
                    for measure_idx in range(num_measures):
                        val = data_map.get((row_key_tuple, None, measure_idx), 0)
                        cells.append(val)

                matrix_rows.append(
                    {
                        "id": len(matrix_rows),
                        "row_labels": row_labels,
                        "cells": cells,
                    }
                )

        # Calculate totals
        row_totals = []
        col_totals = []
        grand_total = 0

        if self.pivot_show_row_totals:
            # Row total = sum of all cells in that row
            for row in matrix_rows:
                row_totals.append(sum(row["cells"]))

        if self.pivot_show_col_totals:
            # Column totals: sum down each column
            num_cols = len(col_headers)
            for col_idx in range(num_cols):
                col_total = sum(
                    row["cells"][col_idx]
                    for row in matrix_rows
                    if col_idx < len(row["cells"])
                )
                col_totals.append(col_total)
            grand_total = sum(col_totals)
        elif self.pivot_show_row_totals:
            grand_total = sum(row_totals)

        return {
            "type": "pivot_table",
            "row_headers": row_headers,
            "col_headers": col_headers,
            "rows": matrix_rows,
            "row_totals": row_totals,
            "col_totals": col_totals,
            "grand_total": grand_total,
            "show_row_totals": self.pivot_show_row_totals,
            "show_col_totals": self.pivot_show_col_totals,
            "measures": [mc["label"] for mc in measure_configs],
        }

    def _build_hierarchy_tree(self, row_key_tuples):
        """
        Build hierarchical tree from flat row keys.

        Tree structure enables efficient subtotal calculation at each grouping level
        and natural parent-child traversal for hierarchical display.

        Example:
            [('Brazil', 'Bob'), ('Brazil', 'Alice'), ('USA', 'John')]
            -> {'Brazil': {children: {'Bob': {}, 'Alice': {}}}, 'USA': {children: {'John': {}}}}
        """
        tree = {}
        for key_tuple in sorted(row_key_tuples):
            current = tree
            for i, value in enumerate(key_tuple):
                if value not in current:
                    current[value] = {
                        "children": {},
                        "child_keys": [],
                        "full_key": key_tuple[: i + 1],
                        "label": value,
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
                    subtotal_cells.append(total)
        else:
            for measure_idx in range(num_measures):
                total = sum(
                    data_map.get((child_key, None, measure_idx), 0)
                    for child_key in child_keys
                )
                subtotal_cells.append(total)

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
        hierarchy_style,
        display_cache,
    ):
        """
        Recursively process tree nodes to build hierarchical rows.

        Recursive logic is clearer as a named method rather than a nested function,
        and can be tested independently.
        """
        for key in sorted(node_dict.keys()):
            node = node_dict[key]

            if node["children"]:
                all_leaf_keys = self._collect_all_leaf_keys(node)
                subtotal_cells = self._calculate_subtotal(
                    all_leaf_keys, col_keys, measure_configs, data_map
                )

                row_labels = parent_labels + [node["label"]]
                row_labels.extend([""] * (len(row_configs) - len(row_labels)))

                indent_column = indent_level if hierarchy_style == "compact" else None

                hierarchical_rows.append(
                    {
                        "id": f"subtotal_{len(hierarchical_rows)}",
                        "row_labels": row_labels,
                        "cells": subtotal_cells,
                        "hierarchy_meta": {
                            "level": indent_level,
                            "indent": indent_level,
                            "indent_column": indent_column,
                            "is_subtotal": True,
                            "style": hierarchy_style,
                        },
                    }
                )

                self._process_hierarchy_node(
                    node["children"],
                    parent_labels + [node["label"]],
                    indent_level + 1,
                    hierarchical_rows,
                    row_raw_data,
                    row_configs,
                    col_keys,
                    measure_configs,
                    data_map,
                    hierarchy_style,
                    display_cache,
                )
            else:
                row_key_tuple = node["child_keys"][0]
                raw_values = row_raw_data[row_key_tuple]

                # Parent values already shown in subtotal rows - leave empty
                # to avoid repetition in the hierarchy display
                row_labels = []
                for idx in range(len(row_configs)):
                    if idx < indent_level:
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

                indent_column = None
                if hierarchy_style == "compact":
                    for idx, label in enumerate(row_labels):
                        if label:
                            indent_column = idx
                            break

                hierarchical_rows.append(
                    {
                        "id": len(hierarchical_rows),
                        "row_labels": row_labels,
                        "cells": cells,
                        "hierarchy_meta": {
                            "level": indent_level,
                            "indent": indent_level,
                            "indent_column": indent_column,
                            "is_subtotal": False,
                            "style": hierarchy_style,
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

        hierarchy_style = (
            self.pivot_hierarchy_style
            if hasattr(self, "pivot_hierarchy_style")
            else "compact"
        )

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
            hierarchy_style,
            display_cache,
        )

        return hierarchical_rows
