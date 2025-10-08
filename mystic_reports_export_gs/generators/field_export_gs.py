from odoo.addons.mystic_reports_utils import AbstractReportGenerator, TableView


class ReportFieldExportGSMixin:
    def _register_cell_formats(self):
        """Register cell formats for Google Sheets"""
        self.renderer.add_cell_format("bold", {"textFormat": {"bold": True}})
        self.renderer.add_cell_format(
            "date", {"numberFormat": {"type": "DATE", "pattern": "dd.MM.yyyy"}}
        )
        self.renderer.add_cell_format(
            "bold-center",
            {"textFormat": {"bold": True}, "horizontalAlignment": "CENTER"},
        )
        self.renderer.add_cell_format(
            "percentage", {"numberFormat": {"type": "PERCENT", "pattern": "0%"}}
        )
        self.renderer.add_cell_format(
            "percentage_dec", {"numberFormat": {"type": "PERCENT", "pattern": "0.00%"}}
        )


class ReportFieldExportGS(ReportFieldExportGSMixin, AbstractReportGenerator):
    """Generator for field-based export to Google Sheets."""

    def __init__(self, renderer, data):
        super().__init__(renderer, data)
        self.require_format("bold")
        self.require_format("date")

    def generate_data(self):
        """Generate export data with selected fields."""
        rows, headers = self.data._prepare_export_data()
        with self.renderer.allocate_rows(len(rows)):
            self._render_single_table("Export", TableView(rows, headers))
