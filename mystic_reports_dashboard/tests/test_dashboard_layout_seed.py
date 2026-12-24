from odoo.tests.common import TransactionCase
from odoo.tools import SQL


class TestDashboardLayoutSeed(TransactionCase):
    """A dashboard shows its flow until its layout is edited, and the first
    layout starts from that flow."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        viewer_group = cls.env.ref(
            "mystic_reports_dashboard.group_mystic_dashboard_viewer"
        )
        cls.viewer = cls.env["res.users"].create(
            {
                "name": "Viewer",
                "login": "seed_viewer",
                "groups_id": [(6, 0, [viewer_group.id])],
            }
        )
        cls.dashboard = cls.env["mystic.dashboard"].create(
            {"name": "Flowing", "visibility": "public"}
        )
        partner_model = cls.env["ir.model"]._get("res.partner")
        field_name = cls.env["ir.model.fields"]._get("res.partner", "name")
        field_country = cls.env["ir.model.fields"]._get("res.partner", "country_id")
        chart = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Chart",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": partner_model.id,
                "model_name": "res.partner",
                "x_axis_field_id": field_country.id,
                "y_axis_aggregation": "count",
            }
        )
        table = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Table",
                "widget_type": "table",
                "table_mode": "simple",
                "model_id": partner_model.id,
                "model_name": "res.partner",
                "table_field_ids": [(0, 0, {"field_id": field_name.id})],
            }
        )
        text = cls.env["mystic.dashboard.static.widget"].create(
            {"name": "Text", "static_type": "text", "text_content": "<p>Hi</p>"}
        )
        cls.items = cls.env["mystic.dashboard.item"].create(
            [
                {
                    "dashboard_id": cls.dashboard.id,
                    "sequence": sequence,
                    "item_model": widget._name,
                    "item_id": widget.id,
                    "size": size,
                }
                for sequence, widget, size in [
                    (10, chart, "2"),
                    (20, table, "2"),
                    (30, text, "4"),
                ]
            ]
        )

    def placements(self, dashboard):
        return [
            (p.item_id, p.x, p.y, p.w, p.h)
            for p in dashboard._get_layout("screen").placement_ids.sorted(
                lambda p: (p.y, p.x)
            )
        ]

    def test_the_first_screen_layout_is_the_flow(self):
        """Left to right, wrapping at the edge, a row as tall as its tallest."""
        self.dashboard.ensure_layout("screen")

        chart, table, text = self.items
        self.assertEqual(
            self.placements(self.dashboard),
            [(chart, 0, 0, 6, 8), (table, 6, 0, 6, 6), (text, 0, 8, 12, 2)],
        )

    def test_the_flow_is_shown_without_storing_a_layout(self):
        """A viewer may load it, and a widget added later is in it at once."""
        dashboard = self.dashboard.with_user(self.viewer)
        data = dashboard._flow_layout_data()

        self.assertFalse(data["id"])
        self.assertEqual(
            [(p["x"], p["y"], p["w"], p["h"]) for p in data["placements"]],
            [(0, 0, 6, 8), (6, 0, 6, 6), (0, 8, 12, 2)],
        )
        self.assertFalse(self.dashboard.layout_ids)

        self.items[2].copy({"sequence": 40})
        data = dashboard._flow_layout_data()
        self.assertEqual(data["placements"][-1]["y"], 10)

    def test_a_copy_keeps_the_arrangement(self):
        self.dashboard.ensure_layout("screen")
        self.dashboard._get_layout("screen").placement_ids.filtered(
            lambda p: p.item_id == self.items[0]
        ).write({"x": 3, "w": 3})
        self.dashboard.ensure_layout("print")

        copy = self.dashboard.copy()

        self.assertEqual(sorted(copy.layout_ids.mapped("kind")), ["print", "screen"])
        self.assertEqual(
            [(x, y, w, h) for _, x, y, w, h in self.placements(copy)],
            [(3, 0, 3, 8), (6, 0, 6, 6), (0, 8, 12, 2)],
        )
        self.assertEqual(
            copy._get_layout("screen").placement_ids.item_id.dashboard_id, copy
        )

    def test_a_box_fitting_its_content_is_saved_read_back_and_copied(self):
        """Saved through save_placements, read back, and kept by a copy."""
        table = self.items[1]
        data = self.dashboard.ensure_layout("screen")
        layout = self.dashboard._get_layout("screen")
        placement = next(p for p in data["placements"] if p["item_id"] == table.id)

        layout.save_placements([{"id": placement["id"], "fit_content": True}])

        self.assertEqual(
            [
                p["item_id"]
                for p in layout._get_layout_data()["placements"]
                if p["fit_content"]
            ],
            [table.id],
        )
        copy = self.dashboard.copy()
        self.assertEqual(
            copy._get_layout("screen")
            .placement_ids.filtered("fit_content")
            .item_id.mapped("item_name"),
            ["Table"],
        )

    def test_a_copy_leaves_out_a_placement_whose_widget_is_gone(self):
        """A dangling item is not copied; its placement must not be either."""
        self.dashboard.ensure_layout("screen")
        # Deleting a widget deletes its items: only the database leaves one
        widget = self.env[self.items[1].item_model].browse(self.items[1].item_id)
        self.env.cr.execute(
            SQL(
                "DELETE FROM %s WHERE id = %s", SQL.identifier(widget._table), widget.id
            )
        )
        self.env.invalidate_all()

        copy = self.dashboard.copy()

        self.assertEqual(len(copy._get_layout("screen").placement_ids), 2)
        self.assertEqual(
            copy._get_layout("screen").placement_ids.item_id.dashboard_id, copy
        )

    def test_the_sketch_draws_the_layout_by_widget_kind(self):
        """Virtual or stored, the card's outline follows the layout."""
        sketch = self.dashboard.layout_sketch
        self.assertEqual(
            [(p["x"], p["y"], p["w"], p["h"], p["kind"]) for p in sketch["placements"]],
            [(0, 0, 6, 8, "bar"), (6, 0, 6, 6, "table"), (0, 8, 12, 2, "text")],
        )

        self.dashboard.ensure_layout("screen")
        self.dashboard._get_layout("screen").placement_ids.filtered(
            lambda p: p.item_id == self.items[1]
        ).unlink()

        self.assertEqual(
            [p["kind"] for p in self.dashboard.layout_sketch["placements"]],
            ["bar", "text"],
        )

    def test_the_sketch_draws_the_layout_the_dashboard_opens_on(self):
        self.dashboard.ensure_layout("print")
        self.dashboard._get_layout("print").placement_ids.filtered(
            lambda p: p.item_id == self.items[1]
        ).unlink()
        self.assertEqual(
            [p["kind"] for p in self.dashboard.layout_sketch["placements"]],
            ["bar", "table", "text"],
        )

        self.dashboard.set_opening_layout("print")
        self.assertEqual(
            [p["kind"] for p in self.dashboard.layout_sketch["placements"]],
            ["bar", "text"],
        )

    def test_opening_a_dashboard_uses_the_action_record_and_its_path(self):
        """A dict action has no path; the record's gives the URL its name."""
        action = self.dashboard.action_view_dashboard()

        self.assertEqual(action["path"], "mystic-dashboard")
        self.assertEqual(action["context"]["active_id"], self.dashboard.id)

        self.assertEqual(
            self.dashboard.action_edit_layout()["params"], {"layout_mode": True}
        )
