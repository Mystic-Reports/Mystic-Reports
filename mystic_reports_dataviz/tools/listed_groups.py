"""Listed groups of a pivot slot, a row dimension or the column: the rules
behind the slot's *Groups Shown* policy and its group lines, shared by the
dimension model and the widget."""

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
    "Others group. Listed groups come first, in their listed order."
)
OTHERS_LABEL_HELP = 'Name of the Others group. Leave empty for "Others".'

LISTING_POLICIES = ("listed_found", "listed", "listed_others")
LISTABLE_FIELD_TYPES = ("many2one", "selection")


def lists_groups(field, policy):
    """Whether a slot on ``field`` (an ``ir.model.fields`` record) shown
    with ``policy`` names the groups it shows."""
    return policy in LISTING_POLICIES and field.ttype in LISTABLE_FIELD_TYPES


def listed_group_values(field, policy, groups):
    """The listed groups' values as ``read_group`` returns them, in listed
    order: ``(id, display name)`` for a Many2one, the stored value for a
    Selection. A listed record that no longer exists is left out: it cannot
    have data either."""
    if not lists_groups(field, policy):
        return []
    values = [group._raw_value() for group in groups]
    return [value for value in values if value is not None]


def prepare_groups_copy(groups):
    """The listed groups as (0, 0, values) commands for a copy."""
    return [
        (
            0,
            0,
            {
                "sequence": group.sequence,
                "selection_value": group.selection_value,
                "record_id": group.record_id,
            },
        )
        for group in groups
    ]


def check_groups_configuration(env, field, policy, groups):
    """Refuse a listing policy on a field whose groups cannot be listed,
    and one that lists nothing."""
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
    if not groups:
        raise exceptions.ValidationError(
            env._(
                "List the groups %(field)s must show, or show them as found.",
                field=field.field_description,
            )
        )
