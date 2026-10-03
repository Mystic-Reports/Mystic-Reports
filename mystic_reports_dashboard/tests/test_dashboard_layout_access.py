# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase

from ..models.mystic_dashboard_layout import LAYOUT_COLUMNS


class TestDashboardLayoutAccess(TransactionCase):
    """Layouts are changed by whoever may edit the dashboard, and nobody else."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        viewer_group = cls.env.ref(
            "mystic_reports_dashboard.group_mystic_dashboard_viewer"
        )
        cls.reader, cls.editor = cls.env["res.users"].create(
            [
                {
                    "name": "Reader",
                    "login": "layout_reader",
                    "groups_id": [(6, 0, [viewer_group.id])],
                },
                {
                    "name": "Editor",
                    "login": "layout_editor",
                    "groups_id": [(6, 0, [viewer_group.id])],
                },
            ]
        )
        cls.dashboard = cls.env["mystic.dashboard"].create(
            {
                "name": "Shared",
                "visibility": "public",
                "editor_user_ids": [(6, 0, [cls.editor.id])],
            }
        )
        partner_model = cls.env["ir.model"].search([("model", "=", "res.partner")])
        field_country = cls.env["ir.model.fields"].search(
            [("model_id", "=", partner_model.id), ("name", "=", "country_id")]
        )
        widget = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Partners",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": partner_model.id,
                "model_name": "res.partner",
                "x_axis_field_id": field_country.id,
                "y_axis_aggregation": "count",
            }
        )
        cls.item = cls.env["mystic.dashboard.item"].create(
            {
                "dashboard_id": cls.dashboard.id,
                "item_model": "mystic.dashboard.widget",
                "item_id": widget.id,
            }
        )

    def test_a_reader_cannot_lay_out_the_dashboard(self):
        dashboard = self.dashboard.with_user(self.reader)
        self.assertTrue(dashboard.name, "the reader can read the dashboard")

        with self.assertRaises(AccessError):
            dashboard.ensure_layout("screen")

    def test_a_reader_cannot_change_an_existing_layout(self):
        data = self.dashboard.with_user(self.editor).ensure_layout("screen")
        layout = self.env["mystic.dashboard.layout"].browse(data["id"])
        layout.with_user(self.editor).place_item(self.item.id)
        placement = layout.placement_ids

        with self.assertRaises(AccessError):
            layout.with_user(self.reader).write({"orientation": "landscape"})
        with self.assertRaises(AccessError):
            layout.with_user(self.reader).save_placements(
                [{"id": placement.id, "x": 3}]
            )
        with self.assertRaises(AccessError):
            placement.with_user(self.reader).unlink()
        with self.assertRaises(AccessError):
            self.dashboard.with_user(self.reader).drop_layout("screen")

    def test_an_editor_lays_out_the_dashboard(self):
        dashboard = self.dashboard.with_user(self.editor)
        data = dashboard.ensure_layout("screen")
        layout = self.env["mystic.dashboard.layout"].browse(data["id"])

        layout.with_user(self.editor).place_item(self.item.id, {"x": 2, "y": 1})
        self.assertEqual(layout.placement_ids.x, 2)

        dashboard.drop_layout("screen")
        self.assertFalse(dashboard.get_layout("screen"))

    def test_a_placement_wider_than_the_grid_is_clamped(self):
        """A width past the grid has no free spot, so it must not be searched for."""
        data = self.dashboard.ensure_layout("screen")
        layout = self.env["mystic.dashboard.layout"].browse(data["id"])

        layout.place_item(self.item.id, {"w": LAYOUT_COLUMNS + 1, "h": -2})

        self.assertEqual(
            (layout.placement_ids.x, layout.placement_ids.w, layout.placement_ids.h),
            (0, LAYOUT_COLUMNS, 1),
        )
