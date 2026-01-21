# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

"""
Tabulator Integration Tests

Test that the Tabulator third-party library:
1. Loads correctly in the browser
2. Renders table widgets properly
3. Provides expected functionality (sorting, column drag, drilldown)
"""

import odoo.tests


@odoo.tests.tagged("post_install", "-at_install")
class TestTabulatorTour(odoo.tests.HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        # Get model references
        cls.partner_model = cls.env["ir.model"].search([("model", "=", "res.partner")])

        # Get field references
        cls.field_name = cls.env["ir.model.fields"].search(
            [("model_id", "=", cls.partner_model.id), ("name", "=", "name")]
        )
        cls.field_email = cls.env["ir.model.fields"].search(
            [("model_id", "=", cls.partner_model.id), ("name", "=", "email")]
        )
        cls.field_country = cls.env["ir.model.fields"].search(
            [("model_id", "=", cls.partner_model.id), ("name", "=", "country_id")]
        )
        cls.field_create_date = cls.env["ir.model.fields"].search(
            [("model_id", "=", cls.partner_model.id), ("name", "=", "create_date")]
        )

        # Create test dashboard
        cls.dashboard = cls.env["mystic.dashboard"].create(
            {
                "name": "Tabulator Test Dashboard",
                "visibility": "public",
                "active": True,
            }
        )

        # Create simple table widget (tests sorting)
        cls.simple_table = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Simple Table Test",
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

        # Create flat pivot table (tests sorting + drilldown)
        # Flat = single dimension, no subtotals, so sorting is ENABLED
        cls.flat_pivot = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Flat Pivot (Sortable)",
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
                "pivot_show_row_totals": True,
            }
        )

        # Create hierarchical pivot table (tests sorting disabled)
        # Hierarchical = 2+ dimensions, generates subtotals, so sorting is DISABLED
        cls.hierarchical_pivot = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Hierarchical Pivot (No Sort)",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": cls.partner_model.id,
                "model_name": "res.partner",
                "pivot_col_field_id": cls.field_create_date.id,
                "pivot_col_date_granularity": "month",
                "pivot_dimension_ids": [
                    # Two dimensions = hierarchical grouping with subtotals
                    (0, 0, {"field_id": cls.field_country.id, "sequence": 10}),
                    (0, 0, {"field_id": cls.field_name.id, "sequence": 20}),
                ],
                "pivot_measure_ids": [
                    (0, 0, {"aggregation": "count", "sequence": 10}),
                ],
                "pivot_show_row_totals": True,
            }
        )

        # Add widgets to dashboard
        cls.env["mystic.dashboard.item"].create(
            {
                "dashboard_id": cls.dashboard.id,
                "item_model": "mystic.dashboard.widget",
                "item_id": cls.simple_table.id,
                "sequence": 10,
                "size": "4",  # Full width
            }
        )

        cls.env["mystic.dashboard.item"].create(
            {
                "dashboard_id": cls.dashboard.id,
                "item_model": "mystic.dashboard.widget",
                "item_id": cls.flat_pivot.id,
                "sequence": 20,
                "size": "4",  # Full width
            }
        )

        cls.env["mystic.dashboard.item"].create(
            {
                "dashboard_id": cls.dashboard.id,
                "item_model": "mystic.dashboard.widget",
                "item_id": cls.hierarchical_pivot.id,
                "sequence": 30,
                "size": "4",  # Full width
            }
        )

    def test_tabulator_library_loads(self):
        """Test that Tabulator library loads and renders correctly."""
        self.start_tour("/web", "tabulator_library_tour", login="admin")

    def test_tabulator_functionality(self):
        """Test that Tabulator sorting, column drag, and drilldown work."""
        self.start_tour("/web", "tabulator_functionality_tour", login="admin")

    def test_tabulator_pivot_sorting(self):
        """Test that flat pivots have sorting enabled, hierarchical pivots don't."""
        self.start_tour("/web", "tabulator_pivot_sorting_tour", login="admin")
