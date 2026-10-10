"""Listed groups of a pivot slot, a row dimension or the column: the rules
behind the slot's *Groups Shown* policy and the group set it names, shared
by the dimension model and the widget."""

import itertools
from collections import defaultdict

from odoo import exceptions
from odoo.osv import expression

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

# The key of the Others group, never a value a field holds
OTHERS = "__others__"


def excluding(field_name, kept):
    """Domain of the records whose ``field_name`` is none of ``kept``.
    Unset values are among them, unless an unset value was kept."""
    domain = [(field_name, "not in", [v for v in kept if v is not False])]
    if False in kept:
        domain.append((field_name, "!=", False))
    return domain


def is_others(raw_value):
    """Whether a grouped value is the Others group: everything a slot's group
    set did not list, carried as the values it did."""
    return isinstance(raw_value, dict) and "others_of" in raw_value


def is_folded(raw_value):
    """Whether a grouped value is a group a set line folds several values
    into, carried as those values and the line's name."""
    return isinstance(raw_value, dict) and "group_of" in raw_value


def group_value(raw_value):
    """The value a domain compares the field with: a record's id, a
    Selection's stored value."""
    return raw_value[0] if isinstance(raw_value, tuple) else raw_value


def listed_values(config):
    """Every value of the field a slot's listed groups stand for."""
    return [value for group in config["listed"] for value in group["values"]]


def combine_aggregates(aggregation, current, value):
    """One aggregate over two groups folded together. A count or sum adds
    up; the minimum or maximum over both is the least or greatest. An
    average is not combined here: the caller carries sum and count."""
    if aggregation == "min":
        return min(current, value)
    if aggregation == "max":
        return max(current, value)
    return current + value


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
            value
            for line in group_set.line_ids
            for value in line._selection_values()
            if labels and value not in labels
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


# A slot config, as the pivot adapter and the chart formatter build it, is a
# dict with ``name`` (the field), ``groupby_field`` (the read_group spec),
# ``groups_policy``, ``listed`` ({"values", "raw", "key"} per listed group,
# in order), ``others_label``, and ``fold`` / ``folded``: the key of each
# folded value → its group's key, and that key → the group's raw value.


def listed_groups_domain(slots, as_others=()):
    """What the listed groups keep of the records.

    A slot whose policy drops unlisted values (*Listed only*, *Listed, rest
    as Others*) keeps only its listed values, so totals, shares and record
    counts see only the kept rows. The slots in ``as_others`` (indexes into
    ``slots``) keep the unlisted values instead: that is the Others group's
    share of the records, unset values included.
    """
    domain = []
    for index, config in enumerate(slots):
        if config["groups_policy"] not in ("listed", "listed_others"):
            continue
        values = listed_values(config)
        if index in as_others:
            domain.extend(excluding(config["name"], values))
        else:
            domain.append((config["name"], "in", values))
    return domain


def others_groups(model, domain, measure_specs, slots):
    """The groups of the Others rows, columns, categories or series, read
    from their own records.

    Adding up the displayed groups would be wrong for an average, a minimum
    or a maximum, so each Others group is one more ``read_group`` over the
    records the listed groups left out, grouped by the other slots. With
    several *Listed, rest as Others* slots every combination of them being
    Others is one such query; the main query is the combination where none
    is.

    :return: groups shaped like the main query's, the Others slots carrying
        ``{"others_of": [listed values]}``
    """
    others_slots = [
        index
        for index, config in enumerate(slots)
        if config["groups_policy"] == "listed_others"
    ]
    groups = []
    for size in range(1, len(others_slots) + 1):
        for as_others in itertools.combinations(others_slots, size):
            groupby = [
                config["groupby_field"]
                for index, config in enumerate(slots)
                if index not in as_others
            ]
            found = model.read_group(
                expression.AND([domain, listed_groups_domain(slots, as_others)]),
                fields=measure_specs,
                groupby=groupby,
                orderby=",".join(groupby) or False,
                lazy=False,
            )
            for group in found:
                # Without groupby read_group reports one empty group
                if not group.get("__count"):
                    continue
                for index in as_others:
                    config = slots[index]
                    group[config["groupby_field"]] = {
                        "others_of": listed_values(config)
                    }
                groups.append(group)
    return groups


def arrange_keys(key_tuples, raw_data, configs):
    """The keys of nested slots (row dimensions) in display order, listed
    groups included even when the data has none of their records.

    At each level: the listed groups in listed order, then the groups the
    data has that were not listed, as the data ordered them, then Others. A
    listed group with no data gets a key that stops at its own level, so it
    is drawn as one row of empty cells rather than as the parent of nothing.
    Raw values of the added keys are put in ``raw_data``.
    """

    def arrange(level, prefix, prefix_raw, keys):
        config = configs[level]
        found = []
        children = defaultdict(list)
        for key in keys:
            value = key[level]
            if value not in children:
                found.append(value)
            children[value].append(key)

        listed = (
            {group["key"]: group["raw"] for group in config["listed"]}
            if config["groups_policy"] != "found"
            else {}
        )
        ordered = list(listed)
        ordered.extend(v for v in found if v not in listed and v != OTHERS)
        if OTHERS in found:
            ordered.append(OTHERS)

        arranged = []
        for value in ordered:
            if value in children:
                raw = raw_data[children[value][0]][level]
            else:
                raw = listed[value]
            sub_prefix = prefix + (value,)
            sub_raw = prefix_raw + [raw]
            if level + 1 < len(configs):
                deeper = arrange(
                    level + 1, sub_prefix, sub_raw, children.get(value, [])
                )
                if deeper:
                    arranged.extend(deeper)
                    continue
            arranged.append(sub_prefix)
            raw_data.setdefault(sub_prefix, sub_raw)
        return arranged

    return arrange(0, (), [], key_tuples)


def arrange_flat_keys(keys, raw_data, config):
    """The keys of one slot (a column, a chart axis or series) in display
    order, through ``arrange_keys``.

    :return: (keys, raw_data) with the listed groups the data lacks added
    """
    raw_by_tuple = {(key,): [raw_data[key]] for key in keys}
    arranged = arrange_keys([(key,) for key in keys], raw_by_tuple, [config])
    return (
        [key_tuple[0] for key_tuple in arranged],
        {key_tuple[0]: raw_by_tuple[key_tuple][0] for key_tuple in arranged},
    )
