# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import unittest
from unittest.mock import patch

import odoo.tests
from odoo.tests.common import HttpCase, TransactionCase

from odoo.addons.mystic_chrome_headless.tools import chrome

from ..models.mystic_dashboard import MysticDashboard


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
    """The widget data embedded in the print page."""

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
            "keys must match the loader keys of the widgets' data hooks",
        )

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

    def test_the_page_is_ready_only_once_every_widget_has_its_data(self):
        """A widget the snapshot could not read fetches its own; the flag the
        printer waits for must not be raised before that fetch is back."""
        # Nothing embedded: every widget fetches
        with patch.object(MysticDashboard, "print_snapshot", return_value={}):
            self.browser_js(
                f"/mystic_dashboard/print/{self.dashboard.id}",
                """
                const started = Date.now();
                (function check() {
                    if (!document.body.dataset.printReady) {
                        if (Date.now() - started > 20000) {
                            throw new Error("the page never became ready");
                        }
                        return setTimeout(check, 50);
                    }
                    const loading = document.querySelectorAll(
                        ".o_dashboard_widget_loading"
                    ).length;
                    if (loading) {
                        throw new Error(`ready with ${loading} widget(s) still loading`);
                    }
                    if (!document.querySelector(".o_dashboard_widget_chart canvas")) {
                        throw new Error("the chart is not drawn");
                    }
                    if (!document.querySelector(".o_dashboard_widget_table table")) {
                        throw new Error("the table is not drawn");
                    }
                    console.log("test successful");
                })();
                """,
                login="admin",
            )

    @unittest.skipUnless(chrome.find_binary(), "Chrome is not installed")
    def test_the_page_prints(self):
        pdf = self.dashboard.render_print_pdf({"period": "all_time"})

        self.assertTrue(pdf.startswith(b"%PDF"))
        # A page with nothing drawn on it is a fraction of this
        self.assertGreater(len(pdf), 10000)
