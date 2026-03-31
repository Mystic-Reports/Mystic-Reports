# mystic_reports_utils_xlsx/components/pivot.py
"""Pivot table renderers — 1D and 2D."""

from collections import OrderedDict

from .helpers import fmt_display, label, numeric, write_num


def write_pivot(ctx, section):
    """Render a pivot table from Odoo read_group data."""
    model = ctx.env[section["model"]]
    domain = ctx._full_domain(section)

    row_field = section["row"]
    col_field = section.get("col")
    measure = section.get("measure")
    agg = section.get("agg", "sum")
    extra_measures = section.get("extra_measures", [])

    groupby = [row_field]
    if col_field:
        groupby.append(col_field)

    fields_spec = []
    if agg == "count":
        fields_spec.append("__count")
    else:
        fields_spec.append(f"{measure}:{agg}")
    for fname, fagg in extra_measures:
        fields_spec.append("__count" if fagg == "count" else f"{fname}:{fagg}")

    data = model.read_group(domain, fields_spec, groupby, lazy=False)

    if not data:
        ctx._sheet.write(ctx._row, 0, section["title"], ctx._formats["section"])
        ctx._row += 1
        ctx._sheet.write(ctx._row, 0, "Немає даних")
        ctx._row += 2
        return

    if col_field:
        _write_pivot_2d(ctx, section, data, row_field, col_field, measure, agg)
    else:
        _write_pivot_1d(ctx, section, data, row_field, measure, agg, extra_measures)


def _write_pivot_1d(ctx, section, data, row_field, measure, agg, extra_measures):
    s = ctx._sheet
    f = ctx._formats
    field_labels = getattr(ctx, "field_labels", None)

    s.write(ctx._row, 0, section["title"], f["section"])
    ctx._row += 1

    measure_cols = []
    if agg == "count":
        measure_cols.append(("__count", label("__count", field_labels)))
    else:
        measure_cols.append((measure, label(measure, field_labels)))
    for fname, fagg in extra_measures:
        key = "__count" if fagg == "count" else fname
        measure_cols.append((key, label(key, field_labels)))

    s.write(ctx._row, 0, label(row_field, field_labels), f["header"])
    for ci, (_, lbl) in enumerate(measure_cols, 1):
        s.write(ctx._row, ci, lbl, f["header"])
    ctx._row += 1

    totals = [0] * len(measure_cols)
    for rec in data:
        s.write(ctx._row, 0, fmt_display(rec, row_field), f["cell"])
        for ci, (mfield, _) in enumerate(measure_cols):
            val = numeric(rec.get(mfield, 0))
            write_num(s, ctx._row, ci + 1, val, f)
            totals[ci] += val
        ctx._row += 1

    s.write(ctx._row, 0, "Всього", f["total_label"])
    for ci, total in enumerate(totals):
        s.write_number(ctx._row, ci + 1, total, f["total_number"])
    ctx._row += 2


def _write_pivot_2d(  # noqa: C901
    ctx, section, data, row_field, col_field, measure, agg
):
    s = ctx._sheet
    f = ctx._formats
    field_labels = getattr(ctx, "field_labels", None)
    remap = getattr(ctx, "remap_unit", None)

    s.write(ctx._row, 0, section["title"], f["section"])
    ctx._row += 1

    data_rows = list(OrderedDict.fromkeys(fmt_display(r, row_field) for r in data))
    if section.get("fixed_rows"):
        row_labels = list(section["fixed_rows"])
        for r in data_rows:
            if r not in row_labels:
                row_labels.append(r)
    else:
        row_labels = data_rows

    raw_cols = list(OrderedDict.fromkeys(fmt_display(r, col_field) for r in data))
    if section.get("fixed_cols"):
        col_labels = list(section["fixed_cols"])
        for c in raw_cols:
            if c not in col_labels:
                col_labels.append(c)
    elif col_field == "unit_id" and ctx.columns:
        col_labels = list(ctx.columns)
    else:
        col_labels = raw_cols
    value_field = "__count" if agg == "count" else measure

    matrix = {}
    for rec in data:
        rk = fmt_display(rec, row_field)
        if col_field == "unit_id" and remap:
            ck = remap(rec)
        else:
            ck = fmt_display(rec, col_field)
        val = numeric(rec.get(value_field, 0))
        key = (rk, ck)
        matrix[key] = matrix.get(key, 0) + val

    if section.get("sort_rows_desc"):
        row_labels.sort(
            key=lambda r: sum(matrix.get((r, c), 0) for c in col_labels),
            reverse=True,
        )

    s.write(ctx._row, 0, label(row_field, field_labels), f["header"])
    for ci, clabel in enumerate(col_labels, 1):
        s.write(ctx._row, ci, clabel, f["header"])
    s.write(ctx._row, len(col_labels) + 1, "Загалом", f["header"])
    ctx._row += 1

    col_totals = [0] * len(col_labels)
    grand_total = 0
    for rlabel in row_labels:
        s.write(ctx._row, 0, rlabel, f["cell"])
        row_sum = 0
        for ci, clabel in enumerate(col_labels):
            val = matrix.get((rlabel, clabel), 0)
            write_num(s, ctx._row, ci + 1, val, f)
            col_totals[ci] += val
            row_sum += val
        write_num(s, ctx._row, len(col_labels) + 1, row_sum, f)
        grand_total += row_sum
        ctx._row += 1

    s.write(ctx._row, 0, "Всього", f["total_label"])
    for ci, ct in enumerate(col_totals):
        s.write_number(ctx._row, ci + 1, ct, f["total_number"])
    s.write_number(ctx._row, len(col_labels) + 1, grand_total, f["total_number"])
    ctx._row += 2
