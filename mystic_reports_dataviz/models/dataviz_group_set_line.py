from odoo import api, exceptions, fields, models

from ..tools.listed_groups import selection_labels


class DatavizGroupSetLine(models.Model):
    """One group of a group set: a record of the set's model or a value of
    its Selection field."""

    _name = "dataviz.group.set.line"
    _description = "Group Set Line"
    _order = "sequence, id"

    set_id = fields.Many2one(
        "dataviz.group.set",
        required=True,
        ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(
        default=10,
        help="Order of the groups in the table (lower numbers first)",
    )

    # The set's target, for the pickers: a related or computed Selection has
    # no reflected ir.model.fields.selection rows, so the options come from
    # the registry field through fields_get instead
    res_model = fields.Char(related="set_id.res_model")
    field_model = fields.Char(related="set_id.field_model")
    field_name = fields.Char(related="set_id.field_name")

    selection_value = fields.Char(
        string="Value",
        help="The value listed, for a set of selection values",
    )
    record_id = fields.Many2oneReference(
        model_field="res_model",
        help="The record listed, for a set of records",
    )
    color = fields.Char(
        help="The colour this group has on charts. Leave empty for a colour "
        "chosen from the palette, the same for this group everywhere.",
    )
    label = fields.Char(
        string="Shown As",
        help="The group's name on every widget showing this set. Leave empty "
        "for the record's or value's own name.",
    )
    name = fields.Char(compute="_compute_name")

    @api.depends(
        "selection_value", "record_id", "res_model", "field_model", "field_name"
    )
    def _compute_name(self):
        for line in self:
            line.name = line._label()

    def _label(self):
        """The group as the set names it: the value's label or the record's
        display name. Read as superuser like ``read_group`` names its
        groups."""
        self.ensure_one()
        if self.selection_value:
            return selection_labels(self.env, self.field_model, self.field_name).get(
                self.selection_value, self.selection_value
            )
        record = self._record()
        return record.display_name if record else False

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

    @api.constrains("selection_value", "record_id", "set_id")
    def _check_value_matches_target(self):
        for line in self:
            group_set = line.sudo().set_id
            if group_set.target_type == "selection":
                if not line.selection_value or line.record_id:
                    raise exceptions.ValidationError(
                        self.env._(
                            "A group of %(set)s is a value of %(field)s.",
                            set=group_set.name,
                            field=group_set.field_id.field_description,
                        )
                    )
                labels = selection_labels(
                    self.env, group_set.field_model, group_set.field_name
                )
                if labels and line.selection_value not in labels:
                    raise exceptions.ValidationError(
                        self.env._(
                            "%(value)s is not a value of %(field)s.",
                            value=line.selection_value,
                            field=group_set.field_id.field_description,
                        )
                    )
            elif not line.record_id or line.selection_value:
                raise exceptions.ValidationError(
                    self.env._(
                        "A group of %(set)s is a record of %(model)s.",
                        set=group_set.name,
                        model=group_set.res_model,
                    )
                )
