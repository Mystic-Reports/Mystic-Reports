"""A simple table: a row per record, a cell per column."""

from odoo.tests import tagged

from .common import DatavizTestCase


@tagged("post_install", "-at_install")
class TestSimpleTable(DatavizTestCase):
    def test_a_boolean_cell_reads_yes_or_no(self):
        partners = self.env["res.partner"].create(
            [
                {"name": "STB company", "is_company": True},
                {"name": "STB person", "is_company": False},
            ]
        )
        is_company = self.env["ir.model.fields"]._get("res.partner", "is_company")
        widget = self.env["mystic.dashboard.widget"].create(
            {
                "name": "STB",
                "widget_type": "table",
                "table_mode": "simple",
                "model_id": self.partner_model.id,
                "domain": f"[('id', 'in', {partners.ids})]",
                "simple_sort_field_id": self.field_name.id,
                "simple_sort_order": "asc",
                "table_field_ids": [
                    (0, 0, {"field_id": self.field_name.id, "sequence": 1}),
                    (0, 0, {"field_id": is_company.id, "sequence": 2}),
                ],
            }
        )
        rows = widget.get_widget_data()["rows"]
        self.assertEqual(
            [row["cells"] for row in rows],
            [["STB company", "Yes"], ["STB person", "No"]],
        )
