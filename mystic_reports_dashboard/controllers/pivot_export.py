"""The pivot's Excel file, with a colour scale's fills on its figures.

Dashboards post the table to ``/mystic_dashboard/pivot/export_xlsx``. The
layout matches what Odoo writes for ``/web/pivot/export_xlsx``, and that
route is left alone. A figure may also name ``bg_color`` and ``font_color``
(``#rrggbb``); those become the cell's fill and text. Anything else is
written as Odoo writes it.
"""

import io
import json
import re
from collections import deque

from werkzeug.datastructures import FileStorage

from odoo import http
from odoo.http import content_disposition, request
from odoo.tools import osutil
from odoo.tools.misc import xlsxwriter

COLOR = re.compile(r"#[0-9A-Fa-f]{6}\Z")


def _colour(value):
    """A ``#rrggbb`` colour, or nothing."""
    return value if isinstance(value, str) and COLOR.fullmatch(value) else ""


def _cell_format(workbook, cache, cell):
    """The format of one figure: bold, and the scale's fill when it has one.

    Formats are reused: a sheet may repeat one colour on many cells, and
    Excel keeps only so many distinct formats.
    """
    bg = _colour(cell.get("bg_color"))
    font = _colour(cell.get("font_color"))
    bold = bool(cell.get("is_bold"))
    if not bg and not font and not bold:
        return None
    key = (bg, font, bold)
    if key not in cache:
        fmt = {}
        if bold:
            fmt["bold"] = True
        if bg:
            fmt["bg_color"] = bg
            fmt["pattern"] = 1
        if font:
            fmt["font_color"] = font
        cache[key] = workbook.add_format(fmt)
    return cache[key]


def _drain_carry(worksheet, y, x, carry, span, blank):
    """Write the cells a taller header still covers, and advance ``x``.

    A header of height 2 or more leaves a blank under itself on the next
    header row, in the same columns. Odoo's exporter queues those.
    """
    while carry and carry[0]["x"] == x:
        cell = carry.popleft()
        for offset in range(span):
            worksheet.write(y, x + offset, "", blank)
        if cell["height"] > 1:
            carry.append({"x": x, "height": cell["height"] - 1})
        x += span
    return x


def _write_figures(worksheet, y, rows, header_plain, workbook, formats):
    """The body: a row's title, then its figures, one of them possibly filled."""
    x = 0
    for row in rows:
        worksheet.write(y, x, f"{row['indent'] * '     '}{row['title']}", header_plain)
        for cell in row["values"]:
            x = x + 1
            fmt = _cell_format(workbook, formats, cell)
            if fmt:
                worksheet.write(y, x, cell["value"], fmt)
            else:
                worksheet.write(y, x, cell["value"])
        x, y = 0, y + 1


def pivot_workbook(jdata):
    """The xlsx bytes of one pivot export payload."""
    output = io.BytesIO()
    workbook = xlsxwriter.Workbook(output, {"in_memory": True})
    worksheet = workbook.add_worksheet(jdata["title"])

    header_bold = workbook.add_format(
        {"bold": True, "pattern": 1, "bg_color": "#AAAAAA"}
    )
    header_plain = workbook.add_format({"pattern": 1, "bg_color": "#AAAAAA"})
    formats = {}

    measure_count = jdata["measure_count"]
    origin_count = jdata["origin_count"]

    # Step 1: writing col group headers
    col_group_headers = jdata["col_group_headers"]

    # x,y: current coordinates
    # carry: queue containing cell information when a cell has a >= 2 height
    #      and the drawing code needs to add empty cells below
    x, y, carry = 1, 0, deque()
    span = measure_count * (2 * origin_count - 1)
    for header_row in col_group_headers:
        worksheet.write(y, 0, "", header_plain)
        for header in header_row:
            x = _drain_carry(worksheet, y, x, carry, span, header_plain)
            for offset in range(header["width"]):
                title = header["title"] if offset == 0 else ""
                worksheet.write(y, x + offset, title, header_plain)
            if header["height"] > 1:
                carry.append({"x": x, "height": header["height"] - 1})
            x = x + header["width"]
        x = _drain_carry(worksheet, y, x, carry, span, header_plain)
        x, y = 1, y + 1

    # Step 2: writing measure headers
    measure_headers = jdata["measure_headers"]

    if measure_headers:
        worksheet.write(y, 0, "", header_plain)
        for measure in measure_headers:
            style = header_bold if measure["is_bold"] else header_plain
            worksheet.write(y, x, measure["title"], style)
            for i in range(1, 2 * origin_count - 1):
                worksheet.write(y, x + i, "", header_plain)
            x = x + (2 * origin_count - 1)
        x, y = 1, y + 1
        # set minimum width of cells to 16 which is around 88px
        worksheet.set_column(0, len(measure_headers), 16)

    # Step 3: writing origin headers
    origin_headers = jdata["origin_headers"]

    if origin_headers:
        worksheet.write(y, 0, "", header_plain)
        for origin in origin_headers:
            style = header_bold if origin["is_bold"] else header_plain
            worksheet.write(y, x, origin["title"], style)
            x = x + 1
        y = y + 1

    _write_figures(worksheet, y, jdata["rows"], header_plain, workbook, formats)

    workbook.close()
    return output.getvalue()


class MysticTableExporter(http.Controller):
    """The dashboard's pivot export, on its own address.

    A colour fill must not change the file a standard pivot downloads, so
    this does not extend Odoo's exporter. The gates are the ones on
    ``/web/pivot/export_xlsx``: a logged-in user, the CSRF token an ``http``
    route checks, and a read-only cursor. The body is the table the browser
    already holds; Odoo does not look the figures up again either.
    """

    @http.route(
        "/mystic_dashboard/pivot/export_xlsx",
        type="http",
        auth="user",
        readonly=True,
    )
    def export_xlsx(self, data, **kw):
        jdata = json.load(data) if isinstance(data, FileStorage) else json.loads(data)
        xlsx_data = pivot_workbook(jdata)
        filename = osutil.clean_filename(
            request.env._(
                "Pivot %(title)s (%(model_name)s)",
                title=jdata["title"],
                model_name=jdata["model"],
            )
        )
        return request.make_response(
            xlsx_data,
            headers=[
                (
                    "Content-Type",
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                ),
                ("Content-Disposition", content_disposition(filename + ".xlsx")),
            ],
        )
