from odoo.tests.common import TransactionCase


class TestDashboardPrintLayout(TransactionCase):
    """A print layout measures in pages, starts from the screen one, and may
    be the one the dashboard opens on."""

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
                "table_field_ids": [
                    (0, 0, {"field_id": field_name.id, "sequence": 10})
                ],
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
        self.dashboard._get_layout("print").placement_ids.x = 0
        self.assertEqual(screen.placement_ids.x, 3)

    def test_the_dashboard_opens_on_the_layout_put_first(self):
        """On its screen layout until an editor chooses, and so does its copy,
        which creates its print layout first."""
        self.dashboard.ensure_layout("print")
        copy = self.dashboard.copy()
        for dashboard in (self.dashboard, copy):
            data = dashboard.get_view_data()
            self.assertEqual(data["layout"]["kind"], "screen")
            self.assertEqual(data["dashboard"]["opening_layout"], "screen")

        self.dashboard.set_opening_layout("print")
        data = self.dashboard.get_view_data()
        self.assertEqual(data["layout"]["kind"], "print")
        self.assertEqual(data["dashboard"]["opening_layout"], "print")
        # The layout asked for is the one sent, as a refresh asks for it
        self.assertEqual(
            self.dashboard.get_view_data("screen")["layout"]["kind"], "screen"
        )
        self.assertEqual(
            self.dashboard.copy().get_view_data()["layout"]["kind"], "print"
        )

        self.dashboard.set_opening_layout("screen")
        self.assertEqual(self.dashboard.get_view_data()["layout"]["kind"], "screen")

    def test_screen_layout_has_no_page(self):
        data = self.dashboard.ensure_layout("screen")
        self.assertIsNone(data["page"])
