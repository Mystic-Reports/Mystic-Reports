# mystic_reports_utils_xlsx/components/__init__.py
"""High-level XLSX report components.

Usage:
    from mystic_reports_utils_xlsx.components.context import ReportContext
    from mystic_reports_utils_xlsx.components.formats import init_formats
    from mystic_reports_utils_xlsx.components.pivot import write_pivot
    from mystic_reports_utils_xlsx.components.chart import write_chart
    from mystic_reports_utils_xlsx.components.grouped_table import write_grouped_table
    from mystic_reports_utils_xlsx.components.layout import render_row_pair
"""

from .chart import write_chart
from .context import ReportContext
from .formats import init_formats, threshold_format
from .grouped_table import write_grouped_table
from .layout import render_row_pair
from .pivot import write_pivot

__all__ = [
    "ReportContext",
    "init_formats",
    "threshold_format",
    "write_pivot",
    "write_chart",
    "write_grouped_table",
    "render_row_pair",
]
