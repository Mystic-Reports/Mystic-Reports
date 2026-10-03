"""Switching a widget's type on its form keeps the configuration switched away from."""

from odoo.tests import Form, TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestWidgetTypeSwitch(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner_model = cls.env["ir.model"]._get("res.partner")
        cls.field_name = cls.env["ir.model.fields"]._get("res.partner", "name")
        cls.field_country = cls.env["ir.model.fields"]._get("res.partner", "country_id")
        cls.field_create_date = cls.env["ir.model.fields"]._get(
            "res.partner", "create_date"
        )
        cls.pivot = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Partners by country and month",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": cls.partner_model.id,
                "model_name": "res.partner",
                "pivot_col_field_id": cls.field_create_date.id,
                "pivot_col_date_granularity": "month",
                "pivot_show_row_totals": True,
                "pivot_dimension_ids": [
                    (0, 0, {"field_id": cls.field_country.id, "sequence": 10}),
                ],
                "pivot_measure_ids": [
                    (0, 0, {"aggregation": "count", "sequence": 10}),
                ],
            }
        )

    def test_pivot_survives_a_detour_through_chart(self):
        with Form(self.pivot) as form:
            form.widget_type = "chart"
            form.widget_type = "table"

        self.assertEqual(self.pivot.table_mode, "pivot")
        self.assertEqual(self.pivot.pivot_col_field_id, self.field_create_date)
        self.assertEqual(self.pivot.pivot_col_date_granularity, "month")
        self.assertTrue(self.pivot.pivot_show_row_totals)
        self.assertEqual(self.pivot.pivot_dimension_ids.field_id, self.field_country)
        self.assertEqual(self.pivot.pivot_measure_ids.aggregation, "count")

    def test_pivot_survives_a_detour_through_simple_table(self):
        with Form(self.pivot) as form:
            form.table_mode = "simple"
            with form.table_field_ids.new() as column:
                column.field_id = self.field_name
            form.table_mode = "pivot"

        self.assertEqual(self.pivot.pivot_dimension_ids.field_id, self.field_country)
        self.assertEqual(self.pivot.pivot_measure_ids.aggregation, "count")
        self.assertEqual(
            self.pivot.table_field_ids.field_id,
            self.field_name,
            "the column added meanwhile is kept for the next switch too",
        )
