from odoo.tests import TransactionCase, tagged

from odoo.addons.mystic_reports_dataviz.tools.drilldown import drilldown_action


@tagged("post_install", "-at_install")
class TestWidgetDataset(TransactionCase):
    """*View dataset* opens every record a widget is drawn from, in the
    view closest to the widget, laid out as the widget is."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        partner_model = cls.env["ir.model"]._get("res.partner")
        fields = cls.env["ir.model.fields"]
        cls.field_country = fields._get("res.partner", "country_id")
        cls.field_type = fields._get("res.partner", "type")
        cls.field_create_date = fields._get("res.partner", "create_date")
        cls.field_color = fields._get("res.partner", "color")

        ua, de = (cls.env.ref(f"base.{c}") for c in ("ua", "de"))
        cls.partners = cls.env["res.partner"].create(
            [{"name": f"P{i}", "country_id": c.id} for i, c in enumerate([ua, ua, de])]
        )
        cls.widget = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "By country",
                "widget_type": "chart",
                "chart_type": "line",
                "model_id": partner_model.id,
                "model_name": "res.partner",
                "domain": f"[('id', 'in', {cls.partners.ids})]",
                "x_axis_field_id": cls.field_create_date.id,
                "x_axis_interval": "month",
                "series_field_id": cls.field_country.id,
                "y_axis_aggregation": "sum",
                "y_axis_measure_id": cls.field_color.id,
                "top_n": 1,
            }
        )

    def test_a_chart_opens_as_a_graph_grouped_and_measured_as_the_chart(self):
        """Top N cuts the chart, not the dataset: every record is there."""
        action = self.widget.get_dataset_action()

        self.assertEqual(action["views"][0][1], "graph")
        self.assertEqual(action["view_mode"].split(",")[0], "graph")
        self.assertEqual(action["context"]["graph_mode"], "line")
        self.assertEqual(
            action["context"]["graph_groupbys"], ["create_date:month", "country_id"]
        )
        self.assertEqual(action["context"]["graph_measure"], "color")
        self.assertEqual(self.env["res.partner"].search_count(action["domain"]), 3)

    def test_a_counting_chart_leaves_the_graph_its_count_measure(self):
        self.widget.write({"y_axis_aggregation": "count", "y_axis_measure_id": False})

        action = self.widget.get_dataset_action()

        self.assertNotIn("graph_measure", action["context"])

    def test_a_pivot_table_opens_as_a_pivot_with_its_rows_column_and_measures(self):
        self.widget.write(
            {
                "widget_type": "table",
                "table_mode": "pivot",
                "pivot_dimension_ids": [
                    (0, 0, {"field_id": self.field_country.id, "sequence": 1}),
                    (
                        0,
                        0,
                        {
                            "field_id": self.field_create_date.id,
                            "date_granularity": "year",
                            "sequence": 2,
                        },
                    ),
                ],
                "pivot_col_field_id": self.field_type.id,
                "pivot_measure_ids": [
                    (0, 0, {"aggregation": "count"}),
                    (0, 0, {"field_id": self.field_color.id, "aggregation": "sum"}),
                ],
            }
        )

        action = self.widget.get_dataset_action()

        self.assertEqual(action["views"][0][1], "pivot")
        self.assertEqual(
            action["context"]["pivot_row_groupby"],
            ["country_id", "create_date:year"],
        )
        self.assertEqual(action["context"]["pivot_column_groupby"], ["type"])
        self.assertEqual(action["context"]["pivot_measures"], ["__count", "color"])

    def test_a_simple_table_opens_as_a_list(self):
        self.widget.write(
            {
                "widget_type": "table",
                "table_mode": "simple",
                "table_field_ids": [(0, 0, {"field_id": self.field_country.id})],
            }
        )

        action = self.widget.get_dataset_action()

        self.assertEqual(action["views"][0][1], "list")
        self.assertNotIn("pivot_row_groupby", action["context"])

    def test_a_view_the_model_s_action_lacks_is_added_in_front(self):
        """A missing view goes in front, and view_mode follows the views."""
        action = drilldown_action(
            self.env, "mystic.dashboard", [], "Dashboards", view_type="pivot"
        )

        self.assertEqual(action["views"][0], (False, "pivot"))
        self.assertEqual(action["view_mode"], "pivot,list,kanban,form")
        self.assertEqual(
            [view_type for _, view_type in action["views"]],
            action["view_mode"].split(","),
        )

    def test_the_action_is_not_addressed_as_the_model_s_own(self):
        """The dashboards' action has an id and a path: carrying either, the
        page's address would name that action, and a reload would open it
        without the records' domain."""
        own = self.env.ref("mystic_reports_dashboard.mystic_dashboard_action")
        self.assertTrue(own.path)

        action = drilldown_action(self.env, "mystic.dashboard", [], "Dashboards")

        self.assertEqual(action["display_name"], own.display_name)
        for key in ("id", "xml_id", "path"):
            self.assertFalse(action.get(key), key)

    def test_a_view_the_action_has_is_moved_in_front_not_doubled(self):
        action = drilldown_action(
            self.env, "mystic.dashboard", [], "Dashboards", view_type="kanban"
        )

        self.assertEqual(action["view_mode"], "kanban,list,form")
