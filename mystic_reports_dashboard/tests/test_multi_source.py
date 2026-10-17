# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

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
                "chart_type": "mixed",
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

    def test_a_drill_down_opens_the_period_clicked(self):
        action = self.widget.get_source_drilldown_action(
            self.partner_source.id, "2026-02-01", "February 2026"
        )

        self.assertEqual(
            self.env["res.partner"].search(action["domain"]), self.partners[0]
        )
        self.assertEqual(action["name"], "Partners - February 2026")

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
        action = widget.get_source_drilldown_action(rates.id, "2026-02-01")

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
