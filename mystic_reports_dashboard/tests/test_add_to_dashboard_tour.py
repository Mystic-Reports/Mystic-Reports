# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import odoo.tests


@odoo.tests.tagged("post_install", "-at_install")
class TestAddToDashboardTour(odoo.tests.HttpCase):
    """The cog-menu entry of a pivot view puts the pivot on a dashboard."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # The tour runs as admin, who must be able to edit the dashboard
        cls.dashboard = cls.env["mystic.dashboard"].create(
            {
                "name": "Tour Test Dashboard",
                "visibility": "public",
                "editor_user_ids": [(4, cls.env.ref("base.user_admin").id)],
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

    def test_add_to_dashboard_tour(self):
        self.start_tour(
            "/odoo/action-mystic_reports_dashboard.tour_partners_pivot",
            "add_to_dashboard_tour",
            login="admin",
        )

        widget = self.env["mystic.dashboard.widget"].search(
            [("name", "=", "Partners by country")]
        )
        self.assertEqual(len(widget), 1)
        self.assertEqual((widget.widget_type, widget.table_mode), ("table", "pivot"))
        self.assertEqual(widget.pivot_dimension_ids.field_id.name, "country_id")
        self.assertEqual(widget.pivot_measure_ids.aggregation, "count")
        self.assertIn(widget.id, self.dashboard.item_ids.mapped("item_id"))
