"""XLSX rendering extension for mystic_reports_utils.

This module extends mystic_reports_utils by providing a concrete implementation
of AbstractReportRenderer for XLSX (Excel) output via xlsxwriter.

Example:
    import xlsxwriter
    from mystic_reports_utils_xlsx.renderer import XLSXRenderer

    workbook = xlsxwriter.Workbook('output.xlsx')
    worksheet = workbook.add_worksheet()
    renderer = XLSXRenderer(workbook, worksheet)
    renderer.write('Hello, World!')
    workbook.close()
"""

from .renderer.xlsxrenderer import XLSXRenderer

__all__ = [
    "XLSXRenderer",
]
