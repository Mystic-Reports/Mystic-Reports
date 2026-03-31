# Generic chart renderers for XLSX reports.
# Each function receives the builder context (ctx) as first arg.

import logging
from collections import OrderedDict

from .constants import CHART_COLORS, CHART_HEIGHT, CHART_ROWS, CHART_WIDTH
from .helpers import (
    extract_date,
    fmt_display,
    full_date_range,
    label,
    numeric,
    x_display,
)

_log = logging.getLogger(__name__)


def write_chart(ctx, section):
    model = ctx.env[section["model"]]
    domain = ctx._full_domain(section)

    x_field = section.get("x_groupby", section["x"])
    y_field = section["y"]
    y_agg = section.get("y_agg", "sum")
    series_field = section.get("series")
    chart_type = section.get("chart_type", "bar")

    groupby = [x_field]
    if series_field:
        groupby.append(series_field)

    fields_spec = [f"{y_field}:{y_agg}"]
    data = model.read_group(domain, fields_spec, groupby, lazy=False)

    if not data:
        ctx._sheet.write(ctx._row, 0, section["title"], ctx._formats["section"])
        ctx._row += 1
        ctx._sheet.write(ctx._row, 0, "Немає даних")
        ctx._row += 2
        return

    if series_field:
        _write_chart_multi(
            ctx, section, data, x_field, y_field, series_field, chart_type
        )
    else:
        _write_chart_single(ctx, section, data, x_field, y_field, chart_type)


def _apply_chart_style(ctx, chart, section):
    chart_type = section.get("chart_type", "bar")

    chart.set_size({"width": CHART_WIDTH, "height": CHART_HEIGHT})
    chart.set_title({"name": section["title"], "name_font": {"size": 11, "bold": True}})
    chart.set_plotarea({"border": {"none": True}, "fill": {"color": "white"}})
    chart.set_chartarea({"border": {"none": True}})

    if chart_type in ("pie", "doughnut"):
        chart.set_legend({"none": True})
    elif chart_type == "line" or (chart_type == "bar" and not section.get("stacked")):
        chart.set_legend({"position": "top", "font": {"size": 9}})
    else:
        chart.set_legend({"position": "right", "font": {"size": 9}})

    if chart_type not in ("pie", "doughnut"):
        x_opts = {"major_gridlines": {"visible": False}}
        interval = section.get("x_interval")
        if interval:
            x_opts["num_font"] = {"rotation": -45, "size": 8}
            # Bar/column charts: text axis for even spacing.
            # Line charts: date axis for proportional time scale.
            if chart_type != "bar":
                if interval == "day":
                    x_opts["date_axis"] = True
                    x_opts["num_format"] = "DD.MM.YYYY"
                elif interval == "week":
                    x_opts["date_axis"] = True
                    x_opts["num_format"] = "DD.MM"
        chart.set_x_axis(x_opts)
        chart.set_y_axis(
            {
                "min": 0,
                "major_gridlines": {
                    "visible": True,
                    "line": {"color": "#D9D9D9"},
                },
            }
        )


def _series_props(idx, chart_type):
    color = CHART_COLORS[idx % len(CHART_COLORS)]
    if chart_type in ("pie", "doughnut"):
        return {}
    if chart_type == "line":
        return {
            "line": {"width": 2, "color": color},
            "marker": {"type": "circle", "size": 3, "fill": {"color": color}},
        }
    return {"fill": {"color": color}}


def _xlsxwriter_chart_type(chart_type, section):
    stacked = section.get("stacked", False)
    if chart_type == "bar":
        ct = {"type": "column"}
        if stacked:
            ct["subtype"] = "stacked"
        return ct
    if chart_type == "line":
        return {"type": "line"}
    if chart_type == "pie":
        return {"type": "pie"}
    if chart_type == "doughnut":
        return {"type": "doughnut"}
    return {"type": chart_type}


def _write_chart_single(ctx, section, data, x_field, y_field, chart_type):
    ds = ctx._data_sheet
    dn = "_data"
    table_start = ctx._data_row

    if chart_type in ("pie", "doughnut"):
        total = sum(numeric(r.get(y_field, 0)) for r in data)
        threshold = total * 0.03 if total else 0
        rows = []
        other = 0
        for rec in data:
            lbl = x_display(rec, x_field, section)
            val = numeric(rec.get(y_field, 0))
            if val < threshold:
                other += val
            else:
                rows.append((lbl, val))
        if other > 0:
            merged = False
            for i, (lbl, v) in enumerate(rows):
                if lbl == "Інше":
                    rows[i] = ("Інше", v + other)
                    merged = True
                    break
            if not merged:
                rows.append(("Інше", other))
    else:
        rows = [
            (x_display(rec, x_field, section), numeric(rec.get(y_field, 0)))
            for rec in data
        ]

    ds.write(ctx._data_row, 0, label(x_field))
    ds.write(ctx._data_row, 1, label(y_field))
    ctx._data_row += 1

    for lbl, val in rows:
        ds.write(ctx._data_row, 0, lbl)
        ds.write(ctx._data_row, 1, val)
        ctx._data_row += 1

    data_end = ctx._data_row - 1
    xl_type = _xlsxwriter_chart_type(chart_type, section)
    chart = ctx.wb.add_chart(xl_type)

    series_cfg = {
        "categories": [dn, table_start + 1, 0, data_end, 0],
        "values": [dn, table_start + 1, 1, data_end, 1],
        "name": section["title"],
    }
    series_cfg.update(_series_props(0, chart_type))
    if chart_type == "pie":
        series_cfg["data_labels"] = {
            "percentage": True,
            "category": True,
            "separator": "\n",
            "position": "outside_end",
            "leader_lines": True,
            "font": {"size": 8},
        }
    elif chart_type == "doughnut":
        series_cfg["data_labels"] = {
            "percentage": True,
            "category": True,
            "separator": "\n",
            "font": {"size": 8},
        }
    chart.add_series(series_cfg)

    _apply_chart_style(ctx, chart, section)

    if ctx.col > 0:
        # Side-by-side: chart placed at col offset, half width
        chart.set_size({"width": 500, "height": 500})
        ctx._sheet.insert_chart(ctx._row, ctx.col, chart)
    else:
        ctx._sheet.insert_chart(ctx._row, 0, chart)
        ctx._row += CHART_ROWS
    ctx._data_row += 1


def _write_chart_multi(ctx, section, data, x_field, y_field, series_field, chart_type):
    ds = ctx._data_sheet
    dn = "_data"
    date_fmt = ctx._formats["date_cell"]
    interval = section.get("x_interval")
    use_date_axis = interval == "day"

    raw_series = list(OrderedDict.fromkeys(fmt_display(r, series_field) for r in data))
    if series_field == "unit_id":
        series_labels = list(ctx.columns)
    else:
        series_labels = raw_series

    matrix = {}
    for rec in data:
        sk = (
            ctx.remap_unit(rec)
            if hasattr(ctx, "remap_unit")
            else fmt_display(rec, series_field)
        )
        if use_date_axis:
            xk = extract_date(rec, x_field)
        else:
            xk = x_display(rec, x_field, section)
        if xk is not None:
            matrix[(sk, xk)] = numeric(rec.get(y_field, 0))

    if use_date_axis:
        x_values = full_date_range(ctx.date_start, ctx.date_end, section)
        # Sanity check: if data exists, at least one key must match the range
        if matrix and x_values:
            data_dates = {k[1] for k in matrix}
            if not data_dates & set(x_values):
                _log.error(
                    "Chart '%s': date mismatch — data has %s, range has %s",
                    section.get("title", "?"),
                    sorted(data_dates)[:3],
                    x_values[:3],
                )
    else:
        x_values = list(
            OrderedDict.fromkeys(x_display(r, x_field, section) for r in data)
        )

    table_start = ctx._data_row
    ds.write(ctx._data_row, 0, label(x_field))
    for si, slabel in enumerate(series_labels, 1):
        ds.write(ctx._data_row, si, slabel)
    ctx._data_row += 1

    # Bar charts use text categories (evenly spaced), line charts use date axis
    write_dates_as_text = use_date_axis and chart_type == "bar"
    for xval in x_values:
        if use_date_axis and not write_dates_as_text:
            ds.write_datetime(ctx._data_row, 0, xval, date_fmt)
        elif write_dates_as_text:
            if interval == "day":
                ds.write(ctx._data_row, 0, xval.strftime("%d.%m.%Y"))
            else:
                ds.write(ctx._data_row, 0, xval.strftime("%d.%m"))
        else:
            ds.write(ctx._data_row, 0, xval)
        for si, slabel in enumerate(series_labels, 1):
            ds.write(ctx._data_row, si, matrix.get((slabel, xval), 0))
        ctx._data_row += 1

    data_end = ctx._data_row - 1
    xl_type = _xlsxwriter_chart_type(chart_type, section)
    chart = ctx.wb.add_chart(xl_type)

    for si, _slabel in enumerate(series_labels, start=1):
        series_cfg = {
            "name": [dn, table_start, si],
            "categories": [dn, table_start + 1, 0, data_end, 0],
            "values": [dn, table_start + 1, si, data_end, si],
        }
        series_cfg.update(_series_props(si - 1, chart_type))
        if si == 1 and chart_type == "bar":
            series_cfg["gap"] = 50
        chart.add_series(series_cfg)

    _apply_chart_style(ctx, chart, section)
    ctx._sheet.insert_chart(ctx._row, 0, chart)
    ctx._row += CHART_ROWS
    ctx._data_row += 1
