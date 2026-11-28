from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestExampleCounter(HttpCase):
    """The example works as the dashboard's own kinds do: it fails when what
    a kind from another addon relies on is changed without it."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dashboard = cls.env["mystic.dashboard"].create(
            {"name": "Example Counter Dashboard", "visibility": "public"}
        )
        cls.counter = (
            cls.env["example.counter.widget"]
            .with_context(default_dashboard_id=cls.dashboard.id)
            .create(
                {
                    "name": "Countries",
                    "title": "Countries of {period_label}",
                    "model_id": cls.env["ir.model"]._get("res.country").id,
                }
            )
        )
        cls.countries = cls.env["res.country"].search_count([])

    def test_the_dashboard_treats_it_as_its_own(self):
        item = self.dashboard.item_ids
        self.assertEqual(item.item_ref, self.counter)

        view = self.dashboard.get_view_data()
        (widget,) = view["widgets"]
        self.assertEqual(widget["_kind"], "example_counter")
        self.assertEqual(widget["title"], "Countries of {period_label}")
        self.assertEqual((widget["min_w"], widget["min_h"]), (1, 1))
        self.assertEqual((widget["default_w"], widget["default_h"]), (2, 1))

        self.assertEqual(self.counter.dashboard_data(), {"count": self.countries})
        key = f"example_counter_{self.counter.id}"
        self.assertEqual(
            self.dashboard._print_snapshot(), {key: {"count": self.countries}}
        )
        placeholders = self.dashboard.get_placeholders({"period": "this_month"})
        self.assertIn(key, placeholders["widgets"])
        self.assertEqual(
            self.counter.dashboard_drilldown({})["res_model"], "res.country"
        )

        copy = item.clone_widget()
        self.assertEqual(copy.item_ref.name, "Countries copy")
        self.assertEqual(len(self.dashboard.item_ids), 2)
        item.unlink()
        self.assertFalse(self.counter.exists())

    def test_it_counts_what_its_filters_and_period_leave(self):
        self.counter.domain = "[('code', 'in', ['UA', 'PL'])]"
        self.assertEqual(self.counter.dashboard_data(), {"count": 2})
        self.assertEqual(
            self.counter.dashboard_drilldown({})["domain"],
            [("code", "in", ["UA", "PL"])],
        )

        # A period is applied once there is a date field to apply it to
        long_ago = {
            "period": "custom",
            "custom_start": "2000-01-01 00:00:00",
            "custom_end": "2000-01-31 00:00:00",
        }
        self.assertEqual(self.counter.dashboard_data(period=long_ago), {"count": 2})
        self.counter.date_field_id = self.env["ir.model.fields"]._get(
            "res.country", "create_date"
        )
        self.assertEqual(self.counter.dashboard_data(period=long_ago), {"count": 0})
        self.assertEqual(self.counter.dashboard_data(), {"count": 2})

    def test_its_form_previews_it_unsaved(self):
        preview = self.env["example.counter.widget"].dashboard_preview(
            {
                "name": "Unsaved",
                "model_id": self.counter.model_id.id,
                "domain": "[('code', '=', 'UA')]",
                "widget_id": False,
            }
        )
        self.assertEqual(preview["count"], 1)
        self.assertIn("period_label", preview["placeholders"])

    def test_counter_tour(self):
        self.start_tour(
            "/odoo/mystic-dashboards", "example_counter_tour", login="admin"
        )
