from odoo import api, exceptions, fields, models


class DatavizPivotDimensionGroupMixin(models.AbstractModel):
    """
    One group a pivot slot lists: a value of its Selection field or a record
    of its Many2one field, in the order the table shows them.

    Concrete models must define the link to their slot (a row dimension or
    the widget for the column), ``_group_field()`` and
    ``_group_display_field()``, and re-declare ``_compute_field_info`` and
    ``_compute_name`` with the ``@api.depends`` of that link.
    """

    _name = "dataviz.pivot.dimension.group.mixin"
    _description = "Data Visualization Pivot Dimension Group Mixin"
    _order = "sequence, id"

    sequence = fields.Integer(
        default=10,
        help="Order of the groups in the table (lower numbers first)",
    )

    # The slot's field, for the value picker and the record picker: a related
    # or computed Selection has no reflected ir.model.fields.selection rows,
    # so the options come from the registry field through fields_get instead
    field_model = fields.Char(compute="_compute_field_info")
    field_name = fields.Char(compute="_compute_field_info")
    res_model = fields.Char(compute="_compute_field_info", string="Record Model")

    selection_value = fields.Char(
        string="Value",
        help="The value listed, for a Selection field",
    )

    record_id = fields.Many2oneReference(
        model_field="res_model",
        help="The record listed, for a Many2one field",
    )

    name = fields.Char(
        compute="_compute_name",
        string="Label",
    )

    def _group_field(self):
        """The ``ir.model.fields`` record the slot groups by."""
        raise NotImplementedError

    def _group_display_field(self):
        """The slot's *Display By* field, possibly empty."""
        raise NotImplementedError

    def _compute_field_info(self):
        for group in self:
            field = group._group_field()
            group.field_model = field.model
            group.field_name = field.name
            group.res_model = field.relation

    @api.depends("selection_value", "record_id", "res_model")
    def _compute_name(self):
        for group in self:
            group.name = group._label()

    def _selection_labels(self):
        """``{value: label}`` of the slot's Selection field, from the
        registry and translated; empty when the field is not a Selection
        known to the registry."""
        self.ensure_one()
        model = self.env.get(self.field_model)
        field = model._fields.get(self.field_name) if model is not None else None
        if field is None or field.type != "selection":
            return {}
        return dict(field._description_selection(self.env))

    def _label(self):
        """The group as the table names it: the selection value's label, or
        the record's display field when the slot has one, else its display
        name. Read as superuser like ``read_group`` names its groups, so a
        listed group is named like a found one."""
        self.ensure_one()
        if self.selection_value:
            return (
                self.sudo()
                ._selection_labels()
                .get(self.selection_value, self.selection_value)
            )
        record = self._record()
        if not record:
            return False
        display_field = self._group_display_field()
        if display_field and display_field.model_id.model == record._name:
            value = record[display_field.name]
            if value:
                return str(value).strip()
        return record.display_name

    def _record(self):
        """The listed record, or ``None`` when none is set or it is gone."""
        self.ensure_one()
        model = self.res_model
        if not self.record_id or not model or model not in self.env:
            return None
        return self.env[model].sudo().browse(self.record_id).exists() or None

    def _raw_value(self):
        """The group's value as ``read_group`` returns it for the field:
        ``(id, display name)`` for a Many2one, the stored value for a
        Selection. ``None`` when the listed record no longer exists."""
        self.ensure_one()
        if self.selection_value:
            return self.selection_value
        record = self._record()
        return (record.id, record.display_name) if record else None

    @api.constrains("selection_value", "record_id")
    def _check_value_matches_field(self):
        """A group is a value of a Selection field or a record of a Many2one
        field, never both and never for another field type."""
        for group in self:
            field = group._group_field()
            if field.ttype == "selection":
                if not group.selection_value or group.record_id:
                    raise exceptions.ValidationError(
                        self.env._(
                            "A group of the Selection field %(field)s is one of "
                            "its values.",
                            field=field.field_description,
                        )
                    )
                labels = group.sudo()._selection_labels()
                if labels and group.selection_value not in labels:
                    raise exceptions.ValidationError(
                        self.env._(
                            "%(value)s is not a value of %(field)s.",
                            value=group.selection_value,
                            field=field.field_description,
                        )
                    )
            elif field.ttype == "many2one":
                if not group.record_id or group.selection_value:
                    raise exceptions.ValidationError(
                        self.env._(
                            "A group of the Many2one field %(field)s is a "
                            "record of %(model)s.",
                            field=field.field_description,
                            model=field.relation,
                        )
                    )
            else:
                raise exceptions.ValidationError(
                    self.env._(
                        "Groups can be listed for a Many2one or Selection field "
                        "only; %(field)s is a %(type)s field.",
                        field=field.field_description,
                        type=field.ttype,
                    )
                )
