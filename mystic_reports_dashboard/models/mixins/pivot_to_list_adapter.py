from collections import defaultdict
from itertools import product

from odoo import models


class PivotToListAdapter(models.AbstractModel):
    _name = "pivot.to.list.adapter"
    _description = "Pivot Table Data Adapter"
    _auto = False

    def _pivot_to_list_data(self):
        self.ensure_one()

        if not (self.pivot_row_field_ids or self.pivot_col_field_ids):
            return {"error": "At least one row or column field required"}

        domain = self._get_widget_domain()
        target_model = self.env[self.model_name].sudo()

        row_fields = [(f.name, f.field_description) for f in self.pivot_row_field_ids]
        col_fields = [(f.name, f.field_description) for f in self.pivot_col_field_ids]
        measure_fields = [
            (f.name, f.field_description) for f in self.pivot_measure_field_ids
        ]

        groupby = [f[0] for f in row_fields] + [f[0] for f in col_fields]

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

        # Extract unique values per row/column field
        row_values = defaultdict(set)
        col_values = defaultdict(set)
        for group in groups:
            for fname, _ in row_fields:
                row_values[fname].add(self._serialize_value(group.get(fname, False)))
            for fname, _ in col_fields:
                col_values[fname].add(self._serialize_value(group.get(fname, False)))

        row_values = {k: sorted(v) for k, v in row_values.items()}
        col_values = {k: sorted(v) for k, v in col_values.items()}

        # Build lookup map: (row_tuple, col_tuple) -> measure_value
        measure_field = measure_fields[0][0] if measure_fields else "__count"
        data_map = {}
        for group in groups:
            row_key = tuple(
                self._serialize_value(group.get(f, False)) for f, _ in row_fields
            )
            col_key = tuple(
                self._serialize_value(group.get(f, False)) for f, _ in col_fields
            )
            data_map[(row_key, col_key)] = group.get(measure_field, 0)

        # Generate all row × column combinations
        col_combinations = (
            list(product(*[col_values[f] for f, _ in col_fields]))
            if col_fields
            else [()]
        )
        row_combinations = (
            list(product(*[row_values[f] for f, _ in row_fields]))
            if row_fields
            else [()]
        )

        # Build matrix structure
        matrix_rows = []
        for row_combo in row_combinations:
            cells = [
                data_map.get((row_combo, col_combo), 0)
                for col_combo in col_combinations
            ]
            matrix_rows.append(
                {"id": len(matrix_rows), "row_labels": list(row_combo), "cells": cells}
            )

        return {
            "type": "pivot_table",
            "row_headers": [f[1] for f in row_fields],
            "col_headers": [list(ch) for ch in col_combinations],
            "rows": matrix_rows,
        }
