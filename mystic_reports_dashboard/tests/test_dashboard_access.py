from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDashboardAccess(TransactionCase):
    """Who sees a dashboard follows its visibility. Who changes it: an
    administrator, or a manager who owns it or is named an editor of it."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.group_test = cls.env["res.groups"].create({"name": "Test Group"})
        group = {
            level: cls.env.ref(
                f"mystic_reports_dashboard.group_mystic_dashboard_{level}"
            )
            for level in ("viewer", "manager", "admin")
        }
        (
            cls.owner,
            cls.other_manager,
            cls.editor,
            cls.admin,
            cls.viewer,
            cls.group_member,
            cls.other,
        ) = cls.env["res.users"].create(
            [
                {
                    "name": "Owner",
                    "login": "owner",
                    "groups_id": [(6, 0, [group["manager"].id])],
                },
                {
                    "name": "Other Manager",
                    "login": "other_manager",
                    "groups_id": [(6, 0, [group["manager"].id])],
                },
                {
                    "name": "Editor",
                    "login": "editor",
                    "groups_id": [(6, 0, [group["manager"].id])],
                },
                {
                    "name": "Admin",
                    "login": "dashboard_admin",
                    "groups_id": [(6, 0, [group["admin"].id])],
                },
                {
                    "name": "Viewer",
                    "login": "viewer",
                    "groups_id": [(6, 0, [group["viewer"].id])],
                },
                {
                    "name": "Group Member",
                    "login": "group_member",
                    "groups_id": [(6, 0, [group["viewer"].id, cls.group_test.id])],
                },
                {
                    "name": "Other",
                    "login": "other",
                    "groups_id": [(6, 0, [group["viewer"].id])],
                },
            ]
        )

    def _dashboard(self, **vals):
        return (
            self.env["mystic.dashboard"]
            .with_user(self.owner)
            .create({"name": "Dashboard", **vals})
        )

    def _sees(self, user, dashboard):
        return bool(
            self.env["mystic.dashboard"]
            .with_user(user)
            .search([("id", "=", dashboard.id)])
        )

    def test_a_private_dashboard_is_the_owner_s_and_the_named_viewers(self):
        dashboard = self._dashboard(
            visibility="private", viewer_user_ids=[(6, 0, [self.viewer.id])]
        )

        self.assertTrue(self._sees(self.viewer, dashboard))
        self.assertFalse(self._sees(self.other, dashboard))
        self.assertFalse(self._sees(self.other_manager, dashboard))
        self.assertTrue(self._sees(self.admin, dashboard), "administrators see all")

    def test_a_shared_dashboard_is_seen_by_its_viewer_users_and_groups(self):
        dashboard = self._dashboard(
            visibility="shared",
            viewer_user_ids=[(6, 0, [self.viewer.id])],
            viewer_group_ids=[(6, 0, [self.group_test.id])],
        )

        self.assertTrue(self._sees(self.viewer, dashboard))
        self.assertTrue(self._sees(self.group_member, dashboard))
        self.assertFalse(self._sees(self.other, dashboard))

    def test_a_public_dashboard_is_seen_by_every_viewer(self):
        dashboard = self._dashboard(visibility="public")

        for user in (self.viewer, self.group_member, self.other, self.other_manager):
            self.assertTrue(self._sees(user, dashboard), user.name)

    def test_viewers_only_look(self):
        """Seeing a dashboard gives no right to change it, make one, or arrange one."""
        dashboard = self._dashboard(visibility="public")
        viewed = dashboard.with_user(self.viewer)
        self.assertFalse(viewed.can_edit)
        self.assertFalse(viewed.can_edit_layout)

        with self.assertRaises(AccessError):
            viewed.write({"name": "Should Fail"})
        with self.assertRaises(AccessError):
            viewed.unlink()
        with self.assertRaises(AccessError):
            self.env["mystic.dashboard"].with_user(self.viewer).create(
                {"name": "Mine", "visibility": "private"}
            )
        with self.assertRaises(AccessError):
            viewed.ensure_layout("screen")

    def test_a_manager_edits_their_own_dashboards_and_no_others(self):
        dashboard = self._dashboard(visibility="public")
        self.assertTrue(dashboard.with_user(self.owner).can_edit)
        self.assertTrue(dashboard.with_user(self.owner).can_edit_layout)
        dashboard.with_user(self.owner).write({"name": "Renamed by its owner"})

        other = dashboard.with_user(self.other_manager)
        self.assertFalse(other.can_edit)
        self.assertFalse(other.can_edit_layout)
        with self.assertRaises(AccessError):
            other.write({"name": "Should Fail"})
        with self.assertRaises(AccessError):
            other.ensure_layout("screen")

    def test_a_named_editor_edits_it_as_the_owner_does(self):
        """
        Named as a user, or through a group — if they are a manager. A
        private dashboard admits named users only, so this one is shared.
        """
        dashboard = self._dashboard(
            visibility="shared",
            editor_user_ids=[(6, 0, [self.editor.id])],
            editor_group_ids=[(6, 0, [self.group_test.id])],
        )

        self.assertTrue(self._sees(self.editor, dashboard))
        self.assertTrue(dashboard.with_user(self.editor).can_edit)
        dashboard.with_user(self.editor).write({"name": "Edited"})
        self.assertEqual(dashboard.name, "Edited")

        self.other_manager.groups_id = [(4, self.group_test.id)]
        self.assertTrue(dashboard.with_user(self.other_manager).can_edit)
        dashboard.with_user(self.other_manager).write({"name": "Edited by the group"})

        # A viewer in the group sees it and nothing more
        member = dashboard.with_user(self.group_member)
        self.assertTrue(self._sees(self.group_member, dashboard))
        self.assertFalse(member.can_edit)
        with self.assertRaises(AccessError):
            member.write({"name": "Should Fail"})

    def test_an_administrator_edits_every_dashboard(self):
        dashboard = self._dashboard(visibility="private")

        dashboard.with_user(self.admin).write({"name": "Admin Edited"})

        self.assertEqual(dashboard.name, "Admin Edited")
        self.assertTrue(dashboard.with_user(self.admin).can_edit)
        self.assertTrue(dashboard.with_user(self.admin).can_edit_layout)

    def test_a_system_dashboard_is_neither_changed_nor_deleted(self):
        """Not even by an administrator: its content comes from code."""
        dashboard = self._dashboard(visibility="public")
        dashboard.sudo().system = True

        with self.assertRaises(UserError):
            dashboard.with_user(self.admin).write({"name": "Should Fail"})
        with self.assertRaises(UserError):
            dashboard.with_user(self.admin).unlink()
        dashboard.with_user(self.admin).write({"sequence": 5})
        self.assertEqual(dashboard.sequence, 5)

    def test_a_system_widget_is_neither_changed_nor_deleted(self):
        """Not even by an administrator: its content comes from code."""
        chart = self.env["mystic.dashboard.widget"].create(
            {
                "name": "Shipped chart",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": self.env["ir.model"]._get("res.partner").id,
                "x_axis_field_id": self.env["ir.model.fields"]
                ._get("res.partner", "country_id")
                .id,
                "y_axis_aggregation": "count",
                "system": True,
            }
        )
        heading = self.env["mystic.dashboard.static.widget"].create(
            {
                "name": "Shipped heading",
                "static_type": "text",
                "text_content": "<p>Heading</p>",
                "system": True,
            }
        )
        for widget in (chart, heading):
            with self.subTest(model=widget._name):
                with self.assertRaises(UserError):
                    widget.with_user(self.admin).write({"name": "Changed"})
                with self.assertRaises(UserError):
                    widget.with_user(self.admin).unlink()

    def test_the_view_is_told_which_widgets_the_user_may_change(self):
        """A widget is changed by whoever may edit its dashboard, unless it
        is a system one."""
        dashboard = self._dashboard(visibility="public")
        self.env["mystic.dashboard.static.widget"].with_context(
            default_dashboard_id=dashboard.id
        ).create(
            [
                {"name": "Theirs", "static_type": "text", "text_content": "<p>A</p>"},
                {
                    "name": "Shipped",
                    "static_type": "text",
                    "text_content": "<p>B</p>",
                    "system": True,
                },
            ]
        )

        def editable(user):
            widgets = dashboard.with_user(user).get_view_data()["widgets"]
            return {widget["name"]: widget["can_edit"] for widget in widgets}

        self.assertEqual(editable(self.owner), {"Theirs": True, "Shipped": False})
        self.assertEqual(editable(self.viewer), {"Theirs": False, "Shipped": False})

    def test_only_module_data_marks_or_deletes_system_records(self):
        """A system record is locked against everyone else: only module data,
        loaded as superuser, marks one, and it deletes the ones it drops."""
        dashboard = self._dashboard(visibility="public").sudo()
        with self.assertRaises(UserError):
            dashboard.with_user(self.admin).write({"system": True})
        with self.assertRaises(UserError):
            self._dashboard(visibility="public", system=True)
        Multi = self.env["mystic.dashboard.multi.widget"]
        with self.assertRaises(UserError):
            Multi.with_user(self.owner).create({"name": "Mine", "system": True})
        multi = Multi.create({"name": "Shipped", "system": True})
        with self.assertRaises(UserError):
            multi.with_user(self.admin).write({"name": "Changed"})
        with self.assertRaises(UserError):
            multi.with_user(self.admin).unlink()

        heading = self.env["mystic.dashboard.static.widget"].create(
            {
                "name": "Shipped heading",
                "static_type": "text",
                "text_content": "<p>Heading</p>",
                "system": True,
            }
        )
        item = self.env["mystic.dashboard.item"].create(
            {
                "dashboard_id": dashboard.id,
                "item_model": heading._name,
                "item_id": heading.id,
            }
        )
        dashboard.system = True
        item.unlink()
        self.assertFalse(heading.exists())
        dashboard.unlink()
        multi.unlink()
        self.assertFalse(dashboard.exists() or multi.exists())

    def test_a_default_marks_no_record_as_system(self):
        """A default from the context sets the flag as well as a value does."""
        for model, vals in (
            ("mystic.dashboard", {"name": "Dashboard"}),
            ("mystic.dashboard.multi.widget", {"name": "Sources"}),
            (
                "mystic.dashboard.static.widget",
                {"name": "Heading", "static_type": "text", "text_content": "<p>H</p>"},
            ),
        ):
            with self.subTest(model=model), self.assertRaises(UserError):
                self.env[model].with_user(self.owner).with_context(
                    default_system=True
                ).create(vals)

    def test_a_shared_dashboard_needs_a_viewer_or_an_editor(self):
        with self.assertRaises(ValidationError):
            self._dashboard(visibility="shared")

        self._dashboard(visibility="shared", editor_user_ids=[(6, 0, [self.editor.id])])

    def test_a_public_dashboard_names_no_viewers(self):
        dashboard = self._dashboard(
            visibility="shared", viewer_user_ids=[(6, 0, [self.viewer.id])]
        )

        dashboard.visibility = "public"
        dashboard._onchange_visibility()

        self.assertFalse(dashboard.viewer_user_ids)
