"""Google Sheets renderer implementation.

This module provides GoogleSheetRenderer, a concrete implementation of
AbstractReportRenderer from mystic_reports_utils for rendering reports
to Google Sheets.
"""

from datetime import date, datetime

from odoo.tools.translate import _lt

from odoo.addons.mystic_gs.tools import GoogleAPI
from odoo.addons.mystic_reports_utils.renderer import AbstractReportRenderer

# pylint: disable=prefer-env-translation
GS_NOTIFICATION_NO_DATA = {
    "type": "ir.actions.client",
    "tag": "display_notification",
    "params": {
        "title": _lt("Export to Google Sheets failed"),
        "message": _lt("Failed to export report: no data for given parameters"),
        "type": "warning",
        "sticky": False,
    },
}

# pylint: disable=prefer-env-translation
GS_NOTIFICATION_API_ERROR = {
    "type": "ir.actions.client",
    "tag": "display_notification",
    "params": {
        "title": _lt("Export to Google Sheets failed"),
        "message": _lt("API request failed: unable to connect to Google Sheets"),
        "type": "danger",
        "sticky": False,
    },
}

# pylint: disable=prefer-env-translation
GS_NOTIFICATION_SUCCESS = {
    "type": "ir.actions.client",
    "tag": "display_notification",
    "params": {
        "title": _lt("Export to Google Sheets"),
        "message": _lt("Successfully exported to Google Sheets"),
        "type": "success",
        "sticky": False,
    },
}


class GoogleSheetRendererException(Exception):
    pass


class GoogleSheetRenderer(AbstractReportRenderer):
    def __init__(self, spreadsheet_id, page_name=None, page_id=None):
        super().__init__()
        self._google_api = GoogleAPI(spreadsheet_id)

        self._page_name = page_name
        self._page_id = page_id
        self._table = [[]]
        self._cell_merges = []
        self._table_formats = [[]]

    @property
    def google_api(self):
        return self._google_api

    @staticmethod
    def get_squares(matrix):
        out = []
        visited = []
        for y in range(len(matrix)):
            for x in range(len(matrix[y])):

                if (y, x) in visited:
                    continue
                # first touch
                if format_name := matrix[y][x]:
                    square = [y, x, y]
                    visited.append((y, x))
                    yd = y + 1
                    xd = x + 1
                    # move right while same style
                    while xd < len(matrix[y]) and matrix[y][xd] == format_name:
                        visited.append((y, xd))
                        xd += 1
                    square.append(xd)
                    # move down
                    while yd < len(matrix) and all(
                        [v == format_name for v in matrix[yd][square[1] : square[3]]]
                    ):
                        for x_row in range(square[1], square[3]):
                            visited.append((yd, x_row))
                        yd += 1
                    square[2] = yd
                    out.append((format_name, square))
        return out

    def gs_cell_formats(self):
        """Prepare GS cell formats to write to GS"""
        out = []
        for format_name, (y1, x1, y2, x2) in self.get_squares(self._table_formats):
            format_structure = self._cell_formats[format_name]
            out.append(
                {
                    "repeatCell": {
                        "range": {
                            "sheetId": self._page_id,
                            "startRowIndex": y1,
                            "endRowIndex": y2,
                            "startColumnIndex": x1,
                            "endColumnIndex": x2,
                        },
                        "cell": {"userEnteredFormat": format_structure},
                        "fields": f"userEnteredFormat({','.join(format_structure)})",
                    }
                }
            )
        return out

    def _create_cell_format(self, cell_format):
        return cell_format

    def ensure_cell_exists(self, row, col, matrix=None):
        if not matrix:
            matrix = self._table
        if new_columns := col + 1 - len(matrix[0]):
            for line in matrix:
                line.extend([None] * new_columns)
        if new_rows := row + 1 - len(matrix):
            for _i in range(new_rows):
                matrix.extend(
                    [
                        [None] * len(matrix[-1]),
                    ]
                )

    def _ensure_format(self, cell_format):
        if cell_format and cell_format not in self._cell_formats:
            raise GoogleSheetRendererException(
                "Unexpected cell format: %s" % cell_format
            )
        return cell_format

    def write_format(self, cell_format):

        self.ensure_cell_exists(
            self._current_row, self._current_col, self._table_formats
        )
        self._table_formats[self._current_row][self._current_col] = cell_format

    def _write(self, value, cell_format=None):
        if cell_format:
            self.write_format(cell_format)

        if isinstance(value, (datetime, date)):
            value = value.isoformat()

        self.ensure_cell_exists(self._current_row, self._current_col)
        self._table[self._current_row][self._current_col] = value

    def _write_row(self, value, cell_format=None):
        for v in value:
            self.write(v, cell_format)

    def _write_merged(self, row_num, col_num, data, cell_format=None):
        self._cell_merges.append(
            {
                "mergeCells": {
                    "range": {
                        "sheetId": self._page_id,
                        "startRowIndex": self._current_row,
                        "startColumnIndex": self._current_col,
                        "endRowIndex": self._current_row + row_num + 1,
                        "endColumnIndex": self._current_col + col_num + 1,
                    },
                    "mergeType": "MERGE_ALL",
                }
            }
        )
        self._write(data, cell_format)
        # self.offset(col_num)

    def send_data(self):
        # TODO: separate this from rendering phase.

        has_data = False
        for row in self._table:
            for cell in row:
                if cell:
                    has_data = True
                    break
            if has_data:
                break

        if not has_data:
            return None

        self.google_api.reset_page(self._page_id)

        self.google_api.values_batch_update_with_chunking(
            page_name=self._page_name, values=self._table
        )

        self.google_api.batch_update(
            requests=self._cell_merges + self.gs_cell_formats()
        )

        return True
