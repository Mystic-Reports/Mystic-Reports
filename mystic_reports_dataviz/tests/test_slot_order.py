"""A slot's groups come in their own order, whatever slot is grouped before
it: a pivot's columns after its rows, a chart's series after its
categories."""

from odoo import Command
from odoo.tests import tagged

from .common import DatavizTestCase


@tagged("post_install", "-at_install")
class TestSlotOrder(DatavizTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Widget = cls.env["mystic.dashboard.widget"]
        cls.field_title = cls.env["ir.model.fields"]._get("res.partner", "title")
        cls.alpha, cls.beta = cls.env["res.partner.title"].create(
            [{"name": "SLO Alpha"}, {"name": "SLO Beta"}]
        )
        cls.germany, cls.austria = cls.env.ref("base.de"), cls.env.ref("base.at")
        # No Alpha in Austria, the country that sorts first
        cls.people = cls.env["res.partner"].create(
            [
                {"name": "SLO A1", "title": cls.alpha.id, "country_id": cls.germany.id},
                {"name": "SLO B1", "title": cls.beta.id, "country_id": cls.austria.id},
                {"name": "SLO B2", "title": cls.beta.id, "country_id": cls.germany.id},
            ]
        )

    def _pivot(self, **values):
        return self.Widget.create(
            {
                "name": "SLO pivot",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": self.partner_model.id,
                "domain": f"[('id', 'in', {self.people.ids})]",
                "pivot_dimension_ids": [
                    Command.create({"field_id": self.field_title.id})
                ],
                "pivot_col_field_id": self.field_country.id,
                "pivot_measure_ids": [Command.create({"aggregation": "count"})],
                **values,
            }
        )

    def _chart(self, **values):
        return self.Widget.create(
            {
                "name": "SLO chart",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": self.partner_model.id,
                "domain": f"[('id', 'in', {self.people.ids})]",
                "x_axis_field_id": self.field_country.id,
                "series_field_id": self.field_title.id,
                "y_axis_aggregation": "count",
                **values,
            }
        )

    def _set(self, model, records):
        return self.env["dataviz.group.set"].create(
            {
                "name": f"SLO {model}",
                "target_type": "many2one",
                "model_id": self.env["ir.model"]._get(model).id,
                "line_ids": [
                    Command.create({"record_id": record.id, "sequence": index})
                    for index, record in enumerate(records)
                ],
            }
        )

    def test_pivot_columns_come_in_their_own_order(self):
        data = self._pivot().get_widget_data()

        self.assertEqual(
            [header[0] for header in data["col_headers"]], ["Austria", "Germany"]
        )

    def test_chart_categories_and_series_come_in_their_own_order(self):
        data = self._chart().get_widget_data()

        self.assertEqual(data["labels"], ["Austria", "Germany"])
        self.assertEqual(
            [(dataset["label"], dataset["data"]) for dataset in data["datasets"]],
            [("SLO Alpha", [0, 1]), ("SLO Beta", [1, 1])],
        )

    def test_a_group_set_keeps_its_own_order(self):
        """Listed against the slot's own order, the set's order wins."""
        pivot = self._pivot(
            pivot_col_groups_policy="listed_found",
            pivot_col_group_set_id=self._set(
                "res.country", self.germany | self.austria
            ).id,
        )
        chart = self._chart(
            series_groups_policy="listed_found",
            series_group_set_id=self._set(
                "res.partner.title", self.beta | self.alpha
            ).id,
        )

        columns = pivot.get_widget_data()["col_headers"]
        series = chart.get_widget_data()["datasets"]

        self.assertEqual([header[0] for header in columns], ["Germany", "Austria"])
        self.assertEqual(
            [dataset["label"] for dataset in series], ["SLO Beta", "SLO Alpha"]
        )

    def test_a_value_found_only_among_others_keeps_its_place(self):
        """Austria's only person is a Beta, and the pivot lists Alpha alone;
        Alpha's only person lives in Germany, and the chart lists Austria
        alone."""
        pivot = self._pivot(
            pivot_dimension_ids=[
                Command.create(
                    {
                        "field_id": self.field_title.id,
                        "groups_policy": "listed_others",
                        "group_set_id": self._set("res.partner.title", self.alpha).id,
                    }
                )
            ],
        )
        chart = self._chart(
            x_axis_groups_policy="listed_others",
            x_axis_group_set_id=self._set("res.country", self.austria).id,
        )

        columns = pivot.get_widget_data()["col_headers"]
        series = chart.get_widget_data()["datasets"]

        self.assertEqual([header[0] for header in columns], ["Austria", "Germany"])
        self.assertEqual(
            [dataset["label"] for dataset in series], ["SLO Alpha", "SLO Beta"]
        )

    def test_a_row_or_category_found_only_among_others_keeps_its_place(self):
        """Austria's only person is a Beta, and the pivot's columns and the
        chart's series list Alpha alone: Austria is found only among their
        Others."""
        alpha = self._set("res.partner.title", self.alpha).id
        pivot = self._pivot(
            pivot_dimension_ids=[Command.create({"field_id": self.field_country.id})],
            pivot_col_field_id=self.field_title.id,
            pivot_col_groups_policy="listed_others",
            pivot_col_group_set_id=alpha,
        )
        chart = self._chart(
            series_groups_policy="listed_others", series_group_set_id=alpha
        )

        rows = pivot.get_widget_data()["rows"]

        self.assertEqual(
            [row["row_labels"] for row in rows], [["Austria"], ["Germany"]]
        )
        self.assertEqual(chart.get_widget_data()["labels"], ["Austria", "Germany"])
