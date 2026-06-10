"""Cursor-based rendering interface for spreadsheet-style output.

Renderers handle the mechanical details of writing to a specific format
(XLSX, Google Sheets, etc.) using a cursor-based API. The cursor automatically
advances, eliminating tedious position tracking when building sequential layouts.

Concrete implementations:
- mystic_reports_utils_xlsx.XLSXRenderer: Writes to Excel files
- mystic_reports_utils_gs.GoogleSheetRenderer: Writes to Google Sheets
"""

import abc
import logging
from contextlib import contextmanager

_logger = logging.getLogger(__name__)


class AbstractReportRenderer(abc.ABC):
    """Define cursor-like interface to generate Excel-style reports.

    This is abstract class, that do not define concrete implementation.
    """

    def __init__(self):
        # Current position of cursor

        # TODO: may be inplement as stack? to be able to do few operation in
        # different places and return back
        self._current_row = 0
        self._current_col = 0
        self._current_offset = 0

        self._cell_formats = {}

    @property
    def cell_formats(self):
        """Return dict with registered formats"""
        return self._cell_formats

    def cell_format(self, name):
        """Return format by name"""
        return self._cell_formats[name]

    def _create_cell_format(self, cell_format):
        """Create new cell format"""
        return cell_format

    def add_cell_format(self, name, cell_format):
        """Register new cell format"""
        self._cell_formats[name] = self._create_cell_format(cell_format)
        return self._cell_formats[name]

    def _ensure_format(self, cell_format):
        """If format is string, then try to find one of registered formats
        Otherwise pass directly expect that format is correct value for specific renderer)
        """
        if isinstance(cell_format, str):
            cell_format = self._cell_formats[cell_format]
        return cell_format

    @property
    def row(self):
        """Current row position"""
        return self._current_row

    @property
    def col(self):
        """Current col position"""
        return self._current_col

    def offset(self, num=1):
        """Offset by num columns"""
        self._current_col += num

    @contextmanager
    def with_offset(self, num, ln=False):
        """Do something with specified column offset"""
        self._current_offset += num
        self._current_col = self._current_offset
        yield
        self._current_offset -= num
        self._current_col = self._current_offset

        if ln:
            self.ln()

    @contextmanager
    def keep_layer_column(self, offset, name):
        """
        Layer Columns for Multi-Table Display

        Our reporting system needs to display multiple tables arranged
        horizontally in a row.
        We use the term "Layer Columns" to represent this layout logic.
        Each layer column can contain a separate table with its own
        data structure and formatting.

        In general is a combination of keep_offset and keep_row methods
        """
        with self.with_offset(offset), self.keep_row():
            self.write_ln(name)
            yield

    @contextmanager
    def keep_offset(self, ln=False):
        """Do somethin with current column offset"""
        old_offset = self._current_offset
        self._current_offset = self._current_col
        yield
        self._current_offset = old_offset

        if ln:
            self.ln()

    @contextmanager
    def keep_row(self):
        """Do something and return cursor position ."""
        old_row = self._current_row
        yield
        self._current_row = old_row

    @contextmanager
    def with_row(self, row):
        """Do something starting with row, and return back"""
        old_row = self._current_row
        self._current_row = row
        yield
        self._current_row = old_row

    @contextmanager
    def allocate_rows(self, num):
        """Allocate specified number of rows for block
        that will be executed within this context manager.

        After block finishes, this context manager will change current row
        to position as if rendered block took num rows.
        """
        start_row = self._current_row
        yield
        self._current_row = start_row + num

    def seek(self, row=None, col=None):
        """Change current position.
        returns old position (row, col),
        that could be saved to return to it later
        """
        old_row, old_col = self._current_row, self._current_col
        new_row = self._current_row if row is None else row
        new_col = self._current_col if col is None else col
        self._current_row, self._current_col = new_row, new_col
        return old_row, old_col

    def ln(self, num=1):
        """Move next row"""
        self._current_col = self._current_offset
        self._current_row += num

    @abc.abstractmethod
    def _write(self, value, cell_format=None):
        """Concreet implementation of write method"""

    def write(self, value, cell_format=None):
        """wrapper for sheet.write(_current_row, _current_col, value, ...)
        + move on next col
        """
        # pylint: disable=method-required-super
        cell_format = self._ensure_format(cell_format)
        self._write(value, cell_format=cell_format)
        self.offset()

    def write_ln(self, value, *args, **kwargs):
        """wrapper for sheet.write(_current_row, _current_col, value, ...)
        + move on next col
        + move on next line
        """
        self.write(value, *args, **kwargs)
        self.ln()

    @abc.abstractmethod
    def _write_row(self, values, cell_format=None):
        """Concrete implementation of write_row method"""

    def write_row(
        self, values, cell_format=None, zero_as_space=False, row_formats=None
    ):
        """wrapper for sheet.write_row(_current_row, _current_col, values, ...)
        + move on next col
        """
        cell_format = self._ensure_format(cell_format)
        if zero_as_space:
            values = ["" if zero_as_space and i == 0 else i for i in values]
        if row_formats:
            assert len(row_formats) == len(values)
            for i, v in enumerate(values):
                self.write(v, cell_format=self._ensure_format(row_formats[i]))
        else:
            self._write_row(values, cell_format=cell_format)

    def write_row_ln(self, values, *args, **kwargs):
        """wrapper for sheet.write_row(_current_row, _current_col, values, ...)
        + move on next col
        + move on next line
        """
        self.write_row(values, *args, **kwargs)
        self.ln()

    @abc.abstractmethod
    def _write_merged(self, row_num, col_num, data, cell_format=None):
        pass

    def write_merged(self, row_num, col_num, data, cell_format=None):
        """Write data to merged column
        :param row_num: number of rows to merge from current position
        :param col_num: number of columns to merge from current postion
        """
        cell_format = self._ensure_format(cell_format)
        self._write_merged(row_num, col_num, data, cell_format=cell_format)
        self.offset(col_num + 1)
