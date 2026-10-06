"""Listed groups of a pivot slot, a row dimension or the column: the rules
behind the slot's *Groups Shown* policy and the group set it names, shared
by the dimension model and the widget."""

from odoo import exceptions

GROUPS_POLICIES = [
    ("found", "As found"),
    ("listed_found", "Listed and found"),
    ("listed", "Listed only"),
    ("listed_others", "Listed, rest as Others"),
]
GROUPS_POLICY_HELP = (
    "Which groups of a Many2one or Selection field the table shows. "
    "As found: the groups the data has. Listed and found: the listed "
    "groups always, zeros included, plus whatever else the data has. "
    "Listed only: the listed groups and nothing else; totals and shares "
    "count only them. Listed, rest as Others: the listed groups, then "
    "every other value, records with the field unset included, as one "
    "Others group. The listed groups are the lines of the group set, in "
    "their order; an empty set shows the groups as found."
)
OTHERS_LABEL_HELP = 'Name of the Others group. Leave empty for "Others".'
GROUP_SET_HELP = (
    "The group set naming the groups to show: records of the field's model, "
    "or values of a Selection field with the same values. Shared by every "
    "widget that names it, so a group added to the set appears everywhere."
)

LISTING_POLICIES = ("listed_found", "listed", "listed_others")
LISTABLE_FIELD_TYPES = ("many2one", "selection")


def selection_labels(env, model_name, field_name):
    """``{value: label}`` of a Selection field from the registry, translated;
    empty when the field is unknown or not a Selection. Related and computed
    selections are covered, which reflected ``ir.model.fields.selection``
    rows are not."""
    model = env.get(model_name) if model_name else None
    field = model._fields.get(field_name) if model is not None and field_name else None
    if field is None or field.type != "selection":
        return {}
    return dict(field._description_selection(env))


def lists_groups(field, policy):
    """Whether a slot on ``field`` (an ``ir.model.fields`` record) shown
    with ``policy`` names the groups it shows."""
    return policy in LISTING_POLICIES and field.ttype in LISTABLE_FIELD_TYPES


def listed_group_values(field, policy, group_set):
    """The group set's values as ``read_group`` returns them, in the set's
    order: ``(id, display name)`` for a Many2one, the stored value for a
    Selection. A listed record that no longer exists is left out: it cannot
    have data either."""
    if not lists_groups(field, policy) or not group_set:
        return []
    # Sorted explicitly: a line added in this transaction sits at the end of
    # the cached one2many whatever its sequence
    values = [line._raw_value() for line in group_set.sudo().line_ids.sorted()]
    return [value for value in values if value is not None]


def check_groups_configuration(env, field, policy, group_set):
    """Refuse a listing policy on a field whose groups cannot be listed, one
    without a group set, and a set that does not fit the field."""
    if policy not in LISTING_POLICIES or not field:
        return
    if field.ttype not in LISTABLE_FIELD_TYPES:
        raise exceptions.ValidationError(
            env._(
                "Groups can be listed for a Many2one or Selection field "
                "only; %(field)s is a %(type)s field.",
                field=field.field_description,
                type=field.ttype,
            )
        )
    if not group_set:
        raise exceptions.ValidationError(
            env._(
                "Choose the group set %(field)s must show, or show its groups "
                "as found.",
                field=field.field_description,
            )
        )
    group_set = group_set.sudo()
    if group_set.target_type != field.ttype:
        raise exceptions.ValidationError(
            env._(
                "%(set)s lists %(target)s; %(field)s is a %(type)s field.",
                set=group_set.name,
                target=dict(group_set._fields["target_type"].selection)[
                    group_set.target_type
                ],
                field=field.field_description,
                type=field.ttype,
            )
        )
    if field.ttype == "many2one" and group_set.res_model != field.relation:
        raise exceptions.ValidationError(
            env._(
                "%(set)s lists records of %(set_model)s; %(field)s refers to "
                "%(relation)s.",
                set=group_set.name,
                set_model=group_set.res_model,
                field=field.field_description,
                relation=field.relation,
            )
        )
    if field.ttype == "selection":
        labels = selection_labels(env, field.model, field.name)
        unknown = [
            line.selection_value
            for line in group_set.line_ids
            if labels and line.selection_value not in labels
        ]
        if unknown:
            raise exceptions.ValidationError(
                env._(
                    "%(set)s lists values %(field)s does not have: %(values)s.",
                    set=group_set.name,
                    field=field.field_description,
                    values=", ".join(unknown),
                )
            )
