"""A pivot measure compared with another period: that period's figure, the
difference from it, or the percentage it changed by, beside the figures of
the period the table shows."""

from datetime import date, datetime

from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import DatavizTestCase


def dashboard_period(start, end):
    """The context of a dashboard showing the days from ``start`` to ``end``,
    in UTC."""
    return {
        "dashboard_period": "custom",
        "dashboard_filter_type": "date",
        "dashboard_custom_start": datetime.combine(start, datetime.min.time()),
        "dashboard_custom_end": datetime.combine(end, datetime.min.time()),
        "tz": "UTC",
    }


# Monday to Sunday; the week before runs from 30 November
WEEK = dashboard_period(date(2026, 12, 7), date(2026, 12, 13))


@tagged("post_install", "-at_install")
class TestPivotComparison(DatavizTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        fields_of = cls.env["ir.model.fields"]
        cls.rate_model = cls.env["ir.model"]._get("res.currency.rate")
        cls.field_date = fields_of._get("res.currency.rate", "name")
        cls.field_rate = fields_of._get("res.currency.rate", "rate")
        cls.field_currency = fields_of._get("res.currency.rate", "currency_id")
        cls.field_company = fields_of._get("res.currency.rate", "company_id")
        currencies = (
            cls.env["res.currency"]
            .with_context(active_test=False)
            .search([("name", "in", ["EUR", "PLN", "UAH", "USD"])])
        )
        # All active, the rows go by name
        currencies.active = True
        eur, pln, uah, usd = (
            currencies.filtered(lambda currency, name=name: currency.name == name)
            for name in ["EUR", "PLN", "UAH", "USD"]
        )
        cls.company = cls.env.company
        cls.rates = cls.env["res.currency.rate"].create(
            [
                {
                    "currency_id": currency.id,
                    "name": day,
                    "rate": rate,
                    "company_id": company.id if company else False,
                }
                for currency, day, rate, company in [
                    # The week shown
                    (eur, date(2026, 12, 8), 10, cls.company),
                    (eur, date(2026, 12, 9), 20, None),
                    (eur, date(2026, 12, 10), 30, cls.company),
                    (uah, date(2026, 12, 8), 4, None),
                    (usd, date(2026, 12, 10), 3, cls.company),
                    # The week before
                    (eur, date(2026, 12, 1), 6, cls.company),
                    (uah, date(2026, 12, 1), 2, cls.company),
                    (uah, date(2026, 12, 2), 4, cls.company),
                    (pln, date(2026, 12, 3), 1, None),
                    # Further back: in November, on the last day of October,
                    # and a year before
                    (eur, date(2026, 11, 15), 8, cls.company),
                    (eur, date(2026, 10, 31), 7, cls.company),
                    (eur, date(2025, 12, 9), 50, cls.company),
                ]
            ]
        )
        cls.eur = eur

    def _pivot(self, measures, rows=None, **values):
        """A pivot of the rates by their date, a row per currency unless
        ``rows`` names another field; no row totals, which would repeat the
        figures."""
        return self.env["mystic.dashboard.widget"].create(
            {
                "name": "Rates",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": self.rate_model.id,
                "date_field_id": self.field_date.id,
                "domain": f"[('id', 'in', {self.rates.ids})]",
                "pivot_show_row_totals": False,
                "pivot_dimension_ids": [
                    Command.create({"field_id": (rows or self.field_currency).id})
                ],
                "pivot_measure_ids": [
                    Command.create({"sequence": index, **measure})
                    for index, measure in enumerate(measures)
                ],
                **values,
            }
        )

    def _table(self, data):
        """The figures of each row by its label, and ``Total``: the column
        totals."""
        table = {row["row_labels"][0]: row["cells"] for row in data["rows"]}
        table["Total"] = data["col_totals"]
        return table

    def test_a_week_against_the_week_before(self):
        """PLN has rates the week before only, USD this week only. A total
        compares the totals: the % change of 5 rates against 4, the
        difference of the average of all the rates of each week."""
        widget = self._pivot(
            [
                {"aggregation": "count"},
                {"aggregation": "count", "comparison": "previous"},
                {"aggregation": "count", "comparison": "change"},
                {
                    "aggregation": "avg",
                    "field_id": self.field_rate.id,
                    "comparison": "difference",
                },
            ]
        ).with_context(**WEEK)

        data = widget.get_widget_data()

        self.assertEqual(
            self._table(data),
            {
                "EUR": [3, 1, 200.0, 14.0],
                "PLN": [0, 1, -100.0, -1.0],
                "UAH": [1, 2, -50.0, 1.0],
                "USD": [1, 0, None, 3.0],
                "Total": [5, 4, 25.0, 10.15],
            },
        )
        # A row the week before brought sits where its name puts it
        self.assertEqual(
            [row["row_labels"][0] for row in data["rows"]],
            ["EUR", "PLN", "UAH", "USD"],
        )
        self.assertEqual(
            data["measure_labels"],
            [
                "Count",
                "Count (previous period)",
                "Count (% change from previous period)",
                "Average: Technical Rate (difference from previous period)",
            ],
        )

    def test_without_row_dimensions_the_periods_compare_as_a_whole(self):
        """5 rates against the 4 of the week before."""
        widget = self._pivot(
            [
                {"aggregation": "count"},
                {"aggregation": "count", "comparison": "previous"},
                {"aggregation": "count", "comparison": "change"},
            ],
            pivot_dimension_ids=False,
        ).with_context(**WEEK)

        self.assertEqual(widget.get_widget_data()["rows"][0]["cells"], [5, 4, 25.0])

    def test_a_change_from_nothing_is_blank(self):
        """By currency and company: PLN has no rate for the company in either
        week, USD none for no company; EUR has one for no company this week
        only. None of them changed by a percentage."""
        widget = self._pivot(
            [{"aggregation": "count", "comparison": "change"}],
            pivot_col_field_id=self.field_company.id,
        ).with_context(**WEEK)

        data = widget.get_widget_data()

        columns = [header[0] for header in data["col_headers"]]
        table = {
            row["row_labels"][0]: dict(zip(columns, row["cells"], strict=True))
            for row in data["rows"]
        }
        table["Total"] = dict(zip(columns, data["col_totals"], strict=True))
        company = self.company.name
        self.assertEqual(
            table,
            {
                "EUR": {company: 100.0, "Not set": None},
                "PLN": {company: None, "Not set": -100.0},
                "UAH": {company: -100.0, "Not set": None},
                "USD": {company: None, "Not set": None},
                "Total": {company: 0.0, "Not set": 100.0},
            },
        )

    def test_a_distinct_count_compares_the_values_counted_in_each_period(self):
        """The currencies with a rate: this week EUR and USD for the company,
        EUR and UAH for none, three in all; the week before EUR and UAH, and
        PLN, three again. The total's difference is 0, not the rows' sum."""
        widget = self._pivot(
            [
                {
                    "aggregation": "count_distinct",
                    "field_id": self.field_currency.id,
                    "comparison": comparison,
                }
                for comparison in ["previous", "difference"]
            ],
            rows=self.field_company,
        ).with_context(**WEEK)

        data = widget.get_widget_data()

        self.assertEqual(
            self._table(data),
            {self.company.name: [2, 0], "Not set": [1, 1], "Total": [3, 0]},
        )

    def test_a_measure_compares_with_the_mystic_period_it_names(self):
        """On December: with no period named, or one in calendar months,
        November; a previous period as long, the 31 days from 31 October; a
        year earlier, December 2025."""
        Period = self.env["mystic.period"]
        calendar = Period.create({"kind": "previous", "calendar_months": True})
        as_long = Period.create({"kind": "previous"})
        year = Period.create({"kind": "shifted", "span": 1, "unit": "year"})
        widget = self._pivot(
            [
                {
                    "aggregation": "count",
                    "comparison": "previous",
                    "comparison_period_id": period_id,
                }
                for period_id in [False, calendar.id, as_long.id, year.id]
            ]
        ).with_context(**dashboard_period(date(2026, 12, 1), date(2026, 12, 31)))

        data = widget.get_widget_data()

        self.assertEqual(
            self._table(data),
            {
                "EUR": [1, 1, 2, 1],
                "PLN": [0, 0, 0, 0],
                "UAH": [0, 0, 0, 0],
                "USD": [0, 0, 0, 0],
                "Total": [1, 1, 2, 1],
            },
        )

    def test_a_compared_figure_opens_the_records_it_is_read_from(self):
        """The previous week's figure opens the previous week's rates; a
        change, both weeks'."""
        widget = self._pivot(
            [
                {"aggregation": "count", "comparison": "previous"},
                {"aggregation": "count", "comparison": "change"},
            ]
        ).with_context(**WEEK)
        eur_row = next(
            row
            for row in widget.get_widget_data()["rows"]
            if row["row_labels"] == ["EUR"]
        )
        Rate = self.env["res.currency.rate"]

        for measure_idx, days in [
            (0, [date(2026, 12, 1)]),
            (
                1,
                [
                    date(2026, 12, 1),
                    date(2026, 12, 8),
                    date(2026, 12, 9),
                    date(2026, 12, 10),
                ],
            ),
        ]:
            with self.subTest(measure_idx=measure_idx):
                action = widget.dashboard_drilldown(
                    {"row_values": eur_row["raw_values"], "measure_idx": measure_idx}
                )
                self.assertEqual(
                    sorted(Rate.search(action["domain"]).mapped("name")), days
                )

    def test_a_comparison_needs_a_table_it_can_line_up(self):
        """Without a date field there is no period to compare with; grouped
        by that date, the other period's days would be rows and columns of
        their own; a difference or a change is no share of a total."""
        difference = {"aggregation": "count", "comparison": "difference"}
        for case, measure, values in [
            ("no date field", difference, {"date_field_id": False}),
            ("a row on the date", difference, {"rows": self.field_date}),
            (
                "the column on the date",
                difference,
                {"pivot_col_field_id": self.field_date.id},
            ),
            (
                "a share of a difference",
                {**difference, "show_values_as": "pct_col"},
                {},
            ),
        ]:
            with self.subTest(case=case), self.assertRaises(ValidationError):
                self._pivot([measure], **values)

    def test_a_preview_says_why_it_cannot_compare(self):
        """The form's preview saves nothing, so no constraint runs before it
        draws: it answers with what the save would refuse."""
        for case, date_field, row, message in [
            ("no date field", False, self.field_currency, "needs the widget's date"),
            ("a row on the date", self.field_date.id, self.field_date, "cannot group"),
        ]:
            with self.subTest(case=case):
                preview = self.env["mystic.dashboard.widget"].dashboard_preview(
                    {
                        "widget_type": "table",
                        "table_mode": "pivot",
                        "model_id": self.rate_model.id,
                        "date_field_id": date_field,
                        "period_type": "this_month",
                        "pivot_dimension_ids": [Command.create({"field_id": row.id})],
                        "pivot_measure_ids": [
                            Command.create(
                                {"aggregation": "count", "comparison": "difference"}
                            )
                        ],
                    }
                )
                self.assertIn(message, preview.get("error", ""))
