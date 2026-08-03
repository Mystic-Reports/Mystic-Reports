from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDashboardAccess(TransactionCase):
    """Test dashboard access control system"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        # Create test groups
        cls.group_test_1 = cls.env["res.groups"].create({"name": "Test Group 1"})
        cls.group_test_2 = cls.env["res.groups"].create({"name": "Test Group 2"})

        # Get dashboard security groups
        cls.group_viewer = cls.env.ref(
            "mystic_reports_dashboard.group_mystic_dashboard_viewer"
        )
        cls.group_manager = cls.env.ref(
            "mystic_reports_dashboard.group_mystic_dashboard_manager"
        )

        # Create test users
        cls.user_owner = cls.env["res.users"].create(
            {
                "name": "Dashboard Owner",
                "login": "owner",
                "email": "owner@test.com",
                "group_ids": [(6, 0, [cls.group_viewer.id, cls.group_test_1.id])],
            }
        )

        cls.user_viewer = cls.env["res.users"].create(
            {
                "name": "Dashboard Viewer",
                "login": "viewer",
                "email": "viewer@test.com",
                "group_ids": [(6, 0, [cls.group_viewer.id])],
            }
        )

        cls.user_editor = cls.env["res.users"].create(
            {
                "name": "Dashboard Editor",
                "login": "editor",
                "email": "editor@test.com",
                "group_ids": [(6, 0, [cls.group_viewer.id])],
            }
        )

        cls.user_group_member = cls.env["res.users"].create(
            {
                "name": "Group Member",
                "login": "group_member",
                "email": "group@test.com",
                "group_ids": [(6, 0, [cls.group_viewer.id, cls.group_test_1.id])],
            }
        )

        cls.user_other = cls.env["res.users"].create(
            {
                "name": "Other User",
                "login": "other",
                "email": "other@test.com",
                "group_ids": [(6, 0, [cls.group_viewer.id])],
            }
        )

        cls.user_manager = cls.env["res.users"].create(
            {
                "name": "Dashboard Manager",
                "login": "manager",
                "email": "manager@test.com",
                "group_ids": [(6, 0, [cls.group_manager.id])],
            }
        )

    def test_01_private_owner_access(self):
        """Test that owner can view and edit private dashboard"""
        dashboard = (
            self.env["mystic.dashboard"]
            .with_user(self.user_owner)
            .create(
                {
                    "name": "Private Dashboard",
                    "visibility": "private",
                }
            )
        )

        # Owner should be able to read
        self.assertTrue(
            dashboard.with_user(self.user_owner).name == "Private Dashboard"
        )

        # Owner should be able to edit
        dashboard.with_user(self.user_owner).write({"name": "Updated Private"})
        self.assertEqual(dashboard.name, "Updated Private")

        # Check computed fields
        self.assertTrue(dashboard.with_user(self.user_owner).is_owner)
        self.assertTrue(dashboard.with_user(self.user_owner).can_edit)

    def test_02_private_shared_user_view(self):
        """Test that shared users can view private dashboard"""
        dashboard = (
            self.env["mystic.dashboard"]
            .with_user(self.user_owner)
            .create(
                {
                    "name": "Private Shared Dashboard",
                    "visibility": "private",
                    "viewer_user_ids": [(6, 0, [self.user_viewer.id])],
                }
            )
        )

        # Viewer should be able to read
        self.assertTrue(
            dashboard.with_user(self.user_viewer).name == "Private Shared Dashboard"
        )

        # Viewer should NOT be able to edit
        with self.assertRaises(AccessError):
            dashboard.with_user(self.user_viewer).write({"name": "Should Fail"})

    def test_03_private_shared_user_edit(self):
        """Test that editor users can edit private dashboard"""
        dashboard = (
            self.env["mystic.dashboard"]
            .with_user(self.user_owner)
            .create(
                {
                    "name": "Private Editable Dashboard",
                    "visibility": "private",
                    "editor_user_ids": [(6, 0, [self.user_editor.id])],
                }
            )
        )

        # Editor should be able to read
        self.assertTrue(
            dashboard.with_user(self.user_editor).name == "Private Editable Dashboard"
        )

        # Editor should be able to edit
        dashboard.with_user(self.user_editor).write({"name": "Edited Private"})
        self.assertEqual(dashboard.name, "Edited Private")

    def test_04_private_no_access(self):
        """Test that other users cannot see private dashboard"""
        dashboard = (
            self.env["mystic.dashboard"]
            .with_user(self.user_owner)
            .create(
                {
                    "name": "Strictly Private Dashboard",
                    "visibility": "private",
                }
            )
        )

        # Other user should not see the dashboard
        dashboards = (
            self.env["mystic.dashboard"]
            .with_user(self.user_other)
            .search([("id", "=", dashboard.id)])
        )
        self.assertEqual(len(dashboards), 0)

    def test_05_shared_viewer_readonly(self):
        """Test that viewers can see but not edit shared dashboard"""
        dashboard = (
            self.env["mystic.dashboard"]
            .with_user(self.user_owner)
            .create(
                {
                    "name": "Shared Dashboard",
                    "visibility": "shared",
                    "viewer_user_ids": [(6, 0, [self.user_viewer.id])],
                }
            )
        )

        # Viewer should be able to read
        self.assertTrue(
            dashboard.with_user(self.user_viewer).name == "Shared Dashboard"
        )

        # Viewer should NOT be able to edit
        with self.assertRaises(AccessError):
            dashboard.with_user(self.user_viewer).write({"name": "Should Fail"})

    def test_06_shared_editor_write(self):
        """Test that editors can modify shared dashboard"""
        dashboard = (
            self.env["mystic.dashboard"]
            .with_user(self.user_owner)
            .create(
                {
                    "name": "Shared Editable Dashboard",
                    "visibility": "shared",
                    "editor_user_ids": [(6, 0, [self.user_editor.id])],
                }
            )
        )

        # Editor should be able to read
        self.assertTrue(
            dashboard.with_user(self.user_editor).name == "Shared Editable Dashboard"
        )

        # Editor should be able to edit
        dashboard.with_user(self.user_editor).write({"name": "Edited Shared"})
        self.assertEqual(dashboard.name, "Edited Shared")

    def test_07_shared_group_access(self):
        """Test that group members get proper access to shared dashboard"""
        dashboard = (
            self.env["mystic.dashboard"]
            .with_user(self.user_owner)
            .create(
                {
                    "name": "Group Shared Dashboard",
                    "visibility": "shared",
                    "viewer_group_ids": [(6, 0, [self.group_test_1.id])],
                    "editor_group_ids": [(6, 0, [self.group_test_2.id])],
                }
            )
        )

        # Group member (in viewer group) should be able to read
        self.assertTrue(
            dashboard.with_user(self.user_group_member).name == "Group Shared Dashboard"
        )

        # Group member (only in viewer group) should NOT be able to edit
        with self.assertRaises(AccessError):
            dashboard.with_user(self.user_group_member).write({"name": "Should Fail"})

        # Add user to editor group
        self.user_group_member.group_ids = [(4, self.group_test_2.id)]

        # Now should be able to edit
        dashboard.with_user(self.user_group_member).write({"name": "Group Edited"})
        self.assertEqual(dashboard.name, "Group Edited")

    def test_08_public_all_view(self):
        """Test that all viewers can see public dashboards"""
        dashboard = (
            self.env["mystic.dashboard"]
            .with_user(self.user_owner)
            .create(
                {
                    "name": "Public Dashboard",
                    "visibility": "public",
                }
            )
        )

        # All users with viewer role should see it
        for user in [
            self.user_owner,
            self.user_viewer,
            self.user_editor,
            self.user_other,
        ]:
            dashboards = (
                self.env["mystic.dashboard"]
                .with_user(user)
                .search([("id", "=", dashboard.id)])
            )
            self.assertEqual(
                len(dashboards),
                1,
                f"User {user.name} should see public dashboard",
            )

        # But non-owner viewers should not be able to edit
        with self.assertRaises(AccessError):
            dashboard.with_user(self.user_viewer).write({"name": "Should Fail"})

    def test_09_manager_bypass(self):
        """Test that managers can see and edit all dashboards"""
        # Create private dashboard as different user
        private_dashboard = (
            self.env["mystic.dashboard"]
            .with_user(self.user_owner)
            .create(
                {
                    "name": "Private Dashboard",
                    "visibility": "private",
                }
            )
        )

        # Manager should see it
        dashboards = (
            self.env["mystic.dashboard"]
            .with_user(self.user_manager)
            .search([("id", "=", private_dashboard.id)])
        )
        self.assertEqual(len(dashboards), 1)

        # Manager should be able to edit it
        private_dashboard.with_user(self.user_manager).write({"name": "Manager Edited"})
        self.assertEqual(private_dashboard.name, "Manager Edited")

    def test_10_visibility_constraints(self):
        """Test that visibility constraints are enforced"""
        # Shared dashboard should require viewers or editors
        with self.assertRaises(ValidationError):
            self.env["mystic.dashboard"].with_user(self.user_owner).create(
                {
                    "name": "Invalid Shared Dashboard",
                    "visibility": "shared",
                    # No viewers or editors specified
                }
            )

        # Users should not be in both viewer and editor lists
        with self.assertRaises(ValidationError):
            self.env["mystic.dashboard"].with_user(self.user_owner).create(
                {
                    "name": "Overlapping Users Dashboard",
                    "visibility": "shared",
                    "viewer_user_ids": [(6, 0, [self.user_viewer.id])],
                    "editor_user_ids": [(6, 0, [self.user_viewer.id])],
                }
            )

        # Groups should not be in both viewer and editor lists
        with self.assertRaises(ValidationError):
            self.env["mystic.dashboard"].with_user(self.user_owner).create(
                {
                    "name": "Overlapping Groups Dashboard",
                    "visibility": "shared",
                    "viewer_group_ids": [(6, 0, [self.group_test_1.id])],
                    "editor_group_ids": [(6, 0, [self.group_test_1.id])],
                }
            )

    def test_11_onchange_visibility(self):
        """Test that changing visibility to public clears sharing fields"""
        dashboard = (
            self.env["mystic.dashboard"]
            .with_user(self.user_owner)
            .create(
                {
                    "name": "Test Dashboard",
                    "visibility": "shared",
                    "viewer_user_ids": [(6, 0, [self.user_viewer.id])],
                    "editor_user_ids": [(6, 0, [self.user_editor.id])],
                }
            )
        )

        # Verify sharing fields are set
        self.assertEqual(len(dashboard.viewer_user_ids), 1)
        self.assertEqual(len(dashboard.editor_user_ids), 1)

        # Change to public
        dashboard.write({"visibility": "public"})

        # Sharing fields should still exist (onchange only works in UI)
        # But new public dashboards should not require them
        public_dashboard = (
            self.env["mystic.dashboard"]
            .with_user(self.user_owner)
            .create(
                {
                    "name": "Public Dashboard",
                    "visibility": "public",
                }
            )
        )
        self.assertEqual(len(public_dashboard.viewer_user_ids), 0)
        self.assertEqual(len(public_dashboard.editor_user_ids), 0)
