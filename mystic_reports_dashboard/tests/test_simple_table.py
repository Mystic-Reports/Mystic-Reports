"""A simple table: a row per record, a cell per column."""

from odoo.tests import tagged

from .common import DatavizTestCase


@tagged("post_install", "-at_install")
class TestSimpleTable(DatavizTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ua, de = cls.env.ref("base.ua"), cls.env.ref("base.de")
        cls.tags = cls.env["res.partner.category"].create(
            [{"name": "STT red"}, {"name": "STT blue"}]
        )
        # Created out of their names' order, so the newest first is neither
        # the names' order nor its reverse
        cls.partners = cls.env["res.partner"].create(
            [
                {
                    "name": "STT b",
                    "type": "invoice",
                    "country_id": ua.id,
                    "category_id": [(6, 0, cls.tags.ids)],
                },
                {"name": "STT c", "type": "delivery", "country_id": de.id},
                {"name": "STT a", "type": "contact"},
            ]
        )
        cls.Fields = cls.env["ir.model.fields"]

    def _table(self, columns, **values):
        """A simple table of the test's partners, a column per field name."""
        return self.env["mystic.dashboard.widget"].create(
            {
                "name": "STT",
                "widget_type": "table",
                "table_mode": "simple",
                "model_id": self.partner_model.id,
                "domain": f"[('id', 'in', {self.partners.ids})]",
                "table_field_ids": [
                    (0, 0, {"field_id": self.Fields._get("res.partner", name).id})
                    for name in columns
                ],
                **values,
            }
        )

    @staticmethod
    def _cells(widget):
        return [row["cells"] for row in widget.get_widget_data()["rows"]]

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

    def test_rows_follow_the_sort_field_or_come_newest_first(self):
        table = self._table(["name"])

        self.assertEqual(self._cells(table), [["STT a"], ["STT c"], ["STT b"]])

        table.simple_sort_field_id = self.field_name
        table.simple_sort_order = "asc"
        self.assertEqual(self._cells(table), [["STT a"], ["STT b"], ["STT c"]])

        table.simple_sort_order = "desc"
        self.assertEqual(self._cells(table), [["STT c"], ["STT b"], ["STT a"]])

    def test_columns_come_in_their_order_under_their_titles(self):
        table = self._table(
            ["name", "type"],
            simple_sort_field_id=self.field_name.id,
            simple_sort_order="asc",
        )
        name_column, type_column = table.table_field_ids.sorted("sequence")
        type_column.sequence, name_column.sequence = 1, 2
        type_column.title = "Kind"

        data = table.get_widget_data()

        self.assertEqual(data["col_headers"], ["Kind", "Name"])
        self.assertEqual(data["rows"][0]["cells"], ["Contact", "STT a"])

    def test_a_cell_reads_a_selection_s_label_and_records_names(self):
        table = self._table(
            ["name", "type", "country_id", "category_id"],
            simple_sort_field_id=self.field_name.id,
            simple_sort_order="asc",
        )

        self.assertEqual(
            self._cells(table),
            [
                ["STT a", "Contact", "", ""],
                ["STT b", "Invoice Address", "Ukraine", "STT blue, STT red"],
                ["STT c", "Delivery Address", "Germany", ""],
            ],
        )

    def test_a_preview_shows_five_rows_at_most(self):
        """The form's preview draws the table's first rows, in its order,
        however many it keeps; fewer when it keeps fewer."""
        partners = self.partners | self.env["res.partner"].create(
            [{"name": f"STT {letter}"} for letter in "defg"]
        )
        Widget = self.env["mystic.dashboard.widget"]

        def previewed(max_records):
            rows = Widget.dashboard_preview(
                {
                    "name": "STT",
                    "widget_type": "table",
                    "table_mode": "simple",
                    "model_id": self.partner_model.id,
                    "domain": f"[('id', 'in', {partners.ids})]",
                    "simple_sort_field_id": self.field_name.id,
                    "simple_sort_order": "asc",
                    "table_field_ids": [(0, 0, {"field_id": self.field_name.id})],
                    "max_records": max_records,
                }
            )["rows"]
            return [row["cells"][0] for row in rows]

        first_five = ["STT a", "STT b", "STT c", "STT d", "STT e"]
        self.assertEqual(previewed(0), first_five)
        self.assertEqual(previewed(100), first_five)
        self.assertEqual(previewed(2), first_five[:2])

    def test_a_table_of_no_records_has_no_rows(self):
        table = self._table(["name"], domain="[('id', '=', 0)]")

        data = table.get_widget_data()

        self.assertNotIn("error", data)
        self.assertEqual(data["rows"], [])
