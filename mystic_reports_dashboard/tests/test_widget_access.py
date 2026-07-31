"""Record-rule tests: widget/item visibility follows the dashboard ACL.

These cover the P0 fix that propagates the mystic.dashboard private/shared/
public access model to the widgets and items referenced by a dashboard, so a
user cannot read another user's private dashboard's widgets/data by id.
"""

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestWidgetAccess(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        cls.group_viewer = cls.env.ref(
            "mystic_reports_dashboard.group_mystic_dashboard_viewer"
        )
        cls.group_manager = cls.env.ref(
            "mystic_reports_dashboard.group_mystic_dashboard_manager"
        )

        def _user(name, login, groups):
            return (
                cls.env["res.users"]
                .create(
                    {
                        "name": name,
                        "login": login,
                        "email": f"{login}@test.com",
                        "groups_id": [(6, 0, groups)],
                    }
                )
            )

        cls.user_owner = _user("WA Owner", "wa_owner", [cls.group_viewer.id])
        cls.user_viewer = _user("WA Viewer", "wa_viewer", [cls.group_viewer.id])
        cls.user_editor = _user("WA Editor", "wa_editor", [cls.group_viewer.id])
        cls.user_other = _user("WA Other", "wa_other", [cls.group_viewer.id])
        cls.user_manager = _user("WA Manager", "wa_manager", [cls.group_manager.id])

        # Data source for a minimally-valid chart widget.
        cls.partner_model = cls.env["ir.model"]._get("res.partner")
        cls.field_name = cls.env["ir.model.fields"]._get("res.partner", "name")

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------
    def _make_dashboard(self, user, **vals):
        vals.setdefault("name", "WA Dashboard")
        return self.env["mystic.dashboard"].with_user(user).create(vals)

    def _widget_vals(self, name):
        """Minimal valid chart-widget values (passes create-time validation)."""
        return {
            "name": name,
            "widget_type": "chart",
            "chart_type": "bar",
            "model_id": self.partner_model.id,
            "x_axis_field_id": self.field_name.id,
        }

    def _add_widget(self, user, dashboard, name="WA Widget"):
        """Create a data widget (as ``user``) and link it to ``dashboard``."""
        widget = (
            self.env["mystic.dashboard.widget"]
            .with_user(user)
            .create(self._widget_vals(name))
        )
        item = (
            self.env["mystic.dashboard.item"]
            .with_user(user)
            .create(
                {
                    "dashboard_id": dashboard.id,
                    "item_model": "mystic.dashboard.widget",
                    "item_id": widget.id,
                    "size": "2",
                }
            )
        )
        return widget, item

    def _can_read(self, record, user):
        return bool(
            record.with_user(user).search([("id", "=", record.id)])
        )

    # ------------------------------------------------------------------
    # READ ACCESS
    # ------------------------------------------------------------------
    def test_private_owner_can_access_widget(self):
        dash = self._make_dashboard(self.user_owner, visibility="private")
        widget, item = self._add_widget(self.user_owner, dash)

        self.assertTrue(self._can_read(widget, self.user_owner))
        self.assertTrue(self._can_read(item, self.user_owner))
        # Owner can edit
        widget.with_user(self.user_owner).write({"name": "Renamed"})
        self.assertEqual(widget.name, "Renamed")

    def test_private_other_cannot_access_widget(self):
        dash = self._make_dashboard(self.user_owner, visibility="private")
        widget, item = self._add_widget(self.user_owner, dash)

        # The core leak: another viewer must not reach the widget by id.
        self.assertFalse(self._can_read(widget, self.user_other))
        self.assertFalse(self._can_read(item, self.user_other))
        with self.assertRaises(AccessError):
            widget.with_user(self.user_other).read(["name"])

    def test_shared_viewer_read_only(self):
        dash = self._make_dashboard(
            self.user_owner,
            visibility="shared",
            viewer_user_ids=[(6, 0, [self.user_viewer.id])],
        )
        widget, _item = self._add_widget(self.user_owner, dash)

        self.assertTrue(self._can_read(widget, self.user_viewer))
        with self.assertRaises(AccessError):
            widget.with_user(self.user_viewer).write({"name": "Nope"})

    def test_shared_editor_can_write(self):
        dash = self._make_dashboard(
            self.user_owner,
            visibility="shared",
            editor_user_ids=[(6, 0, [self.user_editor.id])],
        )
        widget, _item = self._add_widget(self.user_owner, dash)

        self.assertTrue(self._can_read(widget, self.user_editor))
        widget.with_user(self.user_editor).write({"name": "Edited"})
        self.assertEqual(widget.name, "Edited")

    def test_public_visible_to_all_viewers(self):
        dash = self._make_dashboard(self.user_owner, visibility="public")
        widget, _item = self._add_widget(self.user_owner, dash)

        for user in (self.user_viewer, self.user_editor, self.user_other):
            self.assertTrue(
                self._can_read(widget, user),
                f"{user.name} should read public widget",
            )
            # ...but not edit it.
            with self.assertRaises(AccessError):
                widget.with_user(user).write({"name": "Nope"})

    def test_manager_bypass(self):
        dash = self._make_dashboard(self.user_owner, visibility="private")
        widget, item = self._add_widget(self.user_owner, dash)

        self.assertTrue(self._can_read(widget, self.user_manager))
        self.assertTrue(self._can_read(item, self.user_manager))
        widget.with_user(self.user_manager).write({"name": "Mgr"})
        self.assertEqual(widget.name, "Mgr")

    def test_creator_can_reach_unlinked_widget(self):
        """A widget not yet attached to any dashboard is reachable by creator."""
        widget = (
            self.env["mystic.dashboard.widget"]
            .with_user(self.user_owner)
            .create(self._widget_vals("Orphan"))
        )
        self.assertTrue(self._can_read(widget, self.user_owner))
        self.assertFalse(self._can_read(widget, self.user_other))

    def test_viewer_cannot_inject_item_into_readonly_dashboard(self):
        """Read-only viewer must not add an item to a dashboard they can't edit.

        Guards the deliberate ``_access_include_own_records = False`` on items.
        """
        dash = self._make_dashboard(
            self.user_owner,
            visibility="shared",
            viewer_user_ids=[(6, 0, [self.user_viewer.id])],
        )
        # Viewer owns a widget of their own...
        widget = (
            self.env["mystic.dashboard.widget"]
            .with_user(self.user_viewer)
            .create(self._widget_vals("Sneaky"))
        )
        # ...but cannot wrap it into the owner's read-only-for-them dashboard.
        with self.assertRaises(AccessError):
            self.env["mystic.dashboard.item"].with_user(self.user_viewer).create(
                {
                    "dashboard_id": dash.id,
                    "item_model": "mystic.dashboard.widget",
                    "item_id": widget.id,
                    "size": "2",
                }
            )
