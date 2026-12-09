from odoo import Command, api, exceptions, fields, models

from ..tools.settings import Column, SimpleTableSettings


class MysticDashboardWidgetTableSimple(models.Model):
    """A simple table's configuration and rows: its columns, their order and
    number; the records, a cell per column."""

    # A file per type of widget (`mystic.dashboard.widget`)
    # pylint: disable-next=consider-merging-classes-inherited
    _inherit = "mystic.dashboard.widget"

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    table_field_ids = fields.One2many(
        "mystic.dashboard.widget.table.field",
        "widget_id",
        string="Table Columns",
        copy=True,
        help="Column configuration for simple table widgets",
    )

    simple_sort_field_id = fields.Many2one(
        "ir.model.fields",
        string="Sort By",
        domain="[('id', 'in', groupable_field_ids)]",
        help="Field to sort records by",
        ondelete="cascade",
    )

    simple_sort_order = fields.Selection(
        [
            ("asc", "Ascending (smallest/oldest first)"),
            ("desc", "Descending (largest/newest first)"),
        ],
        string="Sort Order",
        default="desc",
        help="Sort direction for the selected field",
    )

    max_records = fields.Integer(
        default=10,
        help="Rows a table shows; 0 shows every row its filters select",
    )

    # -------------------------------------------------------------------------
    # ONCHANGES AND CHECKS
    # -------------------------------------------------------------------------

    @api.onchange("model_id")
    def _table_simple_reset_model_fields(self):
        """A new model: the columns and the sort name the old one's fields."""
        self.table_field_ids = [Command.clear()]
        self.simple_sort_field_id = False

    @api.constrains("model_id", "widget_type", "table_mode", "table_field_ids")
    def _check_table_simple_config(self):
        """Refuse a simple table without columns, or with a column of another
        model than the widget's."""
        for record in self.filtered(lambda widget: widget._table_is("simple")):
            columns = record.sudo().table_field_ids
            if not columns:
                raise exceptions.ValidationError(
                    self.env._("At least one column is required for simple tables.")
                )
            foreign = columns.field_id.filtered_domain(
                [("model_id", "!=", record.sudo().model_id.id)]
            )
            if foreign:
                raise exceptions.ValidationError(
                    self.env._(
                        "Column '%s' is not a field of the widget's model.",
                        foreign[0].field_description,
                    )
                )

    @api.constrains("model_id", "simple_sort_field_id")
    def _check_table_simple_selectable_fields(self):
        """Refuse a sort field the table cannot sort by."""
        for record in self:
            record._validate_groupable(
                record.sudo().simple_sort_field_id, self.env._("Sort")
            )

    # -------------------------------------------------------------------------
    # DATA
    # -------------------------------------------------------------------------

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

    def get_widget_data(self):
        if self._table_is("simple"):
            return self._table_simple_data()
        return super().get_widget_data()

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
                except exceptions.AccessError:
                    # A field, or a related record, the user may not read
                    cells.append("")
            rows.append({"id": record.id, "cells": cells})

        return {
            "type": "simple_table",
            "col_headers": [column.label for column in settings.columns],
            "rows": rows,
            "header_orientation": settings.header_orientation,
        }

    # -------------------------------------------------------------------------
    # ON A DASHBOARD
    # -------------------------------------------------------------------------

    def _dashboard_preview_data(self, dashboard):
        # A table previews its first rows only
        if self._table_is("simple"):
            self.max_records = min(self.max_records or 5, 5)
        return super()._dashboard_preview_data(dashboard)

    def _dataset_view(self):
        """A simple table opens as a list."""
        if self._table_is("simple"):
            return "list", {}, ()
        return super()._dataset_view()
