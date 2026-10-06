# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import odoo.tests


@odoo.tests.tagged("post_install", "-at_install")
class TestDashboardTour(odoo.tests.HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        # Get model references
        cls.partner_model = cls.env["ir.model"].search([("model", "=", "res.partner")])
        cls.user_model = cls.env["ir.model"].search([("model", "=", "res.users")])

        # Get field references
        cls.field_country = cls.env["ir.model.fields"].search(
            [("model_id", "=", cls.partner_model.id), ("name", "=", "country_id")]
        )
        cls.field_create_date = cls.env["ir.model.fields"].search(
            [("model_id", "=", cls.partner_model.id), ("name", "=", "create_date")]
        )
        cls.field_name = cls.env["ir.model.fields"].search(
            [("model_id", "=", cls.partner_model.id), ("name", "=", "name")]
        )
        cls.field_email = cls.env["ir.model.fields"].search(
            [("model_id", "=", cls.partner_model.id), ("name", "=", "email")]
        )
        cls.user_create_date = cls.env["ir.model.fields"].search(
            [("model_id", "=", cls.user_model.id), ("name", "=", "create_date")]
        )

        # Create test dashboard
        cls.dashboard = cls.env["mystic.dashboard"].create(
            {
                "name": "Tour Test Dashboard",
                "visibility": "public",
                "active": True,
            }
        )
        # Nothing to outline on its card
        cls.env["mystic.dashboard"].create(
            {"name": "Empty Tour Dashboard", "visibility": "public"}
        )
        # Offered in the dashboard's period picker
        cls.env["mystic.period"].create(
            {"name": "Tour Week", "kind": "to_date", "span": 7, "include_anchor": False}
        )

        # Create chart widget (bar chart)
        chart_widget = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Partners by Country (Bar)",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": cls.partner_model.id,
                "model_name": "res.partner",
                "x_axis_field_id": cls.field_country.id,
                "y_axis_aggregation": "count",
                "show_legend": True,
                "show_grid": True,
            }
        )

        # Create simple table widget with fields
        table_widget = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Partner Contact List",
                "widget_type": "table",
                "table_mode": "simple",
                "model_id": cls.partner_model.id,
                "model_name": "res.partner",
                "table_field_ids": [
                    (0, 0, {"field_id": cls.field_name.id, "sequence": 10}),
                    (0, 0, {"field_id": cls.field_email.id, "sequence": 20}),
                    (0, 0, {"field_id": cls.field_country.id, "sequence": 30}),
                ],
            }
        )

        # Create pivot widget with dimensions and measures
        pivot_widget = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Partners by Country × Quarter",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": cls.partner_model.id,
                "model_name": "res.partner",
                "pivot_col_field_id": cls.field_create_date.id,
                "pivot_col_date_granularity": "month",
                "pivot_dimension_ids": [
                    (0, 0, {"field_id": cls.field_country.id, "sequence": 10}),
                ],
                "pivot_measure_ids": [
                    (0, 0, {"aggregation": "count", "sequence": 10}),
                ],
            }
        )

        # Create static text widget
        text_widget = cls.env["mystic.dashboard.static.widget"].create(
            {
                "name": "Section Header",
                "static_type": "text",
                "text_content": "<h1>Dashboard Analytics</h1>",
                "text_style": "heading_1",
                "text_align": "left",
            }
        )

        # Create multi-source widget with data sources
        multi_widget = cls.env["mystic.dashboard.multi.widget"].create(
            {
                "name": "Growth Metrics Over Time",
                "chart_type": "mixed",
                "x_axis_interval": "month",
                "show_legend": True,
                "show_grid": True,
                "data_source_ids": [
                    (
                        0,
                        0,
                        {
                            "label": "Partner Growth",
                            "model_id": cls.partner_model.id,
                            "model_name": "res.partner",
                            "date_field_id": cls.field_create_date.id,
                            "aggregation": "count",
                            "chart_type": "bar",
                            "sequence": 10,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "label": "User Registrations",
                            "model_id": cls.user_model.id,
                            "model_name": "res.users",
                            "date_field_id": cls.user_create_date.id,
                            "aggregation": "count",
                            "chart_type": "line",
                            "sequence": 20,
                        },
                    ),
                ],
            }
        )

        # Add widgets to dashboard as items
        sequence = 10
        for widget, widget_model in [
            (chart_widget, "mystic.dashboard.widget"),
            (table_widget, "mystic.dashboard.widget"),
            (pivot_widget, "mystic.dashboard.widget"),
            (text_widget, "mystic.dashboard.static.widget"),
            (multi_widget, "mystic.dashboard.multi.widget"),
        ]:
            cls.env["mystic.dashboard.item"].create(
                {
                    "dashboard_id": cls.dashboard.id,
                    "item_model": widget_model,
                    "item_id": widget.id,
                    "sequence": sequence,
                    "size": "4",
                }
            )
            sequence += 10

    def test_dashboard_render_tour(self):
        """Test dashboard rendering and basic interactions."""
        self.start_tour("/web", "dashboard_render_tour", login="admin")

    def test_an_empty_dashboard_leads_into_the_editor(self):
        self.start_tour("/odoo", "dashboard_empty_tour", login="admin")

    def test_widget_type_switch_tour(self):
        """The preview survives a pivot turned into a chart and back: the form
        re-renders before the new type's preview data arrives."""
        self.start_tour("/odoo", "dashboard_widget_type_switch_tour", login="admin")
