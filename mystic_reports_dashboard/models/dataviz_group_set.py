from odoo import api, exceptions, fields, models
from odoo.fields import Command

from ..tools.listed_groups import group_value


class DatavizGroupSet(models.Model):
    """A named list of groups, records of a model or values of a Selection
    field, that pivot slots show in this order. Shared: the vocabulary of an
    instance, such as the partners or the stages that matter, defined once."""

    _name = "dataviz.group.set"
    _inherit = ["generic.tag.mixin"]
    _description = "Group Set"
    _order = "name, id"

    name = fields.Char(required=True)
    target_type = fields.Selection(
        [("many2one", "Records"), ("selection", "Selection values")],
        required=True,
        default="many2one",
        help="What the groups are: records of a model, for Many2one fields, "
        "or values of a Selection field.",
    )
    model_id = fields.Many2one(
        "ir.model",
        required=True,
        ondelete="cascade",
        help="The model of the listed records, or the model whose Selection "
        "field the values belong to",
    )
    res_model = fields.Char(related="model_id.model")
    model_has_parent = fields.Boolean(
        compute="_compute_model_has_parent",
        help="Whether the records form a tree, so a line can take a record "
        "with everything under it",
    )
    field_id = fields.Many2one(
        "ir.model.fields",
        string="Selection Field",
        ondelete="cascade",
        domain="[('model_id', '=', model_id), ('ttype', '=', 'selection')]",
        help="The field whose values are listed. The set serves any field "
        "with the same values, a related copy of this one on another model "
        "included.",
    )
    field_model = fields.Char(related="field_id.model")
    field_name = fields.Char(related="field_id.name")
    line_ids = fields.One2many(
        "dataviz.group.set.line",
        "set_id",
        string="Groups",
        copy=True,
    )

    @api.depends("model_id")
    def _compute_model_has_parent(self):
        for group_set in self:
            model = self.env.get(group_set.res_model) if group_set.res_model else None
            group_set.model_has_parent = bool(
                model is not None and model._parent_name in model._fields
            )

    def _line_values(self):
        """What each line holds, in the set's order: ``(line, values, total)``
        with the values of the field the line stands for, as ``read_group``
        returns them, and how many it would hold on its own. The first line
        claims a value, so a line keeps what the lines above did not take."""
        self.ensure_one()
        claimed = set()
        result = []
        # Sorted explicitly: a line added in this transaction sits at the
        # end of the cached one2many whatever its sequence
        for line in self.line_ids.sorted():
            raws = line._raw_values()
            left = [raw for raw in raws if group_value(raw) not in claimed]
            claimed.update(group_value(raw) for raw in left)
            result.append((line, left, len(raws)))
        return result

    @api.constrains("target_type", "model_id", "field_id")
    def _check_target(self):
        for group_set in self:
            if group_set.target_type != "selection":
                continue
            if not group_set.field_id:
                raise exceptions.ValidationError(
                    self.env._(
                        "A set of selection values needs the field the values "
                        "belong to."
                    )
                )
            if group_set.field_id.model_id != group_set.model_id:
                raise exceptions.ValidationError(
                    self.env._(
                        "%(field)s is a field of %(field_model)s, not of %(model)s.",
                        field=group_set.field_id.field_description,
                        field_model=group_set.field_id.model,
                        model=group_set.model_id.model,
                    )
                )

    @api.onchange("target_type", "model_id")
    def _onchange_model(self):
        """The field and the lines belong to the previous target."""
        self.field_id = False
        self.line_ids = [Command.clear()]

    @api.onchange("field_id")
    def _onchange_field(self):
        self.line_ids = [Command.clear()]
