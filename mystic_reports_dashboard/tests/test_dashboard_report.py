# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import re

import odoo.tests
from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase

from odoo.addons.mystic_reports_dashboard.models.mystic_dashboard import (
    _col_header_groups,
    _print_table_geometry,
)


class TestDashboardReport(TransactionCase):
    """What reaches a printed page, and what is kept off it."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dashboard = cls.env["mystic.dashboard"].create({"name": "Printable"})

        partner_model = cls.env["ir.model"].search([("model", "=", "res.partner")])
        field_name = cls.env["ir.model.fields"].search(
            [("model_id", "=", partner_model.id), ("name", "=", "name")]
        )
        field_country = cls.env["ir.model.fields"].search(
            [("model_id", "=", partner_model.id), ("name", "=", "country_id")]
        )
        field_create_date = cls.env["ir.model.fields"].search(
            [("model_id", "=", partner_model.id), ("name", "=", "create_date")]
        )

        table = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Partner list",
                "widget_type": "table",
                "table_mode": "simple",
                "model_id": partner_model.id,
                "model_name": "res.partner",
                "table_field_ids": [
                    (0, 0, {"field_id": field_name.id, "sequence": 10})
                ],
            }
        )
        chart = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Partners by country",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": partner_model.id,
                "model_name": "res.partner",
                "x_axis_field_id": field_country.id,
                "y_axis_aggregation": "count",
            }
        )
        pivot = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Partners by country and month",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": partner_model.id,
                "model_name": "res.partner",
                "pivot_col_field_id": field_create_date.id,
                "pivot_col_date_granularity": "month",
                "pivot_dimension_ids": [
                    (0, 0, {"field_id": field_country.id, "sequence": 10})
                ],
                "pivot_measure_ids": [(0, 0, {"aggregation": "count", "sequence": 10})],
            }
        )
        cls.table_item, cls.chart_item, cls.pivot_item = cls.env[
            "mystic.dashboard.item"
        ].create(
            [
                {
                    "dashboard_id": cls.dashboard.id,
                    "sequence": 10,
                    "item_model": "mystic.dashboard.widget",
                    "item_id": table.id,
                    "size": "4",
                },
                {
                    "dashboard_id": cls.dashboard.id,
                    "sequence": 20,
                    "item_model": "mystic.dashboard.widget",
                    "item_id": chart.id,
                    "size": "2",
                },
                {
                    "dashboard_id": cls.dashboard.id,
                    "sequence": 30,
                    "item_model": "mystic.dashboard.widget",
                    "item_id": pivot.id,
                    "size": "4",
                },
            ]
        )

    def test_print_support_depends_on_the_widget(self):
        self.assertEqual(self.table_item.print_support, "html")
        self.assertEqual(
            self.chart_item.print_support,
            "none",
            "a chart has no server-side rendering yet",
        )

    def test_a_print_layout_refuses_what_cannot_print(self):
        layout = self.env["mystic.dashboard.layout"].create(
            {"dashboard_id": self.dashboard.id, "kind": "print"}
        )
        with self.assertRaises(ValidationError):
            self.env["mystic.dashboard.layout.placement"].create(
                {"layout_id": layout.id, "item_id": self.chart_item.id}
            )

    def test_print_layout_copies_only_printable_widgets(self):
        screen = self.env["mystic.dashboard.layout"].create(
            {"dashboard_id": self.dashboard.id, "kind": "screen"}
        )
        self.env["mystic.dashboard.layout.placement"].create(
            [
                {"layout_id": screen.id, "item_id": self.table_item.id, "y": 0},
                {"layout_id": screen.id, "item_id": self.chart_item.id, "y": 6},
            ]
        )

        self.dashboard.ensure_layout("print")

        placed = self.dashboard.get_layout("print").placement_ids.item_id
        self.assertEqual(placed, self.table_item)

    def test_report_table_gives_labels_more_room_than_figures(self):
        html = (
            self.env["ir.actions.report"]
            ._render_qweb_html(
                "mystic_reports_dashboard.report_dashboard", self.dashboard.ids
            )[0]
            .decode()
        )

        widths = [float(w) for w in re.findall(r'<col style="width: ([\d.]+)%', html)]
        self.assertTrue(widths, "the pivot asks for its column widths")
        self.assertAlmostEqual(
            sum(widths), 100, delta=0.5, msg="the columns share the whole table"
        )
        self.assertGreater(widths[0], widths[-1])

    def _text_item(self, name, sequence):
        """A widget whose printed width is its own, whatever its contents."""
        text = self.env["mystic.dashboard.static.widget"].create(
            {"name": name, "static_type": "text", "text_content": f"<p>{name}</p>"}
        )
        return self.env["mystic.dashboard.item"].create(
            {
                "dashboard_id": self.dashboard.id,
                "sequence": sequence,
                "item_model": "mystic.dashboard.static.widget",
                "item_id": text.id,
                "size": "4",
            }
        )

    def test_print_cells_follow_the_layout(self):
        layout = self.env["mystic.dashboard.layout"].create(
            {"dashboard_id": self.dashboard.id, "kind": "print"}
        )
        left, right, below = (
            self._text_item("Left", 1),
            self._text_item("Right", 2),
            self._text_item("Below", 3),
        )
        self.env["mystic.dashboard.layout.placement"].create(
            [
                {"layout_id": layout.id, "item_id": left.id, "x": 0, "y": 0, "w": 4},
                {"layout_id": layout.id, "item_id": right.id, "x": 6, "y": 0, "w": 4},
                {
                    "layout_id": layout.id,
                    "item_id": below.id,
                    "x": 6,
                    "y": layout.rows_per_page,
                    "w": 4,
                },
            ]
        )

        lines = self.dashboard.get_print_lines()

        self.assertEqual(
            [[cell["indent"] for cell in line["cells"]] for line in lines],
            [[0, 2], [0]],
            "the gap between two widgets on a line is kept; one left alone on "
            "its line starts at the margin",
        )
        self.assertEqual(
            [line["break_before"] for line in lines],
            [False, False],
            "widgets flow and fill the page until asked to break",
        )

    def test_blank_rows_of_the_layout_are_blank_paper(self):
        layout = self.env["mystic.dashboard.layout"].create(
            {"dashboard_id": self.dashboard.id, "kind": "print"}
        )
        top, below = self._text_item("Top", 1), self._text_item("Below", 2)
        self.env["mystic.dashboard.layout.placement"].create(
            [
                {"layout_id": layout.id, "item_id": top.id, "y": 0, "h": 4},
                {"layout_id": layout.id, "item_id": below.id, "y": 7, "h": 4},
            ]
        )

        lines = self.dashboard.get_print_lines()

        self.assertEqual(
            [line["gap_mm"] for line in lines],
            [0, 3 * 13],
            "three rows left empty below a four-row box",
        )
        self.assertEqual([line["cells"][0]["min_h_mm"] for line in lines], [52, 52])

    def test_a_widget_can_open_a_page_and_refuse_to_be_split(self):
        layout = self.env["mystic.dashboard.layout"].create(
            {"dashboard_id": self.dashboard.id, "kind": "print"}
        )
        first, second = self._text_item("First", 1), self._text_item("Second", 2)
        self.env["mystic.dashboard.layout.placement"].create(
            [
                {
                    "layout_id": layout.id,
                    "item_id": first.id,
                    "y": 0,
                    "page_break_before": True,
                    "allow_page_break": False,
                },
                {
                    "layout_id": layout.id,
                    "item_id": second.id,
                    "y": 6,
                    "page_break_before": True,
                },
            ]
        )

        lines = self.dashboard.get_print_lines()

        self.assertEqual(
            [line["break_before"] for line in lines],
            [False, True],
            "a break before the first widget would only print a blank page",
        )
        self.assertEqual(
            [line["cells"][0]["keep_whole"] for line in lines], [True, False]
        )

    def test_the_editor_saves_the_page_rules(self):
        layout = self.env["mystic.dashboard.layout"].create(
            {"dashboard_id": self.dashboard.id, "kind": "print"}
        )
        placement = self.env["mystic.dashboard.layout.placement"].create(
            {"layout_id": layout.id, "item_id": self._text_item("Note", 1).id}
        )

        layout.save_placements(
            [{"id": placement.id, "allow_page_break": False, "page_break_before": True}]
        )

        self.assertFalse(placement.allow_page_break)
        self.assertTrue(placement.page_break_before)
        self.assertEqual(
            [
                (p["allow_page_break"], p["page_break_before"])
                for p in layout.get_layout_data()["placements"]
            ],
            [(False, True)],
            "and hands them back to the editor",
        )

    def test_report_table_keeps_its_class(self):
        """QWeb replaces a static class with a computed one, silently."""
        html = (
            self.env["ir.actions.report"]
            ._render_qweb_html(
                "mystic_reports_dashboard.report_dashboard", self.dashboard.ids
            )[0]
            .decode()
        )

        self.assertIn('class="o_mystic_report_table', html)

    def test_report_prints_a_text_widget(self):
        text = self.env["mystic.dashboard.static.widget"].create(
            {
                "name": "A note",
                "static_type": "text",
                "text_style": "heading_2",
                "text_content": "<p>Read this first</p>",
            }
        )
        self.env["mystic.dashboard.item"].create(
            {
                "dashboard_id": self.dashboard.id,
                "sequence": 5,
                "item_model": "mystic.dashboard.static.widget",
                "item_id": text.id,
                "size": "4",
            }
        )

        html = (
            self.env["ir.actions.report"]
            ._render_qweb_html(
                "mystic_reports_dashboard.report_dashboard", self.dashboard.ids
            )[0]
            .decode()
        )

        self.assertIn("Read this first", html)
        self.assertNotIn("<h4>A note</h4>", html, "the text is its own heading")

    def test_report_prints_the_table_widget(self):
        html = self.env["ir.actions.report"]._render_qweb_html(
            "mystic_reports_dashboard.report_dashboard", self.dashboard.ids
        )[0]

        self.assertIn(b"Partner list", html)
        self.assertIn(
            b"Partners by country and month", html, "a pivot prints like any table"
        )
        self.assertNotIn(b"Partners by country<", html, "a chart cannot be printed yet")


class TestPrintGeometry(TransactionCase):
    """How a table's columns are measured for the page."""

    def test_a_table_too_wide_for_its_place_gets_smaller_type(self):
        # Two names and six figures ask for 2 * 18 + 6 * 9 = 90mm
        data = {"row_headers": ["Date", "Result"], "col_headers": [["A", "Count"]] * 6}

        self.assertEqual(_print_table_geometry(data, 90)["font_pt"], 9)
        self.assertLess(_print_table_geometry(data, 45)["font_pt"], 9)
        self.assertEqual(
            _print_table_geometry(data, 10)["font_pt"],
            5,
            "type shrinks only so far; past that the layout is at fault",
        )

    def test_a_name_is_worth_three_figures(self):
        data = {"row_headers": ["Date"], "col_headers": ["Count"] * 9}

        widths = _print_table_geometry(data, 186)["widths"]

        self.assertAlmostEqual(sum(widths), 100, delta=0.1)
        self.assertAlmostEqual(widths[0], 3 * widths[-1], delta=0.1)

    def test_names_take_at_most_two_fifths_but_stay_as_wide_as_a_figure(self):
        crowded = {"row_headers": ["Date", "Result"], "col_headers": ["Count"] * 6}
        few_figures = {"row_headers": ["Date", "Result"], "col_headers": ["Count"]}

        widths = _print_table_geometry(crowded, 186)["widths"]
        self.assertAlmostEqual(sum(widths[:2]), 40, delta=0.1)

        widths = _print_table_geometry(few_figures, 186)["widths"]
        self.assertGreaterEqual(widths[0], widths[-1])

    def test_consecutive_headers_of_one_group_share_a_span(self):
        groups = _col_header_groups(
            [["Komet", "Count"], ["Komet", "Sum"], ["Asteroid", "Count"]]
        )

        self.assertEqual(
            groups,
            [{"label": "Komet", "span": 2}, {"label": "Asteroid", "span": 1}],
        )

    def test_flat_headers_have_no_groups(self):
        self.assertEqual(_col_header_groups(["Count", "Sum"]), [])
        self.assertEqual(_col_header_groups([]), [])


@odoo.tests.tagged("post_install", "-at_install")
class TestDashboardReportPdf(odoo.tests.HttpCase, TestDashboardReport):
    """The PDF itself.

    wkhtmltopdf fetches the report's stylesheet over HTTP, so this needs a
    server to fetch it from -- which is also why Odoo serves tests HTML unless
    they ask for the real thing.
    """

    def test_report_renders_a_pdf(self):
        pdf, content_type = (
            self.env["ir.actions.report"]
            .with_context(force_report_rendering=True)
            ._render_qweb_pdf(
                "mystic_reports_dashboard.report_dashboard", self.dashboard.ids
            )
        )

        self.assertEqual(content_type, "pdf")
        self.assertTrue(pdf.startswith(b"%PDF"))
        # An empty page would be a fraction of this
        self.assertGreater(len(pdf), 3000)
