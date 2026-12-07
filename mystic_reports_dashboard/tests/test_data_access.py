from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged

from odoo.addons.mystic_reports_dataviz.tools.drilldown import drilldown_action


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

    def _refusal(self):
        """What the viewer is told of crons: Odoo's refusal, in their
        language."""
        with self.assertRaises(AccessError) as refusal:
            self.env["ir.cron"].with_user(self.viewer).check_access("read")
        return {"error": str(refusal.exception)}

    def test_a_multi_source_chart_counts_what_the_viewer_may_see(self):
        multi = self.multi.with_user(self.viewer)

        data = multi.get_widget_data()
        drilldown = multi.dashboard_drilldown(
            {
                "source_id": self.multi.data_source_ids.id,
                "x_value": data["datasets"][0]["raw_x_values"][0],
            }
        )

        self.assertEqual(data["datasets"][0]["data"], [4])
        # The source's records of the period; the rule keeps the viewer's
        self.assertEqual(self.env["res.partner"].search_count(drilldown["domain"]), 6)

    def test_a_multi_source_chart_with_a_source_the_viewer_may_not_read_says_so(
        self,
    ):
        """Rather than draw that source as zeros beside the others."""
        self.multi.data_source_ids = [
            Command.create(
                {
                    "label": "Crons",
                    "model_id": self.env["ir.model"]._get("ir.cron").id,
                    "date_field_id": self.env["ir.model.fields"]
                    ._get("ir.cron", "nextcall")
                    .id,
                }
            )
        ]
        data = self.multi.with_user(self.viewer).dashboard_data()

        self.assertEqual(data, self._refusal())

    def test_a_chart_counts_what_the_viewer_may_see(self):
        data = self.chart.with_user(self.viewer).get_widget_data()

        self.assertEqual(data["labels"], ["Germany", "Ukraine"])
        self.assertEqual(data["datasets"][0]["data"], [1, 3])

    def test_a_table_lists_what_the_viewer_may_see(self):
        rows = self.table.with_user(self.viewer).get_widget_data()["rows"]

        self.assertEqual(len(rows), 4)

    def test_a_table_column_the_viewer_may_not_read_is_left_blank(self):
        """The columns are configured as superuser, the cells read as the
        viewer: a field restricted to a group they lack shows nothing."""
        Partner = self.env["res.partner"]
        self.patch(Partner._fields["ref"], "groups", "base.group_system")
        self.partners.write({"ref": "classified"})
        fields = self.env["ir.model.fields"]
        self.table.write(
            {
                "simple_sort_field_id": fields._get("res.partner", "name").id,
                "simple_sort_order": "asc",
                "table_field_ids": [
                    (
                        0,
                        0,
                        {
                            "field_id": fields._get("res.partner", "ref").id,
                            "sequence": 20,
                        },
                    )
                ],
            }
        )
        # As a request of their own would: Odoo checks a field's groups when
        # it fetches the field, not when the field is in the cache already
        self.env.invalidate_all()

        rows = self.table.with_user(self.viewer).get_widget_data()["rows"]

        self.assertEqual(
            [row["cells"] for row in rows],
            [["P0", ""], ["P1", ""], ["P2", ""], ["P3", ""]],
        )
        self.assertEqual(
            self.table.get_widget_data()["rows"][0]["cells"], ["P0", "classified"]
        )

    def test_the_dataset_and_the_drill_down_open_on_the_viewer_s_records(self):
        chart = self.chart.with_user(self.viewer)
        Partner = self.env["res.partner"].with_user(self.viewer)

        dataset = chart.dashboard_dataset()
        drilldown = chart.dashboard_drilldown({"x_value": self.env.ref("base.ua").id})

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
        """The viewer is told why, as Odoo words a refusal in their
        language, not that a query failed."""
        data = self.crons.with_user(self.viewer).dashboard_data()

        self.assertEqual(data, self._refusal())

    def test_a_failure_is_told_without_its_text(self):
        """A failure the viewer can do nothing about: they are told the
        widget failed, not what its error says, which may quote the
        database; the server log has it."""

        def fail(widget):
            raise ValueError('relation "secret_table" does not exist')

        self.patch(type(self.chart), "_format_read_group_data", fail)

        with self.assertLogs(
            "odoo.addons.mystic_reports_dashboard.models.mystic_dashboard_widget_mixin",
            "ERROR",
        ) as logged:
            data = self.chart.with_user(self.viewer).dashboard_data()

        self.assertEqual(data, {"error": "Failed to load widget data"})
        self.assertIn("secret_table", "\n".join(logged.output))

    def test_a_model_the_viewer_cannot_read_is_not_drilled_into(self):
        """The actions name the model and a domain: they are refused to a
        viewer of the widget who may not read the records."""
        crons = self.crons.with_user(self.viewer)

        for refused in (
            crons.dashboard_drilldown({"x_value": "days"}),
            crons.dashboard_dataset(),
        ):
            self.assertIn("error", refused)
            self.assertNotIn("domain", refused)
        self.assertIn("domain", self.crons.dashboard_drilldown({"x_value": "days"}))

    def test_no_action_opens_records_the_user_may_not_read(self):
        """Every drill-down and dataset action is built in one place, which
        refuses whoever may not read the records, whatever calls it."""
        with self.assertRaises(AccessError):
            drilldown_action(self.env(user=self.viewer), "ir.cron", [], "Crons")

    def test_each_kind_of_widget_drills_into_what_was_clicked_on_it(self):
        """A chart's point, a pivot table's cell and a multi-source chart's
        point are named differently: each widget reads its own."""
        ua = self.env.ref("base.ua")
        fields = self.env["ir.model.fields"]
        pivot = self.env["mystic.dashboard.widget"].create(
            {
                "name": "By country",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": self.chart.model_id.id,
                "domain": self.chart.domain,
                "pivot_dimension_ids": [
                    Command.create(
                        {"field_id": fields._get("res.partner", "country_id").id}
                    )
                ],
                "pivot_measure_ids": [Command.create({"aggregation": "count"})],
            }
        )
        year = self.multi.get_widget_data()["datasets"][0]["raw_x_values"][0]

        def shown(widget, target):
            action = widget.dashboard_drilldown(target)
            return self.env["res.partner"].search(action["domain"])

        ukrainians = self.partners[:3]
        self.assertEqual(shown(self.chart, {"x_value": ua.id}), ukrainians)
        self.assertEqual(shown(pivot, {"row_values": [ua.id]}), ukrainians)
        self.assertEqual(
            shown(
                self.multi,
                {"source_id": self.multi.data_source_ids.id, "x_value": year},
            ),
            self.partners,
        )
