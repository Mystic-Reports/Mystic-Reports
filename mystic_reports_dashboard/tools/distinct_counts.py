"""Distinct counts of a table's groups, every level read in one query.

A distinct count does not add up: a value found in two groups counts once in
their total. So each level a table shows, its cells, subtotals and totals,
is a grouping set of one query rather than a sum of the level under it, and
a slot's folded groups and its Others group are grouped in SQL, keyed as
``Slot.fold`` keys them.
"""

from collections import defaultdict

from odoo.tools import SQL

from .listed_groups import OTHERS

NUMBER_TYPES = ("integer", "float", "monetary")


def distinct_counts(model, domain, slots, grouping_sets, field_names):
    """How many different values each of ``field_names`` holds among the
    records of ``domain``, grouped by each of ``grouping_sets``.

    Read as ``read_group`` reads: as the current user, record rules and
    field access applied, a date grouped by its interval in the user's
    timezone and keyed by the label ``read_group`` gives it.

    :param model: the records' model
    :param slots: as ``tools.settings`` declares them; without any, the one
        grouping set is the empty one
    :param grouping_sets: tuples of indexes into ``slots``, in order
    :param field_names: fields of ``model`` whose values are counted
    :return: ``{(grouping set, keys): [count of each field]}``, the keys
        those of the set's slots, in its order
    """
    model.browse().check_access("read")
    query = model._search(domain)
    specs = []
    selected = []
    for index, slot in enumerate(slots):
        # A date without an interval is grouped by month, as read_group does
        spec = model._read_group_get_annotated_groupby([slot.groupby], lazy=False)[
            slot.groupby
        ]
        specs.append(spec)
        value = model._read_group_groupby(spec, query)
        if model._fields[slot.field_name].type in NUMBER_TYPES:
            # Odoo reads an empty number as 0, a domain on 0 finds both, and
            # their groups share a key (0 == False): the table shows them as
            # one row, so its count is of both
            value = SQL("COALESCE(%s, 0)", value)
        bucket = _bucket(slot, value)
        selected += [
            SQL("%s AS %s", bucket, SQL.identifier(f"b{index}")),
            SQL(
                "CASE WHEN %s IS NULL THEN %s END AS %s",
                bucket,
                value,
                SQL.identifier(f"v{index}"),
            ),
        ]
    for index, field_name in enumerate(field_names):
        selected.append(
            SQL(
                "%s AS %s",
                model._field_to_sql(model._table, field_name, query),
                SQL.identifier(f"f{index}"),
            )
        )

    def columns(indexes):
        return SQL(", ").join(
            SQL.identifier(f"{kind}{index}") for index in indexes for kind in "bv"
        )

    size = len(slots)
    # GROUPING() takes no empty list; without slots every record is one group
    heads = (
        [
            SQL(
                "GROUPING(%s)",
                SQL(", ").join(SQL.identifier(f"v{index}") for index in range(size)),
            ),
            columns(range(size)),
        ]
        if slots
        else [SQL("0")]
    )
    rows = model.env.execute_query(
        SQL(
            "SELECT %s, %s FROM (%s) AS counted GROUP BY GROUPING SETS (%s)",
            SQL(", ").join(heads),
            SQL(", ").join(
                SQL("COUNT(DISTINCT %s)", SQL.identifier(f"f{index}"))
                for index in range(len(field_names))
            ),
            query.select(*selected),
            SQL(", ").join(
                SQL("(%s)", columns(grouping_set)) for grouping_set in grouping_sets
            ),
        )
    )

    # GROUPING() sets a slot's bit when the slot is left out, the first
    # slot's bit the highest
    by_mask = {
        sum(
            1 << (size - 1 - index) for index in range(size) if index not in group
        ): group
        for group in grouping_sets
    }
    labels = _date_labels(model, slots, specs, rows)
    counts = {}
    for mask, *values in rows:
        grouping_set = by_mask[mask]
        keys = []
        for index in grouping_set:
            bucket, value = values[2 * index], values[2 * index + 1]
            if bucket is not None:
                keys.append(bucket)
            elif value is None:
                keys.append(False)
            else:
                keys.append(labels[index].get(value, value))
        counts[(grouping_set, tuple(keys))] = values[2 * size :]
    return counts


def _bucket(slot, value):
    """The SQL of the key of the group a value is in when that is not the
    value's own: a group a set line folds it into, or Others. NULL for any
    other value.

    :param value: the SQL of the slot's value
    """
    folded = defaultdict(list)
    for raw_value, group in slot.folding.items():
        folded[group.key].append(raw_value)
    whens = [
        SQL("WHEN %s = ANY(%s) THEN %s", value, values, key)
        for key, values in folded.items()
    ]
    if slot.groups_policy == "listed_others":
        # The records ``listed_groups.excluding`` keeps
        listed = slot.listed_values
        if False not in listed:
            whens.append(SQL("WHEN %s IS NULL THEN %s", value, OTHERS))
        kept = [value_ for value_ in listed if value_ is not False]
        whens.append(SQL("WHEN NOT (%s = ANY(%s)) THEN %s", value, kept, OTHERS))
    if not whens:
        return SQL("NULL::text")
    return SQL("CASE %s END", SQL(" ").join(whens))


def _date_labels(model, slots, specs, rows):
    """Each date slot's labels, by the values the query gave: ``read_group``
    keys a date's group by its label, formatted by Odoo itself.

    :return: a ``{value: label}`` per slot, empty for a slot of another type
    """
    labels = []
    for index, slot in enumerate(slots):
        field = model._fields[slot.field_name]
        if field.type not in ("date", "datetime"):
            labels.append({})
            continue
        spec = specs[index]
        values = list({row[2 + 2 * index] for row in rows} - {None})
        groups = [{spec: value, "__domain": []} for value in values]
        model._read_group_format_result(groups, [spec])
        labels.append(
            {value: group[spec] for value, group in zip(values, groups, strict=True)}
        )
    return labels
