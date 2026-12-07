from odoo.tests import Form, TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestChartDisplayField(TransactionCase):
    """A chart's categories and series can be labelled by a field of the
    related record instead of its display name."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        partner_model = cls.env["ir.model"]._get("res.partner")
        cls.field_country = cls.env["ir.model.fields"]._get("res.partner", "country_id")
        cls.field_parent = cls.env["ir.model.fields"]._get("res.partner", "parent_id")
        country_code = cls.env["ir.model.fields"]._get("res.country", "code")
        partner_ref = cls.env["ir.model.fields"]._get("res.partner", "ref")

        ua = cls.env.ref("base.ua")
        pl = cls.env.ref("base.pl")
        cls.company = cls.env["res.partner"].create({"name": "Hub", "ref": "HUB"})
        partners = cls.env["res.partner"].create(
            [
                {"name": "A", "country_id": ua.id, "parent_id": cls.company.id},
                {"name": "B", "country_id": ua.id},
                {"name": "C", "country_id": pl.id, "parent_id": cls.company.id},
            ]
        )
        cls.widget = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "By country",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": partner_model.id,
                "model_name": "res.partner",
                "domain": f"[('id', 'in', {partners.ids})]",
                "x_axis_field_id": cls.field_country.id,
                "x_axis_display_field_id": country_code.id,
                "y_axis_aggregation": "count",
            }
        )
        cls.partner_ref = partner_ref

    def test_categories_take_the_display_field(self):
        data = self.widget.get_widget_data()

        self.assertEqual(sorted(data["labels"]), ["PL", "UA"])
        self.assertEqual(data["datasets"][0]["data"][data["labels"].index("UA")], 2)

    def test_series_take_their_display_field_and_categories_keep_theirs(self):
        self.widget.write(
            {
                "series_field_id": self.field_parent.id,
                "series_display_field_id": self.partner_ref.id,
            }
        )

        data = self.widget.get_widget_data()

        self.assertEqual(sorted(data["labels"]), ["PL", "UA"])
        self.assertIn("HUB", [d["label"] for d in data["datasets"]])

    def test_changing_the_axis_field_drops_its_display_field(self):
        self.assertEqual(self.widget.x_axis_relation_model_id.model, "res.country")

        with Form(self.widget) as form:
            form.x_axis_field_id = self.field_parent

        self.assertFalse(self.widget.x_axis_display_field_id)
        self.assertEqual(self.widget.x_axis_relation_model_id.model, "res.partner")

    def test_a_display_field_of_another_model_is_ignored(self):
        """Written over RPC, the axis may change without its display field:
        a country's code looked up by a partner's id would label wrongly."""
        self.widget.write({"x_axis_field_id": self.field_parent.id})

        data = self.widget.get_widget_data()

        self.assertIn("Hub", data["labels"])
        self.assertNotIn("UA", data["labels"])

    def test_an_archived_record_keeps_its_display_field(self):
        """Its records are counted, so its group is labelled as the rest."""
        self.company.active = False
        self.widget.write(
            {
                "x_axis_field_id": self.field_parent.id,
                "x_axis_display_field_id": self.partner_ref.id,
            }
        )

        self.assertIn("HUB", self.widget.get_widget_data()["labels"])

    def test_a_pivot_display_field_of_another_model_is_ignored(self):
        """The rows keep their names rather than the table failing."""
        country_code = self.env["ir.model.fields"]._get("res.country", "code")
        pivot = self.widget.copy(
            {
                "widget_type": "table",
                "table_mode": "pivot",
                "pivot_dimension_ids": [
                    (
                        0,
                        0,
                        {
                            "field_id": self.field_parent.id,
                            "display_field_id": country_code.id,
                        },
                    )
                ],
            }
        )

        data = pivot.get_widget_data()

        self.assertIn("Hub", [row["row_labels"][0] for row in data["rows"]])

    def test_pivot_rows_and_columns_take_their_display_fields(self):
        country_code = self.env["ir.model.fields"]._get("res.country", "code")
        pivot = self.widget.copy(
            {
                "widget_type": "table",
                "table_mode": "pivot",
                "pivot_dimension_ids": [
                    (
                        0,
                        0,
                        {
                            "field_id": self.field_country.id,
                            "display_field_id": country_code.id,
                        },
                    )
                ],
                "pivot_col_field_id": self.field_parent.id,
                "pivot_col_display_field_id": self.partner_ref.id,
            }
        )

        data = pivot.get_widget_data()

        self.assertEqual(
            sorted(row["row_labels"][0] for row in data["rows"]), ["PL", "UA"]
        )
        self.assertIn(["HUB"], data["col_headers"])

    def test_one_field_on_rows_and_columns_keeps_each_ones_labels(self):
        """The rows by the country's code, the columns by its name: a group
        labelled for one is not labelled so for the other."""
        country_code = self.env["ir.model.fields"]._get("res.country", "code")
        pivot = self.widget.copy(
            {
                "widget_type": "table",
                "table_mode": "pivot",
                "pivot_dimension_ids": [
                    (
                        0,
                        0,
                        {
                            "field_id": self.field_country.id,
                            "display_field_id": country_code.id,
                        },
                    )
                ],
                "pivot_col_field_id": self.field_country.id,
            }
        )

        data = pivot.get_widget_data()

        self.assertEqual(
            sorted(row["row_labels"][0] for row in data["rows"]), ["PL", "UA"]
        )
        self.assertIn(["Ukraine"], data["col_headers"])
