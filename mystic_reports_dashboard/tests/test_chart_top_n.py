# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.tests import TransactionCase, tagged

from odoo.addons.mystic_reports_dataviz.tools.drilldown import drilldown_action


@tagged("post_install", "-at_install")
class TestChartTopN(TransactionCase):
    """A chart keeps its N largest categories; a table shows the rows it is
    told to, or all of them."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        partner_model = cls.env["ir.model"]._get("res.partner")
        fields = cls.env["ir.model.fields"]
        cls.field_country = fields._get("res.partner", "country_id")
        cls.field_name = fields._get("res.partner", "name")
        cls.field_create_date = fields._get("res.partner", "create_date")
        cls.field_type = fields._get("res.partner", "type")

        ua, pl, de = (cls.env.ref(f"base.{c}") for c in ("ua", "pl", "de"))
        # 3 Ukrainian, 2 German, 1 Polish partner
        cls.partners = cls.env["res.partner"].create(
            [
                {"name": f"P{i}", "country_id": c.id}
                for i, c in enumerate([ua, ua, ua, de, de, pl])
            ]
        )
        cls.widget = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "By country",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": partner_model.id,
                "model_name": "res.partner",
                "domain": f"[('id', 'in', {cls.partners.ids})]",
                "x_axis_field_id": cls.field_country.id,
                "y_axis_aggregation": "count",
                "top_n": 2,
            }
        )

    def test_top_n_keeps_the_largest_categories_largest_first(self):
        data = self.widget._format_read_group_data()

        self.assertEqual(data["labels"], ["Ukraine", "Germany"])
        self.assertEqual(data["datasets"][0]["data"], [3, 2])

    def test_top_n_ranks_categories_by_their_total_over_the_series(self):
        self.widget.series_field_id = self.field_type

        data = self.widget._format_read_group_data()

        self.assertEqual(data["labels"], ["Ukraine", "Germany"])
        self.assertEqual(data["datasets"][0]["data"], [3, 2])

    def test_a_time_axis_is_not_cut(self):
        self.widget.write(
            {"x_axis_field_id": self.field_create_date.id, "x_axis_interval": "year"}
        )

        data = self.widget._format_read_group_data()

        self.assertEqual(data["datasets"][0]["data"], [6])

    def test_zero_shows_every_category(self):
        self.widget.top_n = 0

        self.assertEqual(len(self.widget._format_read_group_data()["labels"]), 3)

    def test_a_table_shows_every_row_at_zero_and_as_many_as_told_otherwise(self):
        table = self.env["mystic.dashboard.widget"].create(
            {
                "name": "Partners",
                "widget_type": "table",
                "table_mode": "simple",
                "model_id": self.widget.model_id.id,
                "model_name": "res.partner",
                "domain": f"[('id', 'in', {self.partners.ids})]",
                "table_field_ids": [(0, 0, {"field_id": self.field_name.id})],
                "max_records": 0,
            }
        )
        self.assertEqual(len(table.get_widget_data()["rows"]), 6)

        table.max_records = 4
        self.assertEqual(len(table.get_widget_data()["rows"]), 4)

    def test_a_drill_down_offers_the_views_the_model_has(self):
        """The four default views always; others, such as partners' kanban and
        activity views, when the model defines them; a calendar it does not."""
        action = self.widget.get_chart_drilldown_action(self.partners[0].country_id.id)

        types = action["view_mode"].split(",")
        self.assertEqual(types[:3], ["list", "kanban", "form"])
        self.assertLessEqual({"pivot", "graph", "activity"}, set(types))
        self.assertNotIn("calendar", types)
        self.assertEqual([view_type for _, view_type in action["views"]], types)
        self.assertEqual(self.env["res.partner"].search_count(action["domain"]), 3)

    def test_a_drill_down_reuses_the_model_s_only_action(self):
        """Dashboards have one window action: its views come along, made
        read-only and detached from the action record."""
        action = drilldown_action(self.env, "mystic.dashboard", [], "Where it is used")

        self.assertEqual(action["view_mode"], "list,kanban,form")
        self.assertFalse(action["context"]["create"])
        self.assertNotIn("id", action)
        self.assertNotIn("xml_id", action)

    def test_others_gathers_what_top_n_left_out(self):
        self.widget.top_n_others = True

        data = self.widget._format_read_group_data()

        self.assertEqual(data["labels"], ["Ukraine", "Germany", "Others"])
        self.assertEqual(data["datasets"][0]["data"], [3, 2, 1])
        ua, de = (self.env.ref(f"base.{c}").id for c in ("ua", "de"))
        self.assertEqual(data["raw_x_values"][-1], {"others_of": [ua, de]})

    def test_others_has_a_part_in_every_series(self):
        self.widget.write({"top_n_others": True, "series_field_id": self.field_type.id})

        data = self.widget._format_read_group_data()

        self.assertEqual(data["labels"], ["Ukraine", "Germany", "Others"])
        self.assertEqual(data["datasets"][0]["data"], [3, 2, 1])

    def test_others_is_aggregated_from_its_records_not_from_the_groups(self):
        """An average of the rest is not a sum of the dropped groups' averages."""
        for partner, latitude in zip(self.partners, (1, 2, 3, 4, 4, 10), strict=True):
            partner.partner_latitude = latitude
        self.widget.write(
            {
                "top_n": 1,
                "top_n_others": True,
                "y_axis_aggregation": "avg",
                "y_axis_measure_id": self.env["ir.model.fields"]
                ._get("res.partner", "partner_latitude")
                .id,
            }
        )

        data = self.widget._format_read_group_data()

        # Poland alone averages 10; the rest, 1+2+3+4+4 over five partners
        self.assertEqual(data["labels"], ["Poland", "Others"])
        self.assertEqual(data["datasets"][0]["data"], [10, 2.8])

    def test_others_counts_records_with_the_field_unset(self):
        stateless = self.env["res.partner"].create({"name": "Nowhere"})
        self.widget.write(
            {
                "top_n_others": True,
                "domain": f"[('id', 'in', {(self.partners + stateless).ids})]",
            }
        )

        data = self.widget._format_read_group_data()

        self.assertEqual(data["datasets"][0]["data"], [3, 2, 2])

    def test_others_is_absent_when_nothing_was_left_out(self):
        self.widget.write({"top_n": 5, "top_n_others": True})

        self.assertEqual(
            self.widget._format_read_group_data()["labels"],
            ["Ukraine", "Germany", "Poland"],
        )

    def test_a_drill_down_on_others_opens_the_records_outside_the_kept_categories(
        self,
    ):
        ua, de = (self.env.ref(f"base.{c}").id for c in ("ua", "de"))

        action = self.widget.get_chart_drilldown_action({"others_of": [ua, de]})

        self.assertEqual(
            self.env["res.partner"].search(action["domain"]), self.partners[5]
        )
