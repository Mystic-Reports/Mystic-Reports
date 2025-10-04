"""Google Sheets rendering extension for mystic_reports_utils.

This module extends mystic_reports_utils by providing a concrete implementation
of AbstractReportRenderer for Google Sheets output.

Example:
    from mystic_reports_utils_gs.renderer import GoogleSheetRenderer

    renderer = GoogleSheetRenderer(spreadsheet_id='...', page_name='Sheet1')
    renderer.write('Hello, World!')
    renderer.send_data()
"""

from .renderer.google_sheet_renderer import (
    GoogleSheetRenderer,
    GoogleSheetRendererException,
)

__all__ = [
    "GoogleSheetRenderer",
    "GoogleSheetRendererException",
]
