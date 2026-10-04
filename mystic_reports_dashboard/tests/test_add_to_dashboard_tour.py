# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import odoo.tests


@odoo.tests.tagged("post_install", "-at_install")
class TestAddToDashboardTour(odoo.tests.HttpCase):
    """The cog-menu entry of a pivot view puts the pivot on a dashboard, for
    the administrator and for a manager outside ``base.group_system`` who is
    an editor of the dashboard."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        manager_group = cls.env.ref(
            "mystic_reports_dashboard.group_mystic_dashboard_manager"
        )
        cls.manager = cls.env["res.users"].create(
            {
                "name": "Manager",
                "login": "from_view_manager",
                "password": "from_view_manager",
                "groups_id": [(6, 0, [manager_group.id])],
            }
        )
        cls.dashboard = cls.env["mystic.dashboard"].create(
            {
                "name": "Tour Test Dashboard",
                "visibility": "public",
                "editor_user_ids": [(6, 0, [cls.manager.id])],
            }
        )
        action = cls.env["ir.actions.act_window"].create(
            {
                "name": "Partners pivot",
                "res_model": "res.partner",
                "view_mode": "pivot,list",
                "context": "{'pivot_row_groupby': ['country_id'],"
                " 'pivot_measures': ['__count']}",
            }
        )
        cls.env["ir.model.data"].create(
            {
                "module": "mystic_reports_dashboard",
                "name": "tour_partners_pivot",
                "model": "ir.actions.act_window",
                "res_id": action.id,
            }
        )

    def _run(self, login):
        self.start_tour(
            "/odoo/action-mystic_reports_dashboard.tour_partners_pivot",
            "add_to_dashboard_tour",
            login=login,
        )

        widget = self.env["mystic.dashboard.widget"].search(
            [("name", "=", "Partners by country")]
        )
        self.assertEqual(len(widget), 1)
        self.assertEqual((widget.widget_type, widget.table_mode), ("table", "pivot"))
        self.assertEqual(widget.pivot_dimension_ids.field_id.name, "country_id")
        self.assertEqual(widget.pivot_measure_ids.aggregation, "count")
        self.assertIn(widget.id, self.dashboard.item_ids.mapped("item_id"))

    def test_add_to_dashboard_tour(self):
        self._run("admin")

    def test_add_to_dashboard_tour_as_manager(self):
        self.assertFalse(self.manager.has_group("base.group_system"))
        self._run("from_view_manager")
