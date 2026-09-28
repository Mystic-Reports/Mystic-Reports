from odoo import fields, models


class DatavizWidgetTableField(models.AbstractModel):
    """
    Abstract model for table field configuration in data visualization widgets.

    Concrete models must:
    - Set _name appropriately
    - Define widget_id with correct relation to their widget model
    """

    _name = "dataviz.widget.table.field.mixin"
    _description = "Data Visualization Widget Table Field Mixin"
    _order = "sequence, id"

    # Note: widget_id must be defined in concrete model
    field_id = fields.Many2one(
        "ir.model.fields",
        required=True,
        ondelete="cascade",
    )
    sequence = fields.Integer(default=10, index=True)

    title = fields.Char(
        string="Column Title",
        help="Header for this column. Leave empty to use the field name.",
    )
