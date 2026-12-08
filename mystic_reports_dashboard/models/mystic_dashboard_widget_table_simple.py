from odoo import models
from odoo.exceptions import AccessError

from ..tools.settings import Column, SimpleTableSettings


class MysticDashboardWidgetTableSimple(models.Model):
    """A simple table's rows: the records, in the order and the number its
    settings say, a cell per column."""

    # A file per type of widget (`mystic.dashboard.widget`)
    # pylint: disable-next=consider-merging-classes-inherited
    _inherit = "mystic.dashboard.widget"

    def _table_simple_settings(self):
        """The simple table's settings, from its fields."""
        self.ensure_one()
        self_sudo = self.sudo()
        sort_field = self_sudo.simple_sort_field_id
        return SimpleTableSettings(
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

    def _table_simple_data(self):
        self.ensure_one()
        settings = self._table_simple_settings()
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
