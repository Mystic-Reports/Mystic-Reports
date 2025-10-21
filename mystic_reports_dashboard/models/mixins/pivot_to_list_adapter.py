from odoo import models


class PivotToListAdapter(models.AbstractModel):
    _name = "pivot.to.list.adapter"
    _description = "Pivot Table Data Adapter"
    _auto = False

    def _get_pivot_field_config(self, field_obj, display_field_obj):
        """Extract all config for a pivot dimension (row or col)"""
        if not field_obj:
            return None

        return {
            "name": field_obj.name,
            "label": field_obj.field_description,
            "relation": field_obj.relation,
            "display_field": display_field_obj.name if display_field_obj else None,
        }

    def _try_custom_display(self, raw_value, display_field, relation):
        """Try to fetch custom display value from related record"""
        if not display_field or not relation:
            return None

        if not isinstance(raw_value, (list, tuple)) or len(raw_value) != 2:
            return None

        record_id = raw_value[0]
        if not isinstance(record_id, int) or record_id <= 0:
            return None

        try:
            record = self.env[relation].sudo().browse(record_id).exists()
            if record:
                value = record[display_field]
                if value:
                    return str(value).strip()
        except Exception:
            pass

        return None

    def _get_display_value(self, raw_value, config):
        """Get display value: try custom field, fallback to default"""
        if not config:
            return self._serialize_value(raw_value)

        custom = self._try_custom_display(
            raw_value, config.get("display_field"), config.get("relation")
        )
        return custom or self._serialize_value(raw_value)

    def _simple_to_table_data(self):
        self.ensure_one()

        domain = self._get_widget_domain()
        target_model = self.env[self.model_name].sudo()

        limit = self.max_records if self.max_records > 0 else 10

        # if self.table_mode == "simple" and self.table_field_ids:
        #     ordered_fields = self.table_field_ids.sorted("sequence")
        #     fields_xml = "".join(
        #         f'<field name="{field.field_id.name}" nolabel="1"/>'
        #         for field in ordered_fields
        #     )
        #     limit = self.max_records if self.max_records > 0 else 10
        #     config["arch"] = (
        #         f'<tree limit="{limit}" create="0" edit="0" delete="0" '
        #         f'import="0" export_xlsx="0" default_order="id desc">'
        #         f"{fields_xml}</tree>"
        #     )
        #     config["fields"] = fields
        if self.simple_sort_field_id:
            sort_order = (
                self.simple_sort_order.upper() if self.simple_sort_order else "DESC"
            )
            order = f"{self.simple_sort_field_id.name} {sort_order}"
        elif self.date_field_id:
            order = (
                f"{self.date_field_name} {'ASC' if self.show_oldest_first else 'DESC'}"
            )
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

        if self.table_field_ids:
            field_configs = [
                {"name": f.field_id.name, "label": f.field_id.field_description}
                for f in self.table_field_ids.sorted("sequence")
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

        field_names = [fc["name"] for fc in field_configs]
        col_headers = [fc["label"] for fc in field_configs]

        rows = []
        for record in records:
            cells = []
            for fname in field_names:
                try:
                    value = record[fname]
                    cells.append(self._serialize_value(value))
                except Exception:
                    cells.append("")
            rows.append({"id": record.id, "cells": cells})

        return {
            "type": "simple_table",
            "col_headers": col_headers,
            "rows": rows,
        }

    def _pivot_to_list_data(self):
        self.ensure_one()

        if not (self.pivot_row_field_id or self.pivot_col_field_id):
            return {"error": "At least one row or column field required"}

        domain = self._get_widget_domain()
        target_model = self.env[self.model_name].sudo()

        # Extract pivot field configs
        row_config = self._get_pivot_field_config(
            self.pivot_row_field_id, self.pivot_row_display_field_id
        )
        col_config = self._get_pivot_field_config(
            self.pivot_col_field_id, self.pivot_col_display_field_id
        )

        measure_fields = [
            (f.name, f.field_description) for f in self.pivot_measure_field_ids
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

            data_map[(row_key, col_key)] = group.get(measure_field, 0)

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
