# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.exceptions import AccessError, UserError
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
        manager_group = cls.env.ref(
            "mystic_reports_dashboard.group_mystic_dashboard_manager"
        )
        cls.reader, cls.editor, cls.manager = cls.env["res.users"].create(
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
                {
                    "name": "Manager",
                    "login": "layout_manager",
                    "groups_id": [(6, 0, [manager_group.id])],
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
        cls.widget = widget = cls.env["mystic.dashboard.widget"].create(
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
            layout.with_user(self.reader).clear_placements()

    def test_an_editor_lays_out_the_dashboard(self):
        dashboard = self.dashboard.with_user(self.editor)
        data = dashboard.ensure_layout("screen")
        layout = self.env["mystic.dashboard.layout"].browse(data["id"])

        layout.with_user(self.editor).place_item(self.item.id, {"x": 2, "y": 1})
        self.assertEqual(layout.placement_ids.x, 2)

        layout.with_user(self.editor).clear_placements()
        self.assertFalse(layout.placement_ids)

    def test_a_placement_wider_than_the_grid_is_clamped(self):
        """A width past the grid has no free spot, so it must not be searched for."""
        data = self.dashboard.ensure_layout("screen")
        layout = self.env["mystic.dashboard.layout"].browse(data["id"])

        layout.place_item(self.item.id, {"w": LAYOUT_COLUMNS + 1, "h": -2})

        self.assertEqual(
            (layout.placement_ids.x, layout.placement_ids.w, layout.placement_ids.h),
            (0, LAYOUT_COLUMNS, 1),
        )

    def test_place_all_fills_the_free_spots_in_order(self):
        """Items already on the grid stay put; the rest go where there is room."""
        self.item.sequence = 10
        second = self.item.copy({"sequence": 20})
        third = self.item.copy({"sequence": 30})
        data = self.dashboard.ensure_layout("screen")
        layout = self.env["mystic.dashboard.layout"].browse(data["id"])
        layout.clear_placements()
        layout.place_item(second.id, {"x": 0, "y": 0, "w": 6, "h": 4})

        layout.place_all_items()

        by_item = {p.item_id: (p.x, p.y) for p in layout.placement_ids}
        self.assertEqual(by_item[second], (0, 0), "a placed item is not moved")
        self.assertEqual(by_item[self.item], (6, 0), "the first free spot is beside it")
        self.assertEqual(by_item[third], (0, 4), "the next one goes to the next row")

    def test_a_manager_edits_any_layout(self):
        """Managers may edit every dashboard, so its layout too."""
        dashboard = self.dashboard.with_user(self.manager)
        self.assertTrue(dashboard.can_edit)
        data = dashboard.ensure_layout("screen")
        layout = self.env["mystic.dashboard.layout"].browse(data["id"])

        layout.with_user(self.manager).place_item(self.item.id)

        self.assertEqual(len(layout.placement_ids), 1)

    def test_items_follow_the_dashboard(self):
        """Items are changed by whoever may edit the dashboard, and nobody else."""
        with self.assertRaises(AccessError):
            self.item.with_user(self.reader).write({"size": "4"})
        with self.assertRaises(AccessError):
            self.item.with_user(self.reader).unlink()
        with self.assertRaises(AccessError):
            self.env["mystic.dashboard.item"].with_user(self.reader).create(
                {
                    "dashboard_id": self.dashboard.id,
                    "item_model": "mystic.dashboard.widget",
                    "item_id": self.widget.id,
                }
            )

        self.item.with_user(self.editor).write({"size": "4"})
        self.assertEqual(self.item.size, "4")

    def test_a_widget_is_edited_with_the_dashboard_it_is_on(self):
        with self.assertRaises(AccessError):
            self.widget.with_user(self.reader).write({"name": "Mine now"})

        self.widget.with_user(self.editor).write({"name": "Partners by country"})
        self.assertEqual(self.widget.name, "Partners by country")

    def test_a_widget_on_no_dashboard_answers_to_its_creator(self):
        orphan = (
            self.env["mystic.dashboard.static.widget"]
            .with_user(self.editor)
            .create({"name": "Orphan", "static_type": "text", "text_content": "<p/>"})
        )
        with self.assertRaises(AccessError):
            orphan.with_user(self.reader).write({"name": "Taken"})

        orphan.write({"name": "Still mine"})
        orphan.with_user(self.manager).write({"name": "Managed"})
        self.assertEqual(orphan.name, "Managed")

    def test_removing_an_item_deletes_its_widget_for_an_editor(self):
        """The widget goes with the item, although the editor did not create it."""
        widget = self.widget
        self.item.with_user(self.editor).unlink()

        self.assertFalse(widget.exists())

    def test_a_manager_lays_out_a_system_dashboard_but_cannot_change_it(self):
        """A system dashboard's content comes from code; its arrangement is local."""
        self.dashboard.sudo().system = True
        dashboard = self.dashboard.with_user(self.manager)
        self.assertFalse(dashboard.can_edit)
        self.assertTrue(dashboard.can_edit_layout)
        self.assertFalse(self.dashboard.with_user(self.editor).can_edit_layout)

        data = dashboard.ensure_layout("screen")
        layout = self.env["mystic.dashboard.layout"].browse(data["id"])
        layout.with_user(self.manager).clear_placements()
        layout.with_user(self.manager).place_item(self.item.id, {"x": 2, "y": 1})
        self.assertEqual(layout.placement_ids.x, 2)

        with self.assertRaises(AccessError):
            layout.with_user(self.editor).clear_placements()
        with self.assertRaises(UserError):
            self.item.with_user(self.manager).unlink()
