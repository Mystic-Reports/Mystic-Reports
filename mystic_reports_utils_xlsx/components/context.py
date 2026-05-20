# mystic_reports_utils_xlsx/components/context.py
"""Report rendering context — shared state for all component renderers."""


class ReportContext:
    """Shared state passed to every render function.

    Owns: workbook, sheets, row position, formats, column offset.
    Subclass to add domain-specific state (e.g., Odoo env, unit hierarchy).
    """

    def __init__(self, workbook, sheet, data_sheet, formats):
        self.wb = workbook
        self._sheet = sheet
        self._data_sheet = data_sheet
        self._data_row = 0
        self._row = 0
        self._col_offset = 0
        self._formats = formats
        self.columns = None  # Optional: ordered column names for pivots/charts

    @property
    def col(self):
        """Base column offset for side-by-side rendering."""
        return self._col_offset
