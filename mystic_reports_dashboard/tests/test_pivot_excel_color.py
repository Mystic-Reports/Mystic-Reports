"""A colour scale's fills survive the trip into the Excel file."""

import io
import zipfile

from odoo.tests import tagged

from odoo.addons.mystic_reports_dashboard.controllers.pivot_export import pivot_workbook

from .common import DatavizTestCase


def _styles(book):
    with zipfile.ZipFile(io.BytesIO(book)) as archive:
        return archive.read("xl/styles.xml").decode().upper()


@tagged("post_install", "-at_install")
class TestPivotExcelColor(DatavizTestCase):
    def test_a_scale_colour_is_the_cell_fill(self):
        book = pivot_workbook(
            {
                "title": "Hits",
                "model": "res.partner",
                "measure_count": 1,
                "origin_count": 0,
                "col_group_headers": [],
                "measure_headers": [],
                "origin_headers": [
                    {"title": "Kyiv", "width": 1, "height": 1, "is_bold": False},
                    {"title": "Lviv", "width": 1, "height": 1, "is_bold": False},
                ],
                "rows": [
                    {
                        "title": "1st brigade",
                        "indent": 0,
                        "values": [
                            {
                                "value": 1,
                                "is_bold": False,
                                "bg_color": "#a4c2f4",
                                "font_color": "#1f1f1f",
                            },
                            {
                                "value": 9,
                                "is_bold": False,
                                "bg_color": "#1c4587",
                                "font_color": "#ffffff",
                            },
                        ],
                    }
                ],
            }
        )

        styles = _styles(book)
        self.assertIn("FFA4C2F4", styles)
        self.assertIn("FF1C4587", styles)
        self.assertIn("FF1F1F1F", styles)
        self.assertIn("FFFFFFFF", styles)

    def test_a_colour_that_is_not_one_is_ignored(self):
        book = pivot_workbook(
            {
                "title": "Hits",
                "model": "res.partner",
                "measure_count": 1,
                "origin_count": 0,
                "col_group_headers": [],
                "measure_headers": [],
                "origin_headers": [
                    {"title": "Kyiv", "width": 1, "height": 1, "is_bold": False}
                ],
                "rows": [
                    {
                        "title": "1st brigade",
                        "indent": 0,
                        "values": [
                            {
                                "value": 1,
                                "is_bold": False,
                                "bg_color": "red",
                                "font_color": "javascript:alert(1)",
                            }
                        ],
                    }
                ],
            }
        )

        styles = _styles(book)
        self.assertNotIn("RED", styles)
        self.assertNotIn("JAVASCRIPT", styles)
