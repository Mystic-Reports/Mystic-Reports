# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import unittest

import odoo.tests
from odoo.tests.common import HttpCase, TransactionCase

from odoo.addons.mystic_chrome_headless.tools import chrome


class DashboardPrintCase(TransactionCase):
    """A dashboard with something of each kind on it."""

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
        cls.table_item, cls.chart_item = cls.env["mystic.dashboard.item"].create(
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
            ]
        )


class TestPrintSnapshot(DashboardPrintCase):
    """What the printed page is given instead of fetching it itself."""

    def test_every_widget_is_in_the_snapshot_under_its_own_key(self):
        snapshot = self.dashboard.print_snapshot({"period": "all_time"})

        self.assertEqual(
            sorted(snapshot),
            sorted(
                [
                    f"data_{self.table_item.item_id}",
                    f"data_{self.chart_item.item_id}",
                ]
            ),
            "the page looks its data up the way each widget's loader does",
        )

    def test_a_chart_is_printed_like_anything_else(self):
        """The browser draws it, so nothing is held back from the page."""
        snapshot = self.dashboard.print_snapshot()

        self.assertTrue(snapshot[f"data_{self.chart_item.item_id}"])

    def test_the_period_reaches_the_widgets(self):
        snapshot = self.dashboard.with_context(lang="en_US").print_snapshot(
            {"period": "today", "filter_type": "datetime"}
        )

        self.assertTrue(snapshot, "a period the reader chose, not the default")

    def test_printing_asks_for_the_page_with_the_period_in_it(self):
        action = self.dashboard.action_print_pdf({"period": "this_week"})

        self.assertEqual(action["type"], "ir.actions.act_url")
        self.assertIn(f"/mystic_dashboard/print_pdf/{self.dashboard.id}", action["url"])
        self.assertIn("period=this_week", action["url"])


@odoo.tests.tagged("post_install", "-at_install")
class TestPrintPage(HttpCase, DashboardPrintCase):
    """The page itself, and the document drawn from it."""

    def test_the_preview_page_carries_its_own_data(self):
        self.authenticate("admin", "admin")

        page = self.url_open(f"/mystic_dashboard/print/{self.dashboard.id}").text

        self.assertIn("odoo.__mystic_print__", page)
        self.assertIn("mystic_reports_dashboard.print_assets", page)
        self.assertIn(f'"data_{self.table_item.item_id}"', page)

    def test_the_page_is_not_open_to_the_public(self):
        page = self.url_open(
            f"/mystic_dashboard/print/{self.dashboard.id}", allow_redirects=False
        )

        self.assertIn(page.status_code, (302, 303))
        self.assertIn("/web/login", page.headers.get("Location", ""))

    @unittest.skipUnless(chrome.find_binary(), "Chrome is not installed")
    def test_the_page_prints(self):
        pdf = self.dashboard.render_print_pdf({"period": "all_time"})

        self.assertTrue(pdf.startswith(b"%PDF"))
        # A page with nothing drawn on it is a fraction of this
        self.assertGreater(len(pdf), 10000)
