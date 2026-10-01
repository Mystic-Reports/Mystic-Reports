# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.tests.common import TransactionCase


class TestDashboardPrintLayout(TransactionCase):
    """A print layout measures in pages, and starts from the screen one."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dashboard = cls.env["mystic.dashboard"].create({"name": "Printable"})
        partner_model = cls.env["ir.model"].search([("model", "=", "res.partner")])
        field_name = cls.env["ir.model.fields"].search(
            [("model_id", "=", partner_model.id), ("name", "=", "name")]
        )
        widget = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Partners",
                "widget_type": "table",
                "table_mode": "simple",
                "model_id": partner_model.id,
                "model_name": "res.partner",
                "table_field_ids": [(0, 0, {"field_id": field_name.id, "sequence": 10})],
            }
        )
        cls.item = cls.env["mystic.dashboard.item"].create(
            {
                "dashboard_id": cls.dashboard.id,
                "item_model": "mystic.dashboard.widget",
                "item_id": widget.id,
                "size": "2",
            }
        )

    def test_rows_per_page_follows_the_paper(self):
        layout = self.env["mystic.dashboard.layout"].create(
            {"dashboard_id": self.dashboard.id, "kind": "print"}
        )
        # A4 portrait: 297mm less 2x12mm of margin, at 13mm a row
        self.assertEqual(layout.rows_per_page, 21)

        # Landscape turns the page: 210mm less the same margins
        layout.orientation = "landscape"
        self.assertEqual(layout.rows_per_page, 14)

        layout.orientation = "portrait"
        layout.paper = "a3"
        self.assertEqual(layout.rows_per_page, 30)

    def test_print_layout_starts_from_the_screen_one(self):
        screen = self.env["mystic.dashboard.layout"].create(
            {"dashboard_id": self.dashboard.id, "kind": "screen"}
        )
        self.env["mystic.dashboard.layout.placement"].create(
            {
                "layout_id": screen.id,
                "item_id": self.item.id,
                "x": 3,
                "y": 2,
                "w": 6,
                "h": 5,
            }
        )

        data = self.dashboard.ensure_layout("print")

        self.assertEqual(data["kind"], "print")
        self.assertEqual(
            [(p["x"], p["y"], p["w"], p["h"]) for p in data["placements"]],
            [(3, 2, 6, 5)],
            "the print layout should open on the screen arrangement",
        )
        # The two layouts are separate from here on
        self.dashboard.get_layout("print").placement_ids.x = 0
        self.assertEqual(screen.placement_ids.x, 3)

    def test_print_layout_takes_the_dashboard_orientation(self):
        self.dashboard.print_orientation = "landscape"
        data = self.dashboard.ensure_layout("print")
        self.assertEqual(data["page"]["orientation"], "landscape")

    def test_screen_layout_has_no_page(self):
        data = self.dashboard.ensure_layout("screen")
        self.assertIsNone(data["page"])
        self.assertIsNone(self.dashboard.print_page_setup())
