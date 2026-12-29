"""A Big Number widget: one figure of a model's records, compared with
another period and judged against thresholds."""

from datetime import date, datetime

from freezegun import freeze_time

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import DatavizTestCase

DECEMBER = {
    "dashboard_period": "custom",
    "dashboard_filter_type": "date",
    "dashboard_custom_start": datetime(2026, 12, 1),
    "dashboard_custom_end": datetime(2026, 12, 31),
    "tz": "UTC",
}


@tagged("post_install", "-at_install")
class TestNumberWidget(DatavizTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        fields_of = cls.env["ir.model.fields"]
        cls.rate_model = cls.env["ir.model"]._get("res.currency.rate")
        cls.field_date = fields_of._get("res.currency.rate", "name")
        cls.field_rate = fields_of._get("res.currency.rate", "rate")
        cls.field_currency = fields_of._get("res.currency.rate", "currency_id")
        cls.eur = cls.env.ref("base.EUR")
        cls.usd = cls.env.ref("base.USD")
        cls.rates = cls.env["res.currency.rate"].create(
            [
                {"currency_id": currency.id, "name": day, "rate": rate}
                for currency, day, rate in [
                    # December, the month shown
                    (cls.eur, date(2026, 12, 2), 10),
                    (cls.eur, date(2026, 12, 9), 20),
                    (cls.usd, date(2026, 12, 10), 30),
                    # November up to its 10th, then after it
                    (cls.eur, date(2026, 11, 3), 10),
                    (cls.usd, date(2026, 11, 10), 40),
                    (cls.eur, date(2026, 11, 11), 1),
                    (cls.eur, date(2026, 11, 20), 1),
                    # A year before
                    (cls.eur, date(2025, 12, 5), 5),
                ]
            ]
        )

    def _widget(self, **values):
        return self.env["mystic.dashboard.widget"].create(
            {
                "name": "Rates",
                "widget_type": "number",
                "model_id": self.rate_model.id,
                "date_field_id": self.field_date.id,
                "domain": f"[('id', 'in', {self.rates.ids})]",
                **values,
            }
        )

    def _data(self, context=None, **values):
        return (
            self._widget(**values)
            .with_context(**(context or DECEMBER))
            .get_widget_data()
        )

    def test_the_figure_of_each_aggregation(self):
        for aggregation, values, figure in [
            ("count", {}, 3),
            ("sum", {"number_measure_id": self.field_rate.id}, 60),
            ("avg", {"number_measure_id": self.field_rate.id}, 20),
            ("min", {"number_measure_id": self.field_rate.id}, 10),
            ("max", {"number_measure_id": self.field_rate.id}, 30),
            ("count_distinct", {"number_measure_id": self.field_currency.id}, 2),
            ("share", {"number_condition": "[('rate', '>', 20)]"}, 100 / 3),
        ]:
            with self.subTest(aggregation=aggregation):
                data = self._data(number_aggregation=aggregation, **values)
                self.assertAlmostEqual(data["value"], figure)

    def test_no_records_are_no_average_but_a_count_of_zero(self):
        for aggregation, values, figure in [
            ("count", {}, 0),
            ("sum", {"number_measure_id": self.field_rate.id}, 0),
            ("avg", {"number_measure_id": self.field_rate.id}, None),
            ("min", {"number_measure_id": self.field_rate.id}, None),
            ("share", {"number_condition": "[('rate', '>', 20)]"}, None),
        ]:
            with self.subTest(aggregation=aggregation):
                data = self._data(
                    number_aggregation=aggregation,
                    domain="[('id', '=', 0)]",
                    number_comparison="difference",
                    number_better="higher",
                    number_highlight="thresholds",
                    number_warning=1,
                    **values,
                )
                self.assertEqual(data["value"], figure)
                self.assertEqual(
                    data["change"],
                    None if figure is None else {"value": 0, "trend": None},
                )
                self.assertEqual(data["status"], None if figure is None else "warning")

    @freeze_time("2026-12-10 14:00:00")
    def test_a_running_period_is_compared_up_to_the_same_point(self):
        """On 10 December, November up to its 10th, that day included: the
        rates have a date, no time."""
        data = self._data(number_comparison="change", number_better="higher")
        self.assertEqual((data["value"], data["compared"]["value"]), (3, 2))
        self.assertEqual(data["compared"]["days"], "Nov 1 – 10")
        self.assertEqual(data["change"], {"value": 50.0, "trend": "good"})

        whole = self._data(
            number_comparison="change",
            number_better="higher",
            number_same_point=False,
        )
        self.assertEqual(whole["compared"]["value"], 4)
        self.assertEqual(whole["compared"]["days"], "Nov 1 – 30")
        self.assertEqual(whole["change"], {"value": -25.0, "trend": "bad"})

    @freeze_time("2026-12-10 23:30:00")
    def test_the_same_point_is_in_the_users_time(self):
        """Already 11 December in Kyiv, so November's 11th counts too."""
        data = self._data(
            {**DECEMBER, "tz": "Europe/Kyiv"}, number_comparison="difference"
        )
        self.assertEqual(data["compared"]["value"], 3)

    @freeze_time("2026-12-10 14:00:00")
    def test_a_datetime_is_cut_at_the_moment(self):
        partners = self.env["res.partner"].create([{"name": n} for n in "abc"])
        for partner, moment in zip(
            partners,
            ["2026-12-10 09:00:00", "2026-11-10 13:59:00", "2026-11-10 14:01:00"],
            strict=True,
        ):
            self.env.cr.execute(
                "UPDATE res_partner SET create_date = %s WHERE id = %s",
                (moment, partner.id),
            )
        partners.invalidate_recordset()
        data = self._data(
            model_id=self.partner_model.id,
            date_field_id=self.field_create_date.id,
            domain=f"[('id', 'in', {partners.ids})]",
            number_comparison="difference",
        )
        self.assertEqual((data["value"], data["compared"]["value"]), (1, 1))

    @freeze_time("2026-12-29 14:52:00")
    def test_a_short_range_compared_in_part_of_a_day_tells_its_hours(self):
        def custom(start, end):
            return {
                "dashboard_period": "custom",
                "dashboard_filter_type": "datetime",
                "dashboard_custom_start": start,
                "dashboard_custom_end": end,
                "tz": "UTC",
            }

        on_a_datetime = {
            "model_id": self.partner_model.id,
            "date_field_id": self.field_create_date.id,
            "domain": "[]",
        }
        hours = custom(datetime(2026, 12, 28, 14), datetime(2026, 12, 28, 18))
        night = custom(datetime(2026, 12, 28, 8), datetime(2026, 12, 28, 20))
        today = {"dashboard_period": "today", "tz": "UTC"}
        for context, values, days in [
            (hours, on_a_datetime, "Dec 28, 10:00–14:00"),
            (night, on_a_datetime, "Dec 27 20:00 – Dec 28 08:00"),
            (today, on_a_datetime, "Dec 28, 00:00–14:52"),
            ({**today, "dashboard_period": "yesterday"}, on_a_datetime, "Dec 27"),
            # Hours say little of a month, and nothing of a date
            ({**DECEMBER, "tz": "UTC"}, on_a_datetime, "Nov 1 – 29"),
            (today, {}, "Dec 28"),
        ]:
            with self.subTest(days=days):
                data = self._data(context, number_comparison="difference", **values)
                self.assertEqual(data["compared"]["days"], days)

    @freeze_time("2027-02-01 10:00:00")
    def test_a_finished_period_is_compared_whole(self):
        data = self._data(number_comparison="difference", number_better="lower")
        self.assertEqual(data["compared"]["value"], 4)
        self.assertEqual(data["change"], {"value": -1, "trend": "good"})

        year = self.env["mystic.period"].create(
            {"kind": "shifted", "span": 1, "unit": "year"}
        )
        data = self._data(
            number_comparison="change", number_comparison_period_id=year.id
        )
        self.assertEqual(data["compared"]["value"], 1)
        self.assertEqual(data["compared"]["name"], year.name)
        # Another year than the one shown is said
        self.assertEqual(data["compared"]["days"], "Dec 1 – 31, 2025")
        # Neither better nor worse until the widget says which way is
        self.assertEqual(data["change"], {"value": 200.0, "trend": None})

    @freeze_time("2027-02-01 10:00:00")
    def test_no_percentage_from_zero_and_nothing_without_a_period(self):
        far = self.env["mystic.period"].create(
            {"kind": "shifted", "span": 9, "unit": "year"}
        )
        data = self._data(
            number_comparison="change", number_comparison_period_id=far.id
        )
        self.assertEqual((data["compared"]["value"], data["change"]), (0, None))

        # A range with no dates picked yet: the figure still stands
        data = self._data(
            {"dashboard_period": "custom", "tz": "UTC"}, number_comparison="change"
        )
        self.assertEqual(data["value"], 8)
        self.assertIsNone(data["compared"])

    @freeze_time("2026-12-10 14:00:00")
    def test_each_figure_opens_the_records_it_counts(self):
        widget = self._widget(
            number_aggregation="share",
            number_condition="[('rate', '>', 20)]",
            number_comparison="difference",
        )
        period = {
            "period": "custom",
            "filter_type": "date",
            "custom_start": "2026-12-01 00:00:00",
            "custom_end": "2026-12-31 00:00:00",
        }
        for figure, days in [
            ("shown", [date(2026, 12, 10)]),
            ("compared", [date(2026, 11, 10)]),
        ]:
            with self.subTest(figure=figure):
                action = widget.with_context(tz="UTC").dashboard_drilldown(
                    {"figure": figure}, period=period
                )
                opened = self.env["res.currency.rate"].search(action["domain"])
                self.assertEqual(opened.mapped("name"), days)

    def test_thresholds_give_a_status(self):
        for better, warning, critical, expected in [
            # The figure is 3; a figure on a threshold has not crossed it
            ("higher", 3, 2, "good"),
            ("higher", 4, 3, "warning"),
            ("higher", 5, 4, "critical"),
            ("higher", 4, 4, "critical"),
            ("lower", 3, 4, "good"),
            ("lower", 2, 3, "warning"),
            ("lower", 1, 2, "critical"),
        ]:
            with self.subTest(better=better, warning=warning, critical=critical):
                data = self._data(
                    number_better=better,
                    number_highlight="thresholds",
                    number_warning=warning,
                    number_critical=critical,
                )
                self.assertEqual(data["status"], expected)
        self.assertIsNone(self._data()["status"])

    @freeze_time("2027-02-01 10:00:00")
    def test_thresholds_on_the_change_are_on_its_percentage(self):
        """3 after 4, shown as the difference: -25%."""
        values = {
            "number_comparison": "difference",
            "number_better": "higher",
            "number_highlight": "thresholds",
            "number_highlight_on": "change",
            "number_warning": -10,
        }
        self.assertEqual(self._data(**values, number_critical=-30)["status"], "warning")
        self.assertEqual(
            self._data(**values, number_critical=-20)["status"], "critical"
        )

    def test_the_form_previews_an_unsaved_figure(self):
        data = self.env["mystic.dashboard.widget"].dashboard_preview(
            {
                "name": "Rates",
                "widget_type": "number",
                "model_id": self.rate_model.id,
                "domain": f"[('id', 'in', {self.rates.ids})]",
                "number_aggregation": "count_distinct",
                "number_measure_id": self.field_currency.id,
            }
        )
        self.assertEqual(data.get("value"), 2, data)

    def test_what_cannot_be_read_is_refused(self):
        thresholds = {"number_highlight": "thresholds", "number_better": "higher"}
        for values, message in [
            ({"number_aggregation": "sum"}, "needs a field"),
            ({"number_aggregation": "share"}, "needs a condition"),
            (
                {"number_aggregation": "share", "number_condition": "[('rate'"},
                "is not a domain",
            ),
            (
                {
                    "number_aggregation": "sum",
                    "number_measure_id": self.field_currency.id,
                },
                "cannot be used as a measure",
            ),
            (
                {
                    "number_aggregation": "count_distinct",
                    "number_measure_id": self.field_rate.id,
                },
                "counts the records a Many2one",
            ),
            (
                {"number_comparison": "change", "date_field_id": False},
                "date field",
            ),
            ({"number_highlight": "thresholds"}, "Which way is better"),
            ({**thresholds, "number_critical": 5}, "before the critical"),
            (
                {**thresholds, "number_better": "lower", "number_warning": 5},
                "before the critical",
            ),
            (
                {**thresholds, "number_highlight_on": "change"},
                "compare it with another period",
            ),
        ]:
            with self.subTest(values=values):
                with self.assertRaisesRegex(ValidationError, message):
                    self._widget(**values)
                if "number_measure_id" in values:
                    # The form offers no such field
                    continue
                # The form's preview says the same of the unsaved widget
                preview = self.env["mystic.dashboard.widget"].dashboard_preview(
                    {
                        "name": "Rates",
                        "widget_type": "number",
                        "model_id": self.rate_model.id,
                        "date_field_id": self.field_date.id,
                        **values,
                    }
                )
                self.assertRegex(preview.get("error", ""), message)
