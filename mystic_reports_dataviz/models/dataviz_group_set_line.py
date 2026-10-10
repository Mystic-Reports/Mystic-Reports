from odoo import api, exceptions, fields, models

from ..tools.listed_groups import selection_labels


class DatavizGroupSetLine(models.Model):
    """One group of a group set: a record of the set's model, that record
    with part of the tree under it, or one or more values of its Selection
    field. A line of several values is one group on the widgets, its
    records folded together."""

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
    model_has_parent = fields.Boolean(related="set_id.model_has_parent")
    field_model = fields.Char(related="set_id.field_model")
    field_name = fields.Char(related="set_id.field_name")

    selection_value = fields.Char(
        string="Values",
        help="The value listed, for a set of selection values; several, "
        "separated by commas, are one group",
    )
    record_id = fields.Many2oneReference(
        model_field="res_model",
        help="The record listed, for a set of records",
    )
    tree = fields.Selection(
        [
            ("subtree", "Record and whole subtree"),
            ("subtree_only", "Subtree only"),
        ],
        help="For records that form a tree: whether everything under this "
        "record joins its group, with or without the record itself. Leave "
        "empty for the record alone.",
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
    members = fields.Char(
        compute="_compute_members",
        help="What the line holds on the widgets, once the lines above it "
        "have taken theirs: the first line in the set's order claims a value.",
    )

    @api.depends(
        "selection_value", "record_id", "res_model", "field_model", "field_name"
    )
    def _compute_name(self):
        for line in self:
            line.name = line._label()

    @api.depends(
        "set_id.line_ids.sequence",
        "set_id.line_ids.record_id",
        "set_id.line_ids.tree",
        "set_id.line_ids.selection_value",
    )
    def _compute_members(self):
        self.members = False
        for group_set in self.set_id:
            for line, left, total in group_set._line_values():
                if not total:
                    continue
                if not left:
                    line.members = self.env._("Nothing: all taken by the lines above")
                elif len(left) < total:
                    line.members = self.env._(
                        "%(left)s of %(total)s, the rest taken by the lines above",
                        left=len(left),
                        total=total,
                    )
                else:
                    line.members = str(total)

    def _label(self):
        """The group as the set names it: the values' labels or the record's
        display name. Read as superuser like ``read_group`` names its
        groups."""
        self.ensure_one()
        if self.selection_value:
            labels = selection_labels(self.env, self.field_model, self.field_name)
            return ", ".join(
                labels.get(value, value) for value in self._selection_values()
            )
        record = self._record()
        return record.display_name if record else False

    def _selection_values(self):
        """The listed selection values, in the order written."""
        self.ensure_one()
        return [
            value.strip()
            for value in (self.selection_value or "").split(",")
            if value.strip()
        ]

    def _is_folded(self):
        """Whether the line stands for several values of the field, folded
        into one group, rather than for one value."""
        self.ensure_one()
        return bool(self.tree or len(self._selection_values()) > 1)

    def _raw_values(self):
        """The values of the field this line stands for, as ``read_group``
        returns them: the stored values of a Selection, ``(id, display name)``
        of each record. Empty for a listed record that no longer exists: it
        cannot have data either."""
        self.ensure_one()
        if self.selection_value:
            return self._selection_values()
        record = self._record()
        if record is None:
            return []
        records = record
        if self.tree:
            # Archived records keep their data
            records = record.with_context(active_test=False).search(
                [("id", "child_of", record.id)]
            )
            if self.tree == "subtree_only":
                records -= record
        return [(rec.id, rec.display_name) for rec in records]

    def _record(self):
        """The listed record, or ``None`` when none is set or it is gone."""
        self.ensure_one()
        model = self.res_model
        if not self.record_id or not model or model not in self.env:
            return None
        return self.env[model].sudo().browse(self.record_id).exists() or None

    @api.constrains("selection_value", "record_id", "tree", "set_id")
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
                unknown = [v for v in line._selection_values() if v not in labels]
                if labels and unknown:
                    raise exceptions.ValidationError(
                        self.env._(
                            "%(value)s is not a value of %(field)s.",
                            value=", ".join(unknown),
                            field=group_set.field_id.field_description,
                        )
                    )
                continue
            if line.selection_value or not line.record_id:
                raise exceptions.ValidationError(
                    self.env._(
                        "A group of %(set)s is a record of %(model)s.",
                        set=group_set.name,
                        model=group_set.res_model,
                    )
                )
            if line.tree and not group_set.model_has_parent:
                raise exceptions.ValidationError(
                    self.env._(
                        "Records of %(model)s have nothing under them.",
                        model=group_set.res_model,
                    )
                )
