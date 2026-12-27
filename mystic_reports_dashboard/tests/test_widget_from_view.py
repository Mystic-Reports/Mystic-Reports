from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestWidgetFromView(TransactionCase):
    """*Add to Mystic dashboard* makes a widget of what a pivot or graph
    view shows, from the state the view puts in a favorite."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dashboard = cls.env["mystic.dashboard"].create(
            {"name": "From views", "visibility": "public"}
        )
        cls.Widget = cls.env["mystic.dashboard.widget"]
        cls.domain = [("is_company", "=", True), ("create_date", ">=", "2026-01-01")]

    def _widget(self, view_type, context, env=None, **kwargs):
        action = (env or self.env)["mystic.dashboard.widget"].create_from_view(
            self.dashboard.id,
            "From the view",
            "res.partner",
            view_type,
            self.domain,
            context,
            **kwargs,
        )
        self.assertEqual(
            (action["res_model"], action["target"]), (self.Widget._name, "new")
        )
        return self.Widget.browse(action["res_id"])

    def test_a_graph_becomes_a_chart_on_the_dashboard(self):
        graph = {
            "graph_mode": "line",
            "graph_groupbys": ["create_date:month", "country_id"],
            "graph_measure": "color",
            "graph_stacked": True,
        }

        widget = self._widget("graph", graph)

        self.assertEqual(widget.widget_type, "chart")
        self.assertEqual(widget.chart_type, "line")
        self.assertEqual(widget.x_axis_field_id.name, "create_date")
        self.assertEqual(widget.x_axis_interval, "month")
        self.assertEqual(widget.series_field_id.name, "country_id")
        self.assertTrue(widget.show_stacked)
        # `color` declares no aggregator of its own: summed, as the graph did
        self.assertEqual(widget.y_axis_aggregation, "sum")
        self.assertEqual(widget.y_axis_measure_id.name, "color")
        self.assertEqual(widget._build_custom_domain(), self.domain)
        item = self.dashboard.item_ids.filtered(lambda i: i.item_id == widget.id)
        self.assertEqual(item.item_model, "mystic.dashboard.widget")
        # The round trip: *View dataset* on this widget opens the graph as it was
        view_type, context, _slots = widget._dataset_view()
        self.assertEqual(view_type, "graph")
        self.assertEqual(
            context,
            {
                "graph_mode": "line",
                "graph_groupbys": ["create_date:month", "country_id"],
                "graph_measure": "color",
            },
        )

    def test_a_counting_graph_counts(self):
        widget = self._widget(
            "graph", {"graph_mode": "bar", "graph_groupbys": ["country_id"]}
        )

        self.assertEqual(widget.y_axis_aggregation, "count")
        self.assertFalse(widget.y_axis_measure_id)
        self.assertFalse(widget.show_stacked)

    def test_the_date_filter_s_field_follows_the_dashboard_period(self):
        """Its clauses are dropped from the domain, the rest stays."""
        widget = self._widget(
            "graph",
            {"graph_mode": "bar", "graph_groupbys": ["country_id"]},
            date_field="create_date",
        )

        self.assertEqual(widget.date_field_id.name, "create_date")
        self.assertFalse(widget.override_dashboard_period)
        self.assertEqual(widget._build_custom_domain(), [("is_company", "=", True)])

    def test_dropping_the_date_clauses_resolves_the_operators_around_them(self):
        without = self.Widget._domain_without_field
        self.assertEqual(
            without([("create_date", ">=", "2026-01-01")], "create_date"), []
        )
        self.assertEqual(
            without(
                [
                    "|",
                    ("is_company", "=", True),
                    "&",
                    ("create_date", ">=", "2026-01-01"),
                    ("create_date", "<", "2026-02-01"),
                ],
                "create_date",
            ),
            [],
            "a true branch makes the whole alternative true",
        )
        self.assertEqual(
            without(
                ["!", ("create_date", ">=", "2026-01-01"), ("type", "=", "contact")],
                "create_date",
            ),
            [("type", "=", "contact")],
        )
        self.assertEqual(
            without(["!", ("create_date", ">=", "2026-01-01")], "create_date"),
            [],
            "a negated date clause is dropped with its negation",
        )
        self.assertEqual(
            without(
                [("type", "=", "contact"), "!", ("type", "=", "other")], "create_date"
            ),
            ["&", ("type", "=", "contact"), "!", ("type", "=", "other")],
            "untouched clauses keep their operators",
        )

    def test_a_pivot_becomes_a_pivot_table(self):
        pivot = {
            "pivot_row_groupby": ["country_id", "create_date:year"],
            "pivot_column_groupby": ["type"],
            "pivot_measures": ["__count", "color"],
        }

        widget = self._widget("pivot", pivot)

        self.assertEqual((widget.widget_type, widget.table_mode), ("table", "pivot"))
        dimensions = widget.pivot_dimension_ids.sorted("sequence")
        self.assertEqual(
            dimensions.mapped("field_id.name"), ["country_id", "create_date"]
        )
        self.assertEqual(dimensions.mapped("date_granularity"), [False, "year"])
        self.assertEqual(widget.pivot_col_field_id.name, "type")
        measures = widget.pivot_measure_ids.sorted("sequence")
        self.assertEqual(measures.mapped("aggregation"), ["count", "sum"])
        self.assertEqual(measures.mapped("field_id.name"), ["color"])
        view_type, context, _slots = widget._dataset_view()
        self.assertEqual(view_type, "pivot")
        self.assertEqual(context, pivot)

    def test_a_pivot_with_no_row_grouping_keeps_none(self):
        pivot = {
            "pivot_row_groupby": [],
            "pivot_column_groupby": ["type"],
            "pivot_measures": ["__count", "color"],
        }

        widget = self._widget("pivot", pivot)

        self.assertFalse(widget.pivot_dimension_ids)
        self.assertEqual(widget._dataset_view()[1], pivot)

    def test_a_pivot_measuring_a_many2one_counts_its_distinct_records(self):
        # The pivot view counts the records a many2one measure refers to
        pivot = {
            "pivot_row_groupby": ["country_id"],
            "pivot_column_groupby": [],
            "pivot_measures": ["__count", "parent_id"],
        }

        widget = self._widget("pivot", pivot)

        measures = widget.pivot_measure_ids.sorted("sequence")
        self.assertEqual(measures.mapped("aggregation"), ["count", "count_distinct"])
        self.assertEqual(measures.mapped("field_id.name"), ["parent_id"])
        self.assertEqual(widget._dataset_view()[1], pivot)

    def test_what_a_widget_cannot_show_is_refused(self):
        with self.assertRaises(UserError):
            self._widget("graph", {"graph_mode": "bar", "graph_groupbys": []})
        # A chart has no distinct count
        with self.assertRaises(UserError):
            self._widget(
                "graph",
                {"graph_groupbys": ["country_id"], "graph_measure": "parent_id"},
            )
        with self.assertRaises(UserError):
            self._widget(
                "pivot",
                {
                    "pivot_row_groupby": ["country_id"],
                    "pivot_column_groupby": ["type", "create_date:year"],
                },
            )
        with self.assertRaises(UserError):
            self._widget("list", {})

    def _user(self, login, group):
        """A user in one dashboard group and nothing else: not a system user."""
        return self.env["res.users"].create(
            {
                "name": login,
                "login": login,
                "groups_id": [
                    (6, 0, [self.env.ref(f"mystic_reports_dashboard.{group}").id])
                ],
            }
        )

    def test_a_dashboard_the_user_cannot_edit_is_refused(self):
        viewer = self._user("viewer-from-view", "group_mystic_dashboard_viewer")

        with self.assertRaises(AccessError):
            self._widget(
                "graph",
                {"graph_mode": "bar", "graph_groupbys": ["type"]},
                env=self.env(user=viewer),
            )

    def test_a_manager_who_is_not_an_editor_is_refused(self):
        manager = self._user(
            "other-manager-from-view", "group_mystic_dashboard_manager"
        )

        with self.assertRaises(AccessError):
            self._widget(
                "graph",
                {"graph_mode": "bar", "graph_groupbys": ["type"]},
                env=self.env(user=manager),
            )

    def test_an_editor_outside_the_system_group_adds_and_opens_the_dataset(self):
        """An editor outside base.group_system has no read on ir.model.fields."""
        manager = self._user("manager-from-view", "group_mystic_dashboard_manager")
        self.dashboard.editor_user_ids = [(4, manager.id)]
        env = self.env(user=manager)
        pivot = {
            "pivot_row_groupby": ["country_id"],
            "pivot_column_groupby": ["type"],
            "pivot_measures": ["__count", "color"],
        }

        widget = self._widget("pivot", pivot, env=env, date_field="create_date")

        self.assertEqual(widget.with_env(env)._dataset_view()[:2], ("pivot", pivot))
        action = widget.with_env(env).dashboard_dataset()
        self.assertEqual(action["views"][0][1], "pivot")
        self.assertEqual(action["context"]["pivot_row_groupby"], ["country_id"])
        self.assertIn(widget.id, self.dashboard.item_ids.mapped("item_id"))

    def test_a_graph_s_date_series_keeps_its_interval(self):
        graph = {
            "graph_mode": "bar",
            "graph_groupbys": ["country_id", "create_date:year"],
        }

        widget = self._widget("graph", graph)

        self.assertEqual(widget.series_field_id.name, "create_date")
        self.assertEqual(widget.series_interval, "year")
