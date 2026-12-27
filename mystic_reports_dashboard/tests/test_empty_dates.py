"""The dates a widget's records leave empty, shown among the others, and a
date's records drilled into."""

from datetime import datetime

from odoo import Command
from odoo.tests import tagged

from .common import DatavizTestCase


def days(*numbers, month="Oct"):
    return [f"{number:02} {month} 2026" for number in numbers]


@tagged("post_install", "-at_install")
class TestEmptyDates(DatavizTestCase):
    freeze_time = "2026-10-15 10:00:00"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz="Europe/Kyiv"))
        cls.Widget = cls.env["mystic.dashboard.widget"]
        fields_of = cls.env["ir.model.fields"]
        cls.rate_model = cls.env["ir.model"]._get("res.currency.rate")
        cls.rate_day = fields_of._get("res.currency.rate", "name")
        cls.rate_currency = fields_of._get("res.currency.rate", "currency_id")
        uah, eur = cls.env.ref("base.UAH"), cls.env.ref("base.EUR")
        Rate = cls.env["res.currency.rate"]
        Rate.search([("currency_id", "in", (uah | eur).ids)]).unlink()
        cls.rates = Rate.create(
            [
                {"currency_id": uah.id, "name": "2026-10-10", "rate": 40.0},
                {"currency_id": eur.id, "name": "2026-10-12", "rate": 1.0},
            ]
        )
        # Entered on the 14th, whatever day they are for
        cls.env.cr.execute(
            "UPDATE res_currency_rate SET create_date = %s WHERE id IN %s",
            (datetime(2026, 10, 14, 8, 0), tuple(cls.rates.ids)),
        )
        cls.env.invalidate_all()

    def _rates(self, **values):
        return self.Widget.create(
            {
                "name": "Rates by day",
                "model_id": self.rate_model.id,
                "domain": f"[('id', 'in', {self.rates.ids})]",
                **values,
            }
        )

    def _chart(self, **values):
        return self._rates(
            **{
                "widget_type": "chart",
                "chart_type": "bar",
                "x_axis_field_id": self.rate_day.id,
                "x_axis_interval": "day",
                "y_axis_aggregation": "count",
                **values,
            }
        )

    def _pivot(self, dimensions, **values):
        return self._rates(
            widget_type="table",
            table_mode="pivot",
            pivot_dimension_ids=[
                Command.create({"sequence": index, **dimension})
                for index, dimension in enumerate(dimensions)
            ],
            pivot_measure_ids=[Command.create({"aggregation": "count"})],
            **values,
        )

    def test_a_chart_shows_every_day_of_its_period_up_to_today(self):
        chart = self._chart(date_field_id=self.rate_day.id, period_type="this_month")

        data = chart.get_widget_data()
        chart.show_empty_dates = False

        self.assertEqual(data["labels"], days(*range(1, 16)))
        self.assertEqual(
            data["datasets"][0]["data"],
            [1 if day in (10, 12) else 0 for day in range(1, 16)],
        )
        self.assertEqual(chart.get_widget_data()["labels"], days(10, 12))

    def test_a_period_without_records_still_shows_its_days(self):
        september = days(*range(1, 31), month="Sep")
        period = {"date_field_id": self.rate_day.id, "period_type": "last_month"}
        by_day = {"field_id": self.rate_day.id, "date_granularity": "day"}

        chart = self._chart(**period).get_widget_data()
        pivot = self._pivot(
            [by_day], pivot_col_field_id=self.rate_currency.id, **period
        ).get_widget_data()

        self.assertEqual(chart["labels"], september)
        self.assertEqual(chart["datasets"][0]["data"], [0] * 30)
        self.assertEqual([row["row_labels"][0] for row in pivot["rows"]], september)

    def test_a_period_too_long_to_read_day_by_day_shows_the_days_found(self):
        chart = self._chart(
            date_field_id=self.rate_day.id,
            period_type="custom",
            custom_start_date="2023-01-01 00:00:00",
            custom_end_date="2026-10-16 00:00:00",
        )

        self.assertEqual(chart.get_widget_data()["labels"], days(10, 12))

    def test_a_year_typed_without_its_thousands_leaves_the_days_as_found(self):
        typo = self.env["res.currency.rate"].create(
            {"currency_id": self.env.ref("base.USD").id, "name": "2026-05-01"}
        )
        self.env.cr.execute(
            "UPDATE res_currency_rate SET name = '0202-05-01' WHERE id = %s",
            (typo.id,),
        )
        self.env.invalidate_all()
        chart = self._chart(domain=f"[('id', 'in', {(self.rates | typo).ids})]")

        data = chart.get_widget_data()

        self.assertEqual(data["labels"][1:], days(10, 12))
        self.assertEqual(data["datasets"][0]["data"], [1, 1, 1])

    def test_grouped_by_another_date_a_chart_spans_the_period_and_the_dates_found(
        self,
    ):
        """The period filters the rates by when they were entered, the 14th:
        the days they are for lie before it."""
        chart = self._chart(
            date_field_id=self.env["ir.model.fields"]
            ._get("res.currency.rate", "create_date")
            .id,
            period_type="yesterday",
        )

        self.assertEqual(chart.get_widget_data()["labels"], days(10, 11, 12, 13, 14))

    def test_a_day_without_records_is_zero_in_every_series(self):
        data = self._chart(series_field_id=self.rate_currency.id).get_widget_data()

        self.assertEqual(data["labels"], days(10, 11, 12))
        self.assertEqual(
            {dataset["label"]: dataset["data"] for dataset in data["datasets"]},
            {"UAH": [1, 0, 0], "EUR": [0, 0, 1]},
        )

    def test_bars_side_by_side_show_every_day_of_a_date_series(self):
        def series(**values):
            data = self._chart(
                x_axis_field_id=self.rate_currency.id,
                x_axis_interval=False,
                series_field_id=self.rate_day.id,
                series_interval="day",
                **values,
            ).get_widget_data()
            return {dataset["label"]: dataset["data"] for dataset in data["datasets"]}

        side_by_side = series()

        self.assertEqual(list(side_by_side), days(10, 11, 12))
        self.assertEqual(side_by_side["11 Oct 2026"], [0, 0])
        self.assertEqual(list(series(show_stacked=True)), days(10, 12))

    def test_a_pivot_fills_its_date_columns_and_its_only_date_row(self):
        by_day = {"field_id": self.rate_day.id, "date_granularity": "day"}
        by_currency = {"field_id": self.rate_currency.id}

        columns = self._pivot(
            [by_currency],
            pivot_col_field_id=self.rate_day.id,
            pivot_col_date_granularity="day",
        ).get_widget_data()
        rows = self._pivot([by_day]).get_widget_data()
        nested = self._pivot([by_currency, by_day]).get_widget_data()

        self.assertEqual(
            [header[0] for header in columns["col_headers"]], days(10, 11, 12)
        )
        self.assertEqual(
            [row["row_labels"][0] for row in rows["rows"]], days(10, 11, 12)
        )
        self.assertEqual([row["cells"] for row in rows["rows"]], [[1], [0], [1]])
        # Under each currency, only the day it has a rate on
        self.assertEqual(
            sorted(
                row["row_labels"][1]
                for row in nested["rows"]
                if not row["hierarchy_meta"]["is_subtotal"]
            ),
            days(10, 12),
        )

    def test_a_pivot_without_rows_is_zero_over_a_period_without_records(self):
        pivot = self._pivot(
            [],
            pivot_col_field_id=self.rate_day.id,
            pivot_col_date_granularity="day",
            date_field_id=self.rate_day.id,
            period_type="last_month",
        )

        data = pivot.get_widget_data()

        self.assertEqual(
            [header[0] for header in data["col_headers"]],
            days(*range(1, 31), month="Sep"),
        )
        self.assertEqual([row["cells"] for row in data["rows"]], [[0] * 30])

    def test_a_drill_down_opens_the_records_of_the_day_clicked(self):
        """By the day in the user's timezone: in Kyiv, 22:30 UTC is the next
        day."""
        partners = self.env["res.partner"].create(
            [{"name": "On the 12th"}, {"name": "On the 13th"}, {"name": "On the 9th"}]
        )
        for partner, moment in zip(
            partners,
            (
                datetime(2026, 10, 11, 22, 30),
                datetime(2026, 10, 12, 21, 30),
                datetime(2026, 10, 9, 10, 0),
            ),
            strict=True,
        ):
            self.env.cr.execute(
                "UPDATE res_partner SET create_date = %s WHERE id = %s",
                (moment, partner.id),
            )
        self.env.invalidate_all()
        chart = self.Widget.create(
            {
                "name": "Partners by day",
                "widget_type": "chart",
                "chart_type": "line",
                "model_id": self.partner_model.id,
                "domain": f"[('id', 'in', {partners.ids})]",
                "x_axis_field_id": self.field_create_date.id,
                "x_axis_interval": "day",
                "y_axis_aggregation": "count",
            }
        )

        data = chart.get_widget_data()

        def opened(day):
            value = data["raw_x_values"][data["labels"].index(day)]
            action = chart.dashboard_drilldown({"x_value": value})
            return self.env["res.partner"].search(action["domain"])

        self.assertEqual(data["labels"], days(9, 10, 11, 12, 13))
        self.assertEqual(opened("12 Oct 2026"), partners[0])
        self.assertFalse(opened("11 Oct 2026"))

    def test_a_drill_down_into_the_records_without_a_date_opens_those_only(self):
        mails = self.env["mail.mail"].create(
            [
                {"subject": "Scheduled", "scheduled_date": datetime(2026, 10, 12, 10)},
                {"subject": "Not scheduled"},
            ]
        )
        chart = self.Widget.create(
            {
                "name": "Mails by day",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": self.env["ir.model"]._get("mail.mail").id,
                "domain": f"[('id', 'in', {mails.ids})]",
                "x_axis_field_id": self.env["ir.model.fields"]
                ._get("mail.mail", "scheduled_date")
                .id,
                "x_axis_interval": "day",
                "y_axis_aggregation": "count",
            }
        )
        data = chart.get_widget_data()
        not_set = data["raw_x_values"][data["labels"].index("Not set")]

        action = chart.dashboard_drilldown({"x_value": not_set})

        self.assertEqual(self.env["mail.mail"].search(action["domain"]), mails[1])

    def test_a_pivot_drill_down_opens_the_records_of_the_date_clicked(self):
        pivot = self._pivot([{"field_id": self.rate_day.id, "date_granularity": "day"}])

        row = pivot.get_widget_data()["rows"][-1]
        action = pivot.dashboard_drilldown({"row_values": row["raw_values"]})

        self.assertEqual(
            self.env["res.currency.rate"].search(action["domain"]), self.rates[1]
        )
