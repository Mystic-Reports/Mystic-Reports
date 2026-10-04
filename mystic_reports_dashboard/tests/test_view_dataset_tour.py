# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import odoo.tests


@odoo.tests.tagged("post_install", "-at_install")
class TestViewDatasetTour(odoo.tests.HttpCase):
    """*View dataset* on a chart opens the graph view, for a viewer who can
    only look at the dashboard and is outside ``base.group_system``."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.reader = cls.env["res.users"].create(
            {
                "name": "Reader",
                "login": "dataset_reader",
                "password": "dataset_reader",
                "groups_id": [
                    (
                        6,
                        0,
                        [
                            cls.env.ref(
                                "mystic_reports_dashboard.group_mystic_dashboard_viewer"
                            ).id
                        ],
                    )
                ],
            }
        )
        cls.dashboard = cls.env["mystic.dashboard"].create(
            {"name": "Dataset Tour Dashboard", "visibility": "public"}
        )
        fields = cls.env["ir.model.fields"]
        cls.env["mystic.dashboard.widget"].with_context(
            default_dashboard_id=cls.dashboard.id
        ).create(
            {
                "name": "Partners by country",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": cls.env["ir.model"]._get("res.partner").id,
                "model_name": "res.partner",
                "x_axis_field_id": fields._get("res.partner", "country_id").id,
                "y_axis_aggregation": "count",
            }
        )

    def test_view_dataset_tour_as_reader(self):
        self.assertFalse(self.reader.has_group("base.group_system"))
        self.assertFalse(self.dashboard.with_user(self.reader).can_edit)

        self.start_tour(
            "/odoo/mystic-dashboards", "view_dataset_tour", login="dataset_reader"
        )
