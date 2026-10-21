import unittest
from unittest.mock import patch

import odoo.tests
from odoo import Command
from odoo.tests.common import HttpCase, TransactionCase

from odoo.addons.mystic_chrome_headless.tests.common import run_chrome_without_sandbox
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
        """A text has no data of its own: it comes with the dashboard."""
        on_dashboard = {"default_dashboard_id": self.dashboard.id}
        sources = (
            self.env["mystic.dashboard.multi.widget"]
            .with_context(**on_dashboard)
            .create({"name": "Sources", "chart_type": "bar"})
        )
        self.env["mystic.dashboard.static.widget"].with_context(**on_dashboard).create(
            {"name": "Heading", "static_type": "text", "text_content": "<p>Hi</p>"}
        )

        snapshot = self.dashboard._print_snapshot({"period": "all_time"})

        self.assertEqual(
            sorted(snapshot),
            sorted(
                [
                    f"data_{self.table_item.item_id}",
                    f"data_{self.chart_item.item_id}",
                    f"multi_{sources.id}",
                ]
            ),
            "keys must match the loader keys of the widgets' data hooks",
        )


@odoo.tests.tagged("post_install", "-at_install")
class TestPrintPage(HttpCase, DashboardPrintCase):
    """The page itself, and the document drawn from it."""

    def test_the_preview_page_carries_its_own_data(self):
        self.authenticate("admin", "admin")

        page = self.url_open(f"/mystic_dashboard/print/{self.dashboard.id}").text

        self.assertIn("odoo.__mystic_print__", page)
        self.assertIn("mystic_reports_dashboard.print_assets", page)
        self.assertIn(f'"data_{self.table_item.item_id}"', page)

    def test_a_date_in_a_measure_condition_does_not_break_the_page(self):
        partner = self.env["ir.model"]._get("res.partner")
        country = self.env["ir.model.fields"]._get("res.partner", "country_id")
        pivot = self.env["mystic.dashboard.widget"].create(
            {
                "name": "Partners by country, before today",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": partner.id,
                "model_name": "res.partner",
                "pivot_dimension_ids": [Command.create({"field_id": country.id})],
                "pivot_measure_ids": [
                    Command.create(
                        {
                            "aggregation": "count",
                            "condition": "[('create_date', '<', "
                            "datetime.date.today())]",
                        }
                    )
                ],
            }
        )
        self.env["mystic.dashboard.item"].create(
            {
                "dashboard_id": self.dashboard.id,
                "sequence": 30,
                "item_model": pivot._name,
                "item_id": pivot.id,
            }
        )
        self.authenticate("admin", "admin")

        page = self.url_open(f"/mystic_dashboard/print/{self.dashboard.id}")

        self.assertEqual(page.status_code, 200)
        self.assertIn(f'"data_{pivot.id}"', page.text)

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
        with patch.object(MysticDashboard, "_print_snapshot", return_value={}):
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

    def test_paper_is_set_in_the_font_shipped_with_odoo(self):
        """Its tables are fitted in that font, whatever fonts the server's
        Chrome has, before the page says it is ready."""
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
                const faces = [...document.fonts]
                    .filter((face) => face.family.replaceAll('"', "") === "Mystic Paper")
                    .map((face) => `${face.weight} ${face.status}`)
                    .sort();
                if (faces.join() !== "400 loaded,500 600 loaded,700 loaded") {
                    throw new Error(`the paper's faces: ${faces.join() || "none"}`);
                }
                // Headers and subtotals are semibold: the medium face, not the bold
                const width = (weight) => {
                    const sample = document.createElement("span");
                    sample.textContent = "РАЗОМ 1234567890";
                    // Out of the flow, as wide as its text whatever holds it
                    sample.style.cssText = `position: absolute; font-weight: ${weight}`;
                    document.querySelector(".o_mystic_paper").append(sample);
                    const measured = sample.getBoundingClientRect().width;
                    sample.remove();
                    return measured;
                };
                if (width(600) !== width(500)) {
                    throw new Error(`semibold is ${width(600)}px wide, medium ${width(500)}px`);
                }
                const table = document.querySelector(".mystic-table td");
                const family = getComputedStyle(table).fontFamily;
                if (!family.startsWith('"Mystic Paper"')) {
                    throw new Error(`a table is set in ${family}`);
                }
                console.log("test successful");
            })();
            """,
            login="admin",
        )

    def test_the_page_is_ready_once_a_table_fitting_its_content_has_grown(self):
        """A box measured from its table after the table is set at its paper
        size: the printer must not catch it at its stored height."""
        layout = self.env["mystic.dashboard.layout"].create(
            {"dashboard_id": self.dashboard.id, "kind": "print"}
        )
        self.env["mystic.dashboard.layout.placement"].create(
            [
                {
                    "layout_id": layout.id,
                    "item_id": self.table_item.id,
                    "x": 0,
                    "y": 0,
                    "w": 12,
                    "h": 1,
                    "fit_content": True,
                },
                {
                    "layout_id": layout.id,
                    "item_id": self.chart_item.id,
                    "x": 0,
                    "y": 1,
                    "w": 12,
                    "h": 6,
                },
            ]
        )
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
                const box = document.querySelector(".o_dashboard_placement.o_fit_content");
                const table = box.querySelector(".mystic-table");
                const chart = document.querySelector(
                    ".o_dashboard_placement:has(.o_dashboard_widget_chart)"
                );
                const boxRect = box.getBoundingClientRect();
                if (table.getBoundingClientRect().bottom > boxRect.bottom + 1) {
                    throw new Error("ready with the table running past its box");
                }
                if (chart.getBoundingClientRect().top < boxRect.bottom) {
                    throw new Error("ready with the chart over the table");
                }
                console.log("test successful");
            })();
            """,
            login="admin",
        )

    @unittest.skipUnless(chrome.find_binary(), "Chrome is not installed")
    def test_the_page_prints(self):
        run_chrome_without_sandbox(self)

        pdf = self.dashboard._render_print_pdf({"period": "all_time"})

        self.assertTrue(pdf.startswith(b"%PDF"))
        # A page with nothing drawn on it is a fraction of this
        self.assertGreater(len(pdf), 10000)
