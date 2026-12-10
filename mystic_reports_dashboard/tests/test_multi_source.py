from datetime import date, datetime

from freezegun import freeze_time

from odoo import Command
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestMultiSource(TransactionCase):
    """A multi-source chart lines its sources up by period, in time order,
    and drills into the period clicked."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz="Europe/Kyiv"))
        fields = cls.env["ir.model.fields"]
        eur = cls.env.ref("base.EUR")
        cls.rates = cls.env["res.currency.rate"].create(
            [
                {"currency_id": eur.id, "name": day, "rate": 1.0}
                for day in (date(2026, 4, 10), date(2026, 2, 10), date(2026, 2, 20))
            ]
        )
        # Created at 00:30 and at 23:30 Kyiv time, either side of February's
        # start
        cls.partners = cls.env["res.partner"].create(
            [{"name": "February"}, {"name": "January"}]
        )
        for partner, moment in zip(
            cls.partners,
            (datetime(2026, 1, 31, 22, 30), datetime(2026, 1, 31, 21, 30)),
            strict=True,
        ):
            cls.env.cr.execute(
                "UPDATE res_partner SET create_date = %s WHERE id = %s",
                (moment, partner.id),
            )
        cls.env.invalidate_all()
        cls.widget = cls.env["mystic.dashboard.multi.widget"].create(
            {
                "name": "Rates and partners",
                "x_axis_interval": "month",
                "data_source_ids": [
                    Command.create(
                        {
                            "label": "Rates",
                            "sequence": 1,
                            "model_id": cls.env["ir.model"]
                            ._get("res.currency.rate")
                            .id,
                            "date_field_id": fields._get(
                                "res.currency.rate", "name"
                            ).id,
                            "domain": f"[('id', 'in', {cls.rates.ids})]",
                        }
                    ),
                    Command.create(
                        {
                            "label": "Partners",
                            "sequence": 2,
                            "model_id": cls.env["ir.model"]._get("res.partner").id,
                            "date_field_id": fields._get(
                                "res.partner", "create_date"
                            ).id,
                            "domain": f"[('id', 'in', {cls.partners.ids})]",
                        }
                    ),
                ],
            }
        )
        cls.partner_source = cls.widget.data_source_ids.filtered(
            lambda source: source.label == "Partners"
        )

    def _one_source_widget(self, records, date_field):
        """A widget of months with one source: the records, by the date
        field."""
        model = self.env["ir.model"]._get(records._name)
        return self.env["mystic.dashboard.multi.widget"].create(
            {
                "name": "One source",
                "x_axis_interval": "month",
                "data_source_ids": [
                    Command.create(
                        {
                            "label": "Records",
                            "model_id": model.id,
                            "date_field_id": self.env["ir.model.fields"]
                            ._get(records._name, date_field)
                            .id,
                            "domain": f"[('id', 'in', {records.ids})]",
                        }
                    )
                ],
            }
        )

    def test_sources_line_up_by_period_in_time_order(self):
        """A date field and a datetime field read in the user's timezone
        meet in the same months; a month between them without records is
        shown too."""
        data = self.widget.get_widget_data()

        self.assertEqual(
            data["labels"],
            ["January 2026", "February 2026", "March 2026", "April 2026"],
        )
        self.assertEqual(
            [dataset["data"] for dataset in data["datasets"]],
            [[0, 2, 0, 1], [1, 1, 0, 0]],
        )

    def test_sources_naming_the_same_axis_share_its_scale(self):
        """An axis is its side and its label, spaces around the label
        aside: a source naming another has an axis of its own."""
        rates = self.widget.data_source_ids - self.partner_source
        rates.write({"y_axis_position": "left", "y_axis_label": "Count"})
        self.partner_source.write(
            {"y_axis_position": "left", "y_axis_label": " Count "}
        )
        for sequence, side, label in (
            (3, "right", "Count"),
            (4, "left", False),
            (5, "left", "  "),
        ):
            self.partner_source.copy(
                {
                    "label": f"Partners {sequence}",
                    "sequence": sequence,
                    "y_axis_position": side,
                    "y_axis_label": label,
                }
            )

        data = self.widget.get_widget_data()

        self.assertEqual(
            data["axes"],
            [
                {"id": "y", "position": "left", "label": "Count"},
                {"id": "y1", "position": "right", "label": "Count"},
                {"id": "y2", "position": "left", "label": ""},
            ],
        )
        self.assertEqual(
            [dataset["yAxisID"] for dataset in data["datasets"]],
            ["y", "y", "y1", "y2", "y2"],
        )

    def test_a_drill_down_opens_the_period_clicked(self):
        action = self.widget.dashboard_drilldown(
            {
                "source_id": self.partner_source.id,
                "x_value": "2026-02-01",
                "x_label": "February 2026",
            }
        )

        self.assertEqual(
            self.env["res.partner"].search(action["domain"]), self.partners[0]
        )
        self.assertEqual(action["name"], "Partners - February 2026")

    def test_a_source_counts_only_the_records_of_all_its_filters(self):
        """The January partner is left out: its month goes with it."""
        self.partner_source.filter_ids = self.env["mystic.filter"].create(
            {
                "name": "February",
                "model_id": self.partner_source.model_id.id,
                "domain": "[('name', '=', 'February')]",
            }
        )

        data = self.widget.get_widget_data()

        self.assertEqual(data["labels"], ["February 2026", "March 2026", "April 2026"])
        self.assertEqual(
            [dataset["data"] for dataset in data["datasets"]], [[2, 0, 1], [1, 0, 0]]
        )

    @freeze_time("2026-04-20 10:00:00")
    def test_the_dashboard_period_bounds_the_chart_and_its_drill_down(self):
        """From 15 February: the rate of the 10th and both partners are left
        out. The months of the period are shown up to today's."""
        widget = self.widget.with_context(
            dashboard_period="custom",
            # Kyiv midnights, 15.02 to 01.06
            dashboard_custom_start=datetime(2026, 2, 14, 22, 0),
            dashboard_custom_end=datetime(2026, 5, 31, 21, 0),
            dashboard_filter_type="date",
        )
        rates = self.widget.data_source_ids - self.partner_source

        data = widget.get_widget_data()
        action = widget.dashboard_drilldown(
            {"source_id": rates.id, "x_value": "2026-02-01"}
        )

        self.assertEqual(data["labels"], ["February 2026", "March 2026", "April 2026"])
        self.assertEqual(
            [dataset["data"] for dataset in data["datasets"]],
            [[1, 0, 1], [0, 0, 0]],
        )
        self.assertEqual(
            self.env["res.currency.rate"].search(action["domain"]), self.rates[2]
        )

    @freeze_time("2026-02-25 10:00:00")
    def test_the_months_run_on_to_a_record_dated_after_today(self):
        """Today is in February, and the period holds a rate of April's."""
        widget = self.widget.with_context(
            dashboard_period="custom",
            # Kyiv midnights, 15.02 to 01.06
            dashboard_custom_start=datetime(2026, 2, 14, 22, 0),
            dashboard_custom_end=datetime(2026, 5, 31, 21, 0),
            dashboard_filter_type="date",
        )

        data = widget.get_widget_data()

        self.assertEqual(data["labels"], ["February 2026", "March 2026", "April 2026"])
        self.assertEqual(data["datasets"][0]["data"], [1, 0, 1])

    @freeze_time("2026-10-15 10:00:00")
    def test_a_period_without_records_still_shows_its_months(self):
        widget = self.widget.with_context(
            dashboard_period="custom",
            # Kyiv dates, 01.06 to 31.08
            dashboard_custom_start=datetime(2026, 5, 31, 21, 0),
            dashboard_custom_end=datetime(2026, 8, 30, 21, 0),
            dashboard_filter_type="date",
        )

        data = widget.get_widget_data()

        self.assertEqual(data["labels"], ["June 2026", "July 2026", "August 2026"])
        self.assertEqual(
            [dataset["data"] for dataset in data["datasets"]], [[0, 0, 0], [0, 0, 0]]
        )

    @freeze_time("2026-10-15 10:00:00")
    def test_a_source_leaving_out_empty_dates_has_no_value_for_them(self):
        """The partners have no figure for March and April, which the period
        and the rates put on the chart; the rates still count zero."""
        self.partner_source.empty_dates = "gap"
        widget = self.widget.with_context(
            dashboard_period="custom",
            # Kyiv dates, 01.01 to 30.04
            dashboard_custom_start=datetime(2025, 12, 31, 22, 0),
            dashboard_custom_end=datetime(2026, 4, 29, 21, 0),
            dashboard_filter_type="date",
        )

        data = widget.get_widget_data()

        self.assertEqual(
            data["labels"],
            ["January 2026", "February 2026", "March 2026", "April 2026"],
        )
        rates, partners = data["datasets"]
        self.assertEqual(rates["data"], [0, 2, 0, 1])
        self.assertEqual(partners["data"], [1, 1, None, None])
        self.assertTrue(partners["spanGaps"])
        self.assertFalse(rates["spanGaps"])

    @freeze_time("2026-03-10 10:00:00")
    def test_a_period_of_its_own_bounds_every_source(self):
        """Last month is February: its two rates and the partner made on its
        first night, without a dashboard period and whatever the dashboard's."""
        self.widget.write(
            {"override_dashboard_period": True, "period_type": "last_month"}
        )
        on_dashboard = self.widget.with_context(
            dashboard_period="custom",
            # Kyiv midnights, 01.04 to 01.05
            dashboard_custom_start=datetime(2026, 3, 31, 21, 0),
            dashboard_custom_end=datetime(2026, 4, 30, 21, 0),
            dashboard_filter_type="date",
        )

        for widget in (self.widget, on_dashboard):
            data = widget.get_widget_data()
            self.assertEqual(data["labels"], ["February 2026"])
            self.assertEqual(
                [dataset["data"] for dataset in data["datasets"]], [[2], [1]]
            )

    @freeze_time("2026-04-20 10:00:00")
    def test_a_mystic_period_of_its_own_is_anchored_on_the_dashboard_s(self):
        """The dashboard's March shifted back a month is February: in the
        chart, in its drill-down and in the title's placeholders."""
        shifted = self.env["mystic.period"].create(
            {"name": "Month before", "kind": "shifted", "span": 1, "unit": "month"}
        )
        self.widget.write(
            {
                "override_dashboard_period": True,
                "period_type": "mystic_period",
                "mystic_period_id": shifted.id,
            }
        )
        widget = self.widget.with_context(
            dashboard_period="custom",
            # Kyiv dates, 01.03 to 31.03 (summer time from the 29th)
            dashboard_custom_start=datetime(2026, 2, 28, 22, 0),
            dashboard_custom_end=datetime(2026, 3, 30, 21, 0),
            dashboard_filter_type="date",
        )
        rates = self.widget.data_source_ids - self.partner_source

        data = widget.get_widget_data()
        action = widget.dashboard_drilldown(
            {"source_id": rates.id, "x_value": "2026-02-01"}
        )
        values = widget._dashboard_placeholder_values(self.env["mystic.dashboard"])

        self.assertEqual(data["labels"], ["February 2026"])
        self.assertEqual([dataset["data"] for dataset in data["datasets"]], [[2], [1]])
        self.assertEqual(
            self.env["res.currency.rate"].search(action["domain"]), self.rates[1:]
        )
        self.assertEqual(
            [values["period_label"], values["start_date"], values["end_date"]],
            ["Month before", "02/01/2026", "02/28/2026"],
        )

    def test_without_the_dates_of_no_records_only_the_months_found_are_shown(self):
        self.widget.show_empty_dates = False

        data = self.widget.get_widget_data()

        self.assertEqual(
            data["labels"], ["January 2026", "February 2026", "April 2026"]
        )
        self.assertEqual(
            [dataset["data"] for dataset in data["datasets"]], [[0, 2, 1], [1, 1, 0]]
        )

    def test_the_months_are_the_user_s_when_the_context_names_no_timezone(self):
        """As where nothing gives the context a timezone: the user's own. A
        New York evening that is February in UTC is January's, and the month
        filled in between is labelled as those found are."""
        self.env.user.tz = "America/New_York"
        partners = self.env["res.partner"].create(
            [{"name": "15 January"}, {"name": "31 January"}, {"name": "15 March"}]
        )
        for partner, moment in zip(
            partners,
            (
                datetime(2026, 1, 15, 17, 0),
                # 20:00 on 31 January in New York
                datetime(2026, 2, 1, 1, 0),
                datetime(2026, 3, 15, 16, 0),
            ),
            strict=True,
        ):
            self.env.cr.execute(
                "UPDATE res_partner SET create_date = %s WHERE id = %s",
                (moment, partner.id),
            )
        self.env.invalidate_all()
        widget = self._one_source_widget(partners, "create_date")

        data = widget.with_context(tz=False).get_widget_data()

        self.assertEqual(
            data["labels"], ["January 2026", "February 2026", "March 2026"]
        )
        self.assertEqual(data["datasets"][0]["data"], [2, 0, 1])

    def test_records_without_a_date_are_left_out(self):
        mails = self.env["mail.mail"].create(
            [
                {"subject": "Scheduled", "scheduled_date": datetime(2026, 3, 10, 10)},
                {"subject": "Not scheduled"},
            ]
        )
        widget = self._one_source_widget(mails, "scheduled_date")

        data = widget.get_widget_data()

        self.assertEqual(data["labels"], ["March 2026"])
        self.assertEqual(data["datasets"][0]["data"], [1])
