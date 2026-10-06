from odoo import api, exceptions, fields, models
from odoo.fields import Command


class DatavizGroupSet(models.Model):
    """A named list of groups, records of a model or values of a Selection
    field, that pivot slots show in this order. Shared: the vocabulary of an
    instance, such as the partners or the stages that matter, defined once."""

    _name = "dataviz.group.set"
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
