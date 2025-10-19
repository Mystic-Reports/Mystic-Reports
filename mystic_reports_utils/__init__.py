"""Core report rendering infrastructure.

Provides the foundation for building format-agnostic spreadsheet reports
through three layers:
- Renderers: Format-specific write mechanics (cursor-based API)
- Generators: Business logic for report structure and layout
- TableView: Data preparation and tabulation

Concrete renderer implementations in sibling modules:
- mystic_reports_utils_xlsx: Excel file output
- mystic_reports_utils_gs: Google Sheets output
"""

from . import models
from .generators import AbstractReportGenerator, FormatNonDefinedException
from .renderer import AbstractReportRenderer
from .table_view import (
    ColumnType,
    TableView,
    TableViewError,
    TableViewJoined,
    TableViewJoinedLeft,
)

__all__ = [
    "AbstractReportRenderer",
    "AbstractReportGenerator",
    "FormatNonDefinedException",
    "TableView",
    "TableViewJoined",
    "TableViewJoinedLeft",
    "TableViewError",
    "ColumnType",
]
