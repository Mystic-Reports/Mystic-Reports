# mystic_reports_utils_xlsx/components/grouped_table.py
"""Grouped table renderer — vertically merged category column."""

from .formats import FAILURE_THRESHOLDS, threshold_format
from .helpers import write_num


def write_grouped_table(
    ctx, title, col0_hdr, col1_hdr, units, groups, fmt_overrides=None
):
    """Render table with vertically-merged category in col 0.

    groups = [("Category", [("Metric", {unit: value}, fmt_key_or_None), ...]), ...]
    """
    s = ctx._sheet
    f = ctx._formats
    ncols = len(units)

    s.merge_range(ctx._row, 0, ctx._row, ncols + 3, title, f["section"])
    ctx._row += 1

    s.write(ctx._row, 0, col0_hdr, f["header"])
    s.write(ctx._row, 1, col1_hdr, f["header"])
    for ci, u in enumerate(units, 2):
        s.write(ctx._row, ci, u, f["header"])
    s.write(ctx._row, ncols + 2, "Загалом", f["header"])
    ctx._row += 1

    for cat_label, metrics in groups:
        n_metrics = len(metrics)
        if n_metrics > 1:
            s.merge_range(
                ctx._row,
                0,
                ctx._row + n_metrics - 1,
                0,
                cat_label,
                f["cell"],
            )
        else:
            s.write(ctx._row, 0, cat_label, f["cell"])

        for _mi, (metric_name, val_map, cell_fmt) in enumerate(metrics):
            s.write(ctx._row, 1, metric_name, f["cell"])
            row_sum = 0
            for ci, u in enumerate(units, 2):
                val = val_map.get(u, 0)
                if cell_fmt and fmt_overrides:
                    fmt_fn = fmt_overrides.get(cell_fmt)
                    if fmt_fn:
                        s.write_number(ctx._row, ci, val, fmt_fn(val))
                        row_sum += val
                        continue
                if cell_fmt == "pct":
                    s.write_number(
                        ctx._row,
                        ci,
                        val,
                        threshold_format(f, val, FAILURE_THRESHOLDS),
                    )
                else:
                    write_num(s, ctx._row, ci, val, f)
                row_sum += val
            if cell_fmt == "pct":
                s.write_number(
                    ctx._row,
                    ncols + 2,
                    row_sum,
                    threshold_format(f, row_sum, FAILURE_THRESHOLDS),
                )
            else:
                write_num(s, ctx._row, ncols + 2, row_sum, f)
            ctx._row += 1

    ctx._row += 1
