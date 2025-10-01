import logging
from typing import Optional, Any

from mystic_reports_utils.abstract_report_renderer import AbstractReportRenderer
from .xlsx_provider import AbstractXLSXProvider, MockXLSXProvider

_logger = logging.getLogger(__name__)


class XLSXRendererException(Exception):
    pass


class XLSXRenderer(AbstractReportRenderer):
    """XLSX renderer with cursor-based interface.

    Implements concept of cursor - each operation automatically changes
    position of cursor so you don't need to track current position.
    """

    def __init__(
        self,
        xlsx_provider: Optional[AbstractXLSXProvider] = None,
        filename: Optional[str] = None,
        sheet_name: str = "Sheet1"
    ):
        """
        Initialize XLSXRenderer.

        Args:
            xlsx_provider: XLSX provider. If None, uses MockXLSXProvider
            filename: Filename for the workbook (required if xlsx_provider is None)
            sheet_name: Name of the worksheet
        """
        super().__init__()

        if xlsx_provider is None:
            self._xlsx_provider = MockXLSXProvider()
        else:
            self._xlsx_provider = xlsx_provider

        self._workbook = self._xlsx_provider.create_workbook(filename)
        self._sheet = self._xlsx_provider.get_worksheet(self._workbook, sheet_name)
        self._sheet_name = sheet_name

    @property
    def workbook(self):
        return self._workbook

    @property
    def sheet(self):
        return self._sheet

    @property
    def xlsx_provider(self):
        return self._xlsx_provider

    def _create_cell_format(self, cell_format):
        """Create new cell format using the provider."""
        return self._xlsx_provider.add_format(self._workbook, cell_format)

    def _write(self, value, cell_format=None):
        self._xlsx_provider.write_cell(
            self._sheet, self._current_row, self._current_col, value, cell_format
        )

    def _write_row(self, values, cell_format=None):
        self._xlsx_provider.write_row(
            self._sheet, self._current_row, self._current_col, values, cell_format
        )
        self.offset(len(values))

    def _write_merged(self, row_num, col_num, data, cell_format=None):
        self._xlsx_provider.merge_range(
            self._sheet,
            self._current_row,
            self._current_col,
            self._current_row + row_num,
            self._current_col + col_num,
            data,
            cell_format,
        )

    def close(self):
        """Close the workbook."""
        self._xlsx_provider.close_workbook(self._workbook)