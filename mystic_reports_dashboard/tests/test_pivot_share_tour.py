# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import odoo.tests


@odoo.tests.tagged("post_install", "-at_install")
class TestPivotShareTour(odoo.tests.HttpCase):
    """A % Matching measure in a real browser: on the dashboard and in the
    measure list of its widget."""

    def test_pivot_share_tour(self):
        self.env["res.partner"].create(
            [{"name": f"PST-{index}", "type": "contact"} for index in range(4)]
        )
        dashboard = self.env["mystic.dashboard"].create(
            {"name": "Share Tour Dashboard", "visibility": "public"}
        )
        partner_model = self.env["ir.model"]._get("res.partner")
        self.env["mystic.dashboard.widget"].with_context(
            default_dashboard_id=dashboard.id
        ).create(
            {
                "name": "Share Tour Pivot",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": partner_model.id,
                "domain": "[('name', 'like', 'PST-')]",
                "pivot_dimension_ids": [
                    (
                        0,
                        0,
                        {
                            "field_id": self.env["ir.model.fields"]
                            ._get("res.partner", "type")
                            .id
                        },
                    )
                ],
                "pivot_measure_ids": [
                    (0, 0, {"aggregation": "count", "sequence": 1}),
                    (
                        0,
                        0,
                        {
                            "aggregation": "share",
                            "condition": "[('name', '=', 'PST-0')]",
                            "sequence": 2,
                        },
                    ),
                ],
            }
        )
        self.start_tour("/odoo", "pivot_share_tour", login="admin")
