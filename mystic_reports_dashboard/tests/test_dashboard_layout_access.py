from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase

from ..models.mystic_dashboard_layout import LAYOUT_COLUMNS


class TestDashboardLayoutAccess(TransactionCase):
    """Layouts, items and widgets are changed by whoever may edit the
    dashboard: an administrator, or a manager named its editor."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        viewer_group = cls.env.ref(
            "mystic_reports_dashboard.group_mystic_dashboard_viewer"
        )
        manager_group = cls.env.ref(
            "mystic_reports_dashboard.group_mystic_dashboard_manager"
        )
        admin_group = cls.env.ref(
            "mystic_reports_dashboard.group_mystic_dashboard_admin"
        )
        cls.reader, cls.manager, cls.other_manager, cls.admin = cls.env[
            "res.users"
        ].create(
            [
                {
                    "name": "Reader",
                    "login": "layout_reader",
                    "groups_id": [(6, 0, [viewer_group.id])],
                },
                {
                    "name": "Manager, editor of the dashboard",
                    "login": "layout_manager",
                    "groups_id": [(6, 0, [manager_group.id])],
                },
                {
                    "name": "Manager of other dashboards",
                    "login": "layout_other_manager",
                    "groups_id": [(6, 0, [manager_group.id])],
                },
                {
                    "name": "Administrator",
                    "login": "layout_admin",
                    "groups_id": [(6, 0, [admin_group.id])],
                },
            ]
        )
        cls.dashboard = cls.env["mystic.dashboard"].create(
            {
                "name": "Shared",
                "visibility": "public",
                "editor_user_ids": [(6, 0, [cls.manager.id])],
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
        """Nor can a manager who is neither its owner nor its editor."""
        for user in (self.reader, self.other_manager):
            dashboard = self.dashboard.with_user(user)
            self.assertTrue(dashboard.name, "the dashboard is readable")
            self.assertFalse(dashboard.can_edit_layout)

            with self.assertRaises(AccessError):
                dashboard.ensure_layout("screen")

    def test_a_reader_cannot_change_an_existing_layout(self):
        data = self.dashboard.with_user(self.manager).ensure_layout("screen")
        layout = self.env["mystic.dashboard.layout"].browse(data["id"])
        layout.with_user(self.manager).place_item(self.item.id)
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
        dashboard = self.dashboard.with_user(self.manager)
        data = dashboard.ensure_layout("screen")
        layout = self.env["mystic.dashboard.layout"].browse(data["id"])

        layout.with_user(self.manager).place_item(self.item.id, {"x": 2, "y": 1})
        self.assertEqual(layout.placement_ids.x, 2)

        layout.with_user(self.manager).clear_placements()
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

    def test_an_administrator_edits_any_layout(self):
        """Administrators may edit every dashboard, so its layout too."""
        dashboard = self.dashboard.with_user(self.admin)
        self.assertTrue(dashboard.can_edit)
        data = dashboard.ensure_layout("screen")
        layout = self.env["mystic.dashboard.layout"].browse(data["id"])

        layout.with_user(self.admin).place_item(self.item.id)

        self.assertEqual(len(layout.placement_ids), 1)

    def test_items_follow_the_dashboard(self):
        for user in (self.reader, self.other_manager):
            with self.assertRaises(AccessError):
                self.item.with_user(user).write({"size": "4"})
            with self.assertRaises(AccessError):
                self.item.with_user(user).unlink()
            with self.assertRaises(AccessError):
                self.env["mystic.dashboard.item"].with_user(user).create(
                    {
                        "dashboard_id": self.dashboard.id,
                        "item_model": "mystic.dashboard.widget",
                        "item_id": self.widget.id,
                    }
                )

        self.item.with_user(self.manager).write({"size": "4"})
        self.assertEqual(self.item.size, "4")

    def test_a_widget_is_edited_with_the_dashboard_it_is_on(self):
        for user in (self.reader, self.other_manager):
            with self.assertRaises(AccessError):
                self.widget.with_user(user).write({"name": "Mine now"})
        with self.assertRaises(AccessError):
            self.env["mystic.dashboard.static.widget"].with_user(self.reader).create(
                {"name": "Orphan", "static_type": "text", "text_content": "<p/>"}
            )

        self.widget.with_user(self.manager).write({"name": "Partners by country"})
        self.assertEqual(self.widget.name, "Partners by country")

    def test_a_widget_is_not_taken_over_by_linking_it_to_another_dashboard(self):
        """An item on an editable dashboard would make the widget its editor's."""
        mine = (
            self.env["mystic.dashboard"]
            .with_user(self.other_manager)
            .create({"name": "Mine", "visibility": "private"})
        )
        Item = self.env["mystic.dashboard.item"].with_user(self.other_manager)
        link = {
            "dashboard_id": mine.id,
            "item_model": "mystic.dashboard.widget",
            "item_id": self.widget.id,
        }

        with self.assertRaises(AccessError):
            Item.create(link)
        copy = self.widget.with_user(self.other_manager).copy()
        own = Item.create({**link, "item_id": copy.id})
        with self.assertRaises(AccessError):
            own.write({"item_id": self.widget.id})
        with self.assertRaises(AccessError):
            self.widget.with_user(self.other_manager).write({"name": "Taken"})

    def test_a_widget_is_copied_to_another_dashboard_and_shows_there(self):
        """It lands on the arranged screen layout; a dashboard still shown in
        its flow gets no layout for it."""
        Dashboard = self.env["mystic.dashboard"].with_user(self.other_manager)
        arranged, flowing = Dashboard.create(
            [
                {"name": "Arranged", "visibility": "private"},
                {"name": "Flowing", "visibility": "private"},
            ]
        )
        arranged.ensure_layout("screen")
        arranged.ensure_layout("print")
        item = self.item.with_user(self.other_manager)

        copied = item.clone_widget(arranged.id)
        flowed = item.clone_widget(flowing.id, name="Partners, mine")

        self.assertEqual(copied.dashboard_id, arranged)
        self.assertNotEqual(copied.item_ref, self.widget)
        self.assertEqual(
            copied.item_ref.name, "Partners", "a copy elsewhere keeps the name"
        )
        self.assertEqual(
            copied.placement_ids.layout_id.mapped("kind"),
            ["screen"],
            "on paper it waits in the palette",
        )
        self.assertEqual(flowed.item_ref.name, "Partners, mine")
        self.assertFalse(flowing.layout_ids)
        self.assertEqual(self.dashboard.item_ids, self.item, "the source is unchanged")

    def test_a_widget_is_copied_only_to_a_dashboard_one_may_edit(self):
        """Seeing a dashboard is not editing it."""
        theirs = self.env["mystic.dashboard"].create(
            {"name": "Theirs", "visibility": "public"}
        )
        with self.assertRaises(AccessError):
            self.item.with_user(self.other_manager).clone_widget(theirs.id)
        self.assertFalse(theirs.item_ids)

    def test_a_system_widget_s_copy_on_another_dashboard_is_its_copier_s(self):
        """A shipped chart is taken onto a dashboard of one's own and changed
        there."""
        self.dashboard.sudo().system = True
        self.widget.sudo().system = True
        mine = (
            self.env["mystic.dashboard"]
            .with_user(self.other_manager)
            .create({"name": "Mine", "visibility": "private"})
        )

        copy = self.item.with_user(self.other_manager).clone_widget(mine.id).item_ref

        self.assertFalse(copy.system)
        copy.with_user(self.other_manager).write({"name": "Partners, tuned"})
        self.assertEqual(copy.name, "Partners, tuned")

    def test_a_widget_on_no_dashboard_answers_to_its_creator_or_an_administrator(
        self,
    ):
        orphan = (
            self.env["mystic.dashboard.static.widget"]
            .with_user(self.manager)
            .create({"name": "Orphan", "static_type": "text", "text_content": "<p/>"})
        )
        with self.assertRaises(AccessError):
            orphan.with_user(self.other_manager).write({"name": "Taken"})

        orphan.write({"name": "Still mine"})
        orphan.with_user(self.admin).write({"name": "Managed"})
        self.assertEqual(orphan.name, "Managed")

    def test_removing_an_item_deletes_its_widget(self):
        """The widget goes with the item, although the manager did not create it."""
        widget = self.widget
        self.item.with_user(self.manager).unlink()

        self.assertFalse(widget.exists())

    def test_who_may_arrange_the_dashboard_chooses_the_layout_it_opens_on(self):
        """An arrangement, so a system dashboard's administrator chooses it
        too."""
        self.dashboard.ensure_layout("print")
        with self.assertRaises(AccessError):
            self.dashboard.with_user(self.reader).set_opening_layout("print")

        self.dashboard.sudo().system = True
        self.dashboard.with_user(self.admin).set_opening_layout("print")
        self.assertEqual(self.dashboard.get_view_data()["layout"]["kind"], "print")

    def test_an_administrator_lays_out_a_system_dashboard_but_cannot_change_it(
        self,
    ):
        """A system dashboard's content comes from code; its arrangement is
        the deployment's, so an administrator's, not an editor's."""
        self.dashboard.sudo().system = True
        dashboard = self.dashboard.with_user(self.admin)
        self.assertFalse(dashboard.can_edit)
        self.assertTrue(dashboard.can_edit_layout)
        self.assertFalse(self.dashboard.with_user(self.manager).can_edit_layout)

        data = dashboard.ensure_layout("screen")
        layout = self.env["mystic.dashboard.layout"].browse(data["id"])
        layout.with_user(self.admin).clear_placements()
        layout.with_user(self.admin).place_item(self.item.id, {"x": 2, "y": 1})
        self.assertEqual(layout.placement_ids.x, 2)

        with self.assertRaises(AccessError):
            layout.with_user(self.manager).clear_placements()
        with self.assertRaises(UserError):
            self.item.with_user(self.admin).unlink()
