"""A chart's series grouped on a date, by the chosen interval."""

from odoo.tests import tagged

from .common import DatavizTestCase


@tagged("post_install", "-at_install")
class TestChartDateSeries(DatavizTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.currency = cls.env.ref("base.UAH")
        Rate = cls.env["res.currency.rate"]
        Rate.search([("currency_id", "=", cls.currency.id)]).unlink()
        Rate.create(
            [
                {"currency_id": cls.currency.id, "name": day, "rate": 40.0}
                for day in ("2024-03-01", "2024-07-01", "2025-02-01")
            ]
        )
        cls.Widget = cls.env["mystic.dashboard.widget"]
        cls.rate_model = cls.env["ir.model"]._get("res.currency.rate")

    def _chart(self, **vals):
        return self.Widget.create(
            {
                "name": "Rates by year",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": self.rate_model.id,
                "x_axis_field_id": self.env["ir.model.fields"]
                ._get("res.currency.rate", "currency_id")
                .id,
                "series_field_id": self.env["ir.model.fields"]
                ._get("res.currency.rate", "name")
                .id,
                "y_axis_aggregation": "count",
                "domain": f"[('currency_id', '=', {self.currency.id})]",
                **vals,
            }
        )

    def _series(self, widget):
        data = widget.get_widget_data()
        return {d["label"]: d["data"] for d in data["datasets"]}

    def test_a_date_series_is_grouped_by_its_interval(self):
        self.assertEqual(
            self._series(self._chart(series_interval="year")),
            {"2024": [2], "2025": [1]},
        )

    def test_without_an_interval_a_date_series_is_monthly(self):
        self.assertEqual(
            self._series(self._chart(show_empty_dates=False)),
            {"March 2024": [1], "July 2024": [1], "February 2025": [1]},
        )

    def test_the_dataset_view_groups_the_series_the_same_way(self):
        view_type, context, _slots = self._chart(series_interval="year")._dataset_view()

        self.assertEqual(view_type, "graph")
        self.assertEqual(context["graph_groupbys"], ["currency_id", "name:year"])
