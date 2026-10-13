# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDataAccess(TransactionCase):
    """A widget shows a viewer what the viewer may see of its model, and
    nothing of a model they may not read: every path reads as the viewer."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        viewer_group = cls.env.ref(
            "mystic_reports_dashboard.group_mystic_dashboard_viewer"
        )
        cls.viewer = cls.env["res.users"].create(
            {
                "name": "Viewer",
                "login": "data_viewer",
                "groups_id": [(6, 0, [viewer_group.id])],
            }
        )
        ua, de, pl = (cls.env.ref(f"base.{c}") for c in ("ua", "de", "pl"))
        cls.partners = cls.env["res.partner"].create(
            [
                {"name": f"P{i}", "country_id": c.id}
                for i, c in enumerate([ua, ua, ua, de, de, pl])
            ]
        )
        # The viewer may see three Ukrainian partners and one German
        cls.allowed = cls.partners[:3] | cls.partners[3]
        cls.env["ir.rule"].create(
            {
                "name": "Some partners only",
                "model_id": cls.env["ir.model"]._get("res.partner").id,
                "groups": [(4, viewer_group.id)],
                "domain_force": f"[('id', 'in', {cls.allowed.ids})]",
            }
        )
        cls.dashboard = cls.env["mystic.dashboard"].create(
            {"name": "Partners", "visibility": "public"}
        )
        fields = cls.env["ir.model.fields"]
        Widget = cls.env["mystic.dashboard.widget"].with_context(
            default_dashboard_id=cls.dashboard.id
        )
        partner = {
            "model_id": cls.env["ir.model"]._get("res.partner").id,
            "model_name": "res.partner",
            "domain": f"[('id', 'in', {cls.partners.ids})]",
        }
        cls.chart = Widget.create(
            {
                **partner,
                "name": "By country",
                "widget_type": "chart",
                "chart_type": "bar",
                "x_axis_field_id": fields._get("res.partner", "country_id").id,
                "y_axis_aggregation": "count",
            }
        )
        cls.table = Widget.create(
            {
                **partner,
                "name": "List",
                "widget_type": "table",
                "table_mode": "simple",
                "max_records": 0,
                "table_field_ids": [
                    (0, 0, {"field_id": fields._get("res.partner", "name").id})
                ],
            }
        )
        cls.multi = (
            cls.env["mystic.dashboard.multi.widget"]
            .with_context(default_dashboard_id=cls.dashboard.id)
            .create(
                {
                    "name": "Over time",
                    "chart_type": "mixed",
                    "x_axis_interval": "year",
                    "data_source_ids": [
                        Command.create(
                            {
                                "label": "Partners",
                                "model_id": partner["model_id"],
                                "date_field_id": fields._get(
                                    "res.partner", "create_date"
                                ).id,
                                "domain": partner["domain"],
                            }
                        )
                    ],
                }
            )
        )
        # A model the viewer may not read at all
        cls.crons = Widget.create(
            {
                "name": "Crons",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": cls.env["ir.model"]._get("ir.cron").id,
                "model_name": "ir.cron",
                "x_axis_field_id": fields._get("ir.cron", "interval_type").id,
                "y_axis_aggregation": "count",
            }
        )

    def test_a_multi_source_chart_counts_what_the_viewer_may_see(self):
        multi = self.multi.with_user(self.viewer)

        data = multi.get_widget_data()
        drilldown = multi.get_source_drilldown_action(
            self.multi.data_source_ids.id, data["datasets"][0]["raw_x_values"][0]
        )

        self.assertEqual(data["datasets"][0]["data"], [4])
        # The source's records of the period; the rule keeps the viewer's
        self.assertEqual(self.env["res.partner"].search_count(drilldown["domain"]), 6)

    def test_a_chart_counts_what_the_viewer_may_see(self):
        data = self.chart.with_user(self.viewer).get_widget_data()

        self.assertEqual(data["labels"], ["Germany", "Ukraine"])
        self.assertEqual(data["datasets"][0]["data"], [1, 3])

    def test_a_table_lists_what_the_viewer_may_see(self):
        rows = self.table.with_user(self.viewer).get_widget_data()["rows"]

        self.assertEqual(len(rows), 4)

    def test_the_dataset_and_the_drill_down_open_on_the_viewer_s_records(self):
        chart = self.chart.with_user(self.viewer)
        Partner = self.env["res.partner"].with_user(self.viewer)

        dataset = chart.get_dataset_action()
        drilldown = chart.get_chart_drilldown_action(self.env.ref("base.ua").id)

        # The widget's records; the rule keeps the viewer's
        self.assertEqual(self.env["res.partner"].search_count(dataset["domain"]), 6)
        self.assertEqual(Partner.search_count(drilldown["domain"]), 3)

    def test_the_print_snapshot_is_the_viewer_s_too(self):
        snapshot = self.dashboard.with_user(self.viewer)._print_snapshot({})

        self.assertEqual(
            snapshot[f"data_{self.chart.id}"]["datasets"][0]["data"], [1, 3]
        )
        self.assertEqual(len(snapshot[f"data_{self.table.id}"]["rows"]), 4)
        self.assertNotIn(
            "datasets",
            snapshot[f"data_{self.crons.id}"],
            "a widget the viewer cannot read carries its error, not data",
        )

    def test_a_domain_cannot_reach_other_models(self):
        """A domain is evaluated for every viewer, so it gets nothing to
        reach the ORM through: no `env`, and no record whose methods it
        could call, `sudo()` included. Such a domain is refused on save."""
        for domain in (
            "[('id', 'in', env['res.partner'].search([]).ids)]",
            "[('id', 'in', user.sudo().env['res.partner'].search([]).ids)]",
        ):
            with self.assertRaises(ValidationError):
                self.chart.sudo().domain = domain

    def test_a_model_the_viewer_cannot_read_gives_an_error_and_no_data(self):
        data = self.crons.with_user(self.viewer).get_widget_data()

        self.assertIn("error", data)
        self.assertNotIn("datasets", data)
        self.assertNotIn("labels", data)
