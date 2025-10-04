"""XLSX renderer implementation.

This module provides XLSXRenderer, a concrete implementation of
AbstractReportRenderer from mystic_reports_utils for rendering reports
to XLSX files using xlsxwriter.
"""

import logging

from ...mystic_reports_utils.renderer import AbstractReportRenderer

_logger = logging.getLogger(__name__)


class XLSXRenderer(AbstractReportRenderer):
    """Simple class to simplify xlsx rendering.

    It implemnts conept of cursor.
    Each operation automatically changes position of cursor.
    Thus we do not need to think about current position for each write operation.
    We can just write data, and after each write position of cursor
    will be changed to next column.
    """

    def __init__(self, workbook, sheet):
        super().__init__()
        self._workbook = workbook
        self._sheet = sheet

    @property
    def workbook(self):
        return self._workbook

    @property
    def sheet(self):
        return self._sheet

    def _create_cell_format(self, cell_format):
        """Create new cell format"""
        return self.workbook.add_format(cell_format)

    def _write(self, value, cell_format=None):
        self.sheet.write(self._current_row, self._current_col, value, cell_format)

    def _write_row(self, values, cell_format=None):
        self.sheet.write_row(self._current_row, self._current_col, values, cell_format)
        self.offset(len(values))

    def _write_merged(self, row_num, col_num, data, cell_format=None):
        self.sheet.merge_range(
            self._current_row,
            self._current_col,
            self._current_row + row_num,
            self._current_col + col_num,
            data,
            cell_format,
        )
