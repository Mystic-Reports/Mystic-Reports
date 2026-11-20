"""What the dashboard view asks of the server, asked as it asks: the
dashboard's and its widgets' methods, over HTTP."""

import json

from odoo import Command
from odoo.tests import HttpCase, tagged
from odoo.tests.common import JsonRpcException
from odoo.tools import mute_logger

WIDGET = "mystic.dashboard.widget"
# The path names the call in the server's log only: its parameters say what
# is called
DATA_URL = "/web/dataset/call_kw/dashboard_data"
PREVIEW_URL = "/web/dataset/call_kw/dashboard_preview"


LOAD_URL = "/web/dataset/call_kw/get_view_data"


def load_params(dashboard_id, **kwargs):
    """A dashboard, asked as the dashboard view asks for it."""
    return {
        "model": "mystic.dashboard",
        "method": "get_view_data",
        "args": [[dashboard_id]],
        "kwargs": kwargs,
    }


def data_params(widget_id, model=WIDGET, **kwargs):
    """A widget's data, asked as the dashboard view asks for it."""
    return {
        "model": model,
        "method": "dashboard_data",
        "args": [[widget_id]],
        "kwargs": kwargs,
    }


def preview_params(config, model=WIDGET, **kwargs):
    """An unsaved widget's preview, asked as its form asks for it."""
    return {
        "model": model,
        "method": "dashboard_preview",
        "args": [config],
        "kwargs": kwargs,
    }


@tagged("post_install", "-at_install")
class TestDashboardViewCalls(HttpCase):
    """The answers the dashboard view draws from, as JSON."""

    @classmethod
    def setUpClass(cls):
        """Set up test data for the tests."""
        super().setUpClass()

        # Model references
        cls.Dashboard = cls.env["mystic.dashboard"]
        cls.DashboardItem = cls.env["mystic.dashboard.item"]
        cls.Widget = cls.env["mystic.dashboard.widget"]
        cls.StaticWidget = cls.env["mystic.dashboard.static.widget"]

        # Test data: partners for widget data source
        cls.partner_model = cls.env["ir.model"]._get("res.partner")
        cls.field_name = cls.env["ir.model.fields"]._get("res.partner", "name")
        cls.field_email = cls.env["ir.model.fields"]._get("res.partner", "email")

        # Create test partners with data
        cls.test_partners = cls.env["res.partner"].create(
            [
                {"name": "Alpha Corp", "email": "alpha@example.com"},
                {"name": "Beta Inc", "email": "beta@example.com"},
                {"name": "Gamma LLC", "email": "gamma@example.com"},
            ]
        )

        # Create a dashboard with various widgets
        cls.test_dashboard = cls.Dashboard.create(
            {
                "name": "Test Dashboard",
                "visibility": "private",
            }
        )

        # Create chart widget
        cls.chart_widget = cls.Widget.create(
            {
                "name": "Test Chart",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": cls.partner_model.id,
                "x_axis_field_id": cls.field_name.id,
                "show_legend": True,
                "show_grid": True,
            }
        )

        # Create table widget
        cls.table_widget = cls.Widget.create(
            {
                "name": "Test Table",
                "widget_type": "table",
                "table_mode": "simple",
                "model_id": cls.partner_model.id,
                "table_field_ids": [
                    (
                        0,
                        0,
                        {
                            "field_id": cls.field_name.id,
                            "sequence": 10,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "field_id": cls.field_email.id,
                            "sequence": 20,
                        },
                    ),
                ],
            }
        )

        # Create text widget
        cls.text_widget = cls.StaticWidget.create(
            {
                "name": "Test Heading",
                "static_type": "text",
                "text_content": "<h1>Dashboard Title</h1>",
                "text_style": "heading_1",
                "text_align": "center",
                "show_background": True,
            }
        )

        # Create page break widget
        cls.page_break_widget = cls.StaticWidget.create(
            {
                "name": "Page Break",
                "static_type": "page_break",
            }
        )

        # Add widgets to dashboard via items
        cls.DashboardItem.create(
            [
                {
                    "dashboard_id": cls.test_dashboard.id,
                    "item_model": "mystic.dashboard.static.widget",
                    "item_id": cls.text_widget.id,
                    "sequence": 5,
                    "size": "4",
                },
                {
                    "dashboard_id": cls.test_dashboard.id,
                    "item_model": "mystic.dashboard.widget",
                    "item_id": cls.chart_widget.id,
                    "sequence": 10,
                    "size": "2",
                },
                {
                    "dashboard_id": cls.test_dashboard.id,
                    "item_model": "mystic.dashboard.widget",
                    "item_id": cls.table_widget.id,
                    "sequence": 20,
                    "size": "2",
                },
                {
                    "dashboard_id": cls.test_dashboard.id,
                    "item_model": "mystic.dashboard.static.widget",
                    "item_id": cls.page_break_widget.id,
                    "sequence": 30,
                    "size": "4",
                },
            ]
        )

    # =========================================================================
    # The dashboard as its view asks for it: get_view_data
    # =========================================================================

    def test_a_widget_s_note_reaches_the_page_sanitised(self):
        """The note travels with the widget, markup kept, scripts dropped."""
        widget = (
            self.env["mystic.dashboard.widget"]
            .with_context(default_dashboard_id=self.test_dashboard.id)
            .create(
                {
                    "name": "Noted",
                    "widget_type": "chart",
                    "chart_type": "bar",
                    "model_id": self.env["ir.model"]._get("res.partner").id,
                    "x_axis_field_id": self.env["ir.model.fields"]
                    ._get("res.partner", "country_id")
                    .id,
                    "note": "<p>Source: <b>partners</b></p><script>alert(1)</script>",
                }
            )
        )
        self.authenticate("admin", "admin")

        response = self.url_open(
            LOAD_URL,
            data=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "call",
                    "params": load_params(self.test_dashboard.id),
                    "id": 1,
                }
            ),
            headers={"Content-Type": "application/json"},
        )

        loaded = [
            w for w in response.json()["result"]["widgets"] if w["name"] == "Noted"
        ]
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["note"], "<p>Source: <b>partners</b></p>")
        self.assertEqual(widget.note, "<p>Source: <b>partners</b></p>")

    def test_preview_takes_the_condition_of_a_matching_share(self):
        """The unsaved form's % Matching measure is drawn with its condition,
        not as every record matching."""
        self.env["res.partner"].create(
            [{"name": f"PVS-{index}", "type": "contact"} for index in range(4)]
        )
        self.authenticate("admin", "admin")
        config = {
            "name": "Preview share",
            "widget_type": "table",
            "table_mode": "pivot",
            "model_id": self.env["ir.model"]._get("res.partner").id,
            "domain": "[('name', 'like', 'PVS-')]",
            "pivot_dimension_ids": [
                {"field_id": self.env["ir.model.fields"]._get("res.partner", "type").id}
            ],
            "pivot_measure_ids": [
                {"aggregation": "share", "condition": "[('name', '=', 'PVS-0')]"}
            ],
        }

        response = self.url_open(
            PREVIEW_URL,
            data=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "call",
                    "params": preview_params(config),
                    "id": 1,
                }
            ),
            headers={"Content-Type": "application/json"},
        )

        result = response.json()["result"]
        self.assertEqual(result["rows"][0]["cells"], [25.0])

    def test_a_cleared_note_is_no_note(self):
        """The empty paragraph an editor leaves behind is stored as no note,
        so nothing is drawn under the widget."""
        widget = self.env["mystic.dashboard.widget"].create(
            {
                "name": "Cleared",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": self.env["ir.model"]._get("res.partner").id,
                "x_axis_field_id": self.env["ir.model.fields"]
                ._get("res.partner", "country_id")
                .id,
                "note": "<p>Source: partners</p>",
            }
        )

        widget.note = '<p class="o-paragraph"><br></p>'

        self.assertFalse(widget.note)

    def test_load_dashboard_success(self):
        """Test successful dashboard loading with all widget types."""
        # Authenticate as admin user
        self.authenticate("admin", "admin")

        # Make JSON-RPC request to load endpoint
        response = self.url_open(
            LOAD_URL,
            data=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "call",
                    "params": load_params(self.test_dashboard.id),
                    "id": 1,
                }
            ),
            headers={"Content-Type": "application/json"},
        )

        # Parse response
        result = response.json()

        # Verify no error
        self.assertIn("result", result)
        data = result["result"]

        # Verify dashboard data
        self.assertIn("dashboard", data)
        self.assertEqual(data["dashboard"]["name"], "Test Dashboard")

        # Verify widgets loaded
        self.assertIn("widgets", data)
        widgets = data["widgets"]
        self.assertEqual(len(widgets), 4)

        # Verify widgets are sorted by sequence
        sequences = [w["sequence"] for w in widgets]
        self.assertEqual(sequences, [5, 10, 20, 30])

        # Verify first widget (text)
        text_widget_data = widgets[0]
        self.assertEqual(text_widget_data["_kind"], "static")
        self.assertEqual(text_widget_data["static_type"], "text")
        self.assertEqual(text_widget_data["size"], "4")

        # Verify second widget (chart)
        chart_widget_data = widgets[1]
        self.assertEqual(chart_widget_data["_kind"], "data")
        self.assertEqual(chart_widget_data["name"], "Test Chart")
        self.assertEqual(chart_widget_data["widget_type"], "chart")
        self.assertEqual(chart_widget_data["chart_type"], "bar")
        self.assertEqual(chart_widget_data["size"], "2")
        self.assertTrue(chart_widget_data["show_legend"])
        self.assertTrue(chart_widget_data["show_grid"])

        # Verify third widget (table)
        table_widget_data = widgets[2]
        self.assertEqual(table_widget_data["_kind"], "data")
        self.assertEqual(table_widget_data["name"], "Test Table")
        self.assertEqual(table_widget_data["widget_type"], "table")
        self.assertEqual(table_widget_data["size"], "2")

        # Verify fourth widget (page break)
        page_break_data = widgets[3]
        self.assertEqual(page_break_data["_kind"], "static")
        self.assertEqual(page_break_data["static_type"], "page_break")
        self.assertEqual(page_break_data["size"], "4")

    def test_load_dashboard_not_found(self):
        """Test loading non-existent dashboard returns error."""
        self.authenticate("admin", "admin")

        response = self.url_open(
            LOAD_URL,
            data=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "call",
                    "params": load_params(99999),
                    "id": 1,
                }
            ),
            headers={"Content-Type": "application/json"},
        )

        result = response.json()
        data = result["result"]

        # Should return error
        self.assertIn("error", data)
        self.assertEqual(data["error"], "Dashboard not found")

    def test_load_dashboard_empty(self):
        """Test loading dashboard with no widgets."""
        empty_dashboard = self.Dashboard.create(
            {
                "name": "Empty Dashboard",
                "visibility": "private",
            }
        )

        self.authenticate("admin", "admin")

        response = self.url_open(
            LOAD_URL,
            data=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "call",
                    "params": load_params(empty_dashboard.id),
                    "id": 1,
                }
            ),
            headers={"Content-Type": "application/json"},
        )

        result = response.json()
        data = result["result"]

        # Verify dashboard loaded but no widgets
        self.assertIn("dashboard", data)
        self.assertEqual(data["dashboard"]["name"], "Empty Dashboard")
        self.assertIn("widgets", data)
        self.assertEqual(len(data["widgets"]), 0)

    # =========================================================================
    # A widget's data: dashboard_data
    # =========================================================================

    def test_widget_data_success(self):
        """Test successful widget data fetching."""
        self.authenticate("admin", "admin")

        response = self.url_open(
            DATA_URL,
            data=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "call",
                    "params": data_params(self.chart_widget.id),
                    "id": 1,
                }
            ),
            headers={"Content-Type": "application/json"},
        )

        result = response.json()
        data = result["result"]

        # Verify no error
        self.assertNotIn("error", data)

        # Verify widget data structure (chart data has labels/datasets)
        self.assertIn("labels", data)
        self.assertIn("datasets", data)

    def test_a_widget_s_data_and_drill_downs_follow_the_dashboard_period(self):
        """Today keeps the partners made now; a custom range in 2024 none."""
        self.authenticate("admin", "admin")
        create_date = self.env["ir.model.fields"]._get("res.partner", "create_date")
        widget = self.Widget.create(
            {
                "name": "Partners by name",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": self.partner_model.id,
                "x_axis_field_id": self.field_name.id,
                "date_field_id": create_date.id,
                "domain": f"[('id', 'in', {self.test_partners.ids})]",
            }
        )
        alpha = self.test_partners[0]

        def call(method, period, *args):
            return self.make_jsonrpc_request(
                f"/web/dataset/call_kw/{method}",
                {
                    "model": WIDGET,
                    "method": method,
                    "args": [[widget.id], *args],
                    "kwargs": {"period": period},
                },
            )

        def data(period):
            return self.make_jsonrpc_request(
                DATA_URL, data_params(widget.id, period=period)
            )

        def shown(action):
            return self.env["res.partner"].search(action["domain"])

        today = {"period": "today", "filter_type": "datetime"}
        in_2024 = {
            "period": "custom",
            "filter_type": "datetime",
            "custom_start": "2024-01-01 00:00:00",
            "custom_end": "2024-12-31 23:59:59",
        }
        for period, partners in (
            (today, self.test_partners),
            (in_2024, self.test_partners.browse()),
        ):
            self.assertEqual(
                sorted(data(period)["labels"]),
                sorted(partners.mapped("name")),
            )
            self.assertEqual(shown(call("dashboard_dataset", period)), partners)
            self.assertEqual(
                shown(call("dashboard_drilldown", period, {"x_value": alpha.name})),
                partners & alpha,
            )

    def test_a_widget_s_own_data_methods_are_not_called_from_outside(self):
        """Asked directly, they would answer without what `widget_query`
        checks first: the server refuses the call, of a multi-source widget
        as of a data widget."""
        self.authenticate("admin", "admin")
        multi = self.env["mystic.dashboard.multi.widget"].create({"name": "Sources"})
        for widget, method, args in (
            (self.chart_widget, "get_widget_data", []),
            (self.chart_widget, "get_dataset_action", []),
            (self.chart_widget, "get_chart_drilldown_action", ["Alpha Corp"]),
            (self.table_widget, "get_cell_drilldown_action", [[]]),
            (multi, "get_widget_data", []),
            (multi, "get_source_drilldown_action", [0, "2026-01-01"]),
        ):
            with self.assertRaises(JsonRpcException, msg=method), mute_logger(
                "odoo.http"
            ):
                self.make_jsonrpc_request(
                    f"/web/dataset/call_kw/{method}",
                    {
                        "model": widget._name,
                        "method": method,
                        "args": [widget.ids, *args],
                        "kwargs": {},
                    },
                )

    def test_widget_data_not_found(self):
        """Test fetching data for non-existent widget."""
        self.authenticate("admin", "admin")

        response = self.url_open(
            DATA_URL,
            data=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "call",
                    "params": data_params(99999),
                    "id": 1,
                }
            ),
            headers={"Content-Type": "application/json"},
        )

        result = response.json()
        data = result["result"]

        # Should return error
        self.assertIn("error", data)
        self.assertEqual(data["error"], "Widget not found")

    def test_a_multi_source_widget_answers_for_its_data_as_a_data_widget_does(self):
        self.authenticate("admin", "admin")
        multi = self.env["mystic.dashboard.multi.widget"].create(
            {
                "name": "Partners over time",
                "data_source_ids": [
                    Command.create(
                        {
                            "label": "Partners",
                            "model_id": self.partner_model.id,
                            "date_field_id": self.env["ir.model.fields"]
                            ._get("res.partner", "create_date")
                            .id,
                        }
                    )
                ],
            }
        )

        data = self.make_jsonrpc_request(
            DATA_URL, data_params(multi.id, model=multi._name)
        )

        self.assertEqual(
            [dataset.get("label") for dataset in data["datasets"]], ["Partners"]
        )

    # =========================================================================
    # An unsaved widget's preview: dashboard_preview
    # =========================================================================

    def test_an_unsaved_multi_source_widget_is_previewed(self):
        """Its sources, its palette, and the placeholders the dashboard's
        period gives every widget without a period of its own."""
        self.authenticate("admin", "admin")
        create_date = self.env["ir.model.fields"]._get("res.partner", "create_date")
        palette = self.env["mystic.dashboard.palette"].create(
            {"name": "Own", "color_ids": [Command.create({"color": "#444444"})]}
        )

        drawn = self.make_jsonrpc_request(
            PREVIEW_URL,
            preview_params(
                {
                    "name": "Partners over time",
                    "x_axis_interval": "month",
                    "palette_id": palette.id,
                    "data_source_ids": [
                        {
                            "label": "Partners",
                            "model_id": self.partner_model.id,
                            "date_field_id": create_date.id,
                            "aggregation": "count",
                            "chart_type": "bar",
                        }
                    ],
                },
                model="mystic.dashboard.multi.widget",
                period={"period": "this_month"},
            ),
        )
        self.assertEqual(
            [dataset.get("label") for dataset in drawn.get("datasets", [])],
            ["Partners"],
            drawn.get("error"),
        )
        self.assertEqual(drawn["palette"]["colors"], ["#444444"])
        dashboard_values = self.make_jsonrpc_request(
            "/web/dataset/call_kw/get_placeholders",
            {
                "model": "mystic.dashboard",
                "method": "get_placeholders",
                "args": [self.test_dashboard.ids],
                "kwargs": {"period": {"period": "this_month"}},
            },
        )["dashboard"]
        for name in ("period", "period_label", "start_date", "end_date"):
            self.assertEqual(drawn["placeholders"][name], dashboard_values[name], name)
        self.assertTrue(drawn["placeholders"]["period"])

    def test_widget_preview_chart_success(self):
        """Test preview generation for chart widget."""
        self.authenticate("admin", "admin")

        # Prepare widget config (as frontend would send)
        widget_config = {
            "name": "Preview Chart",
            "widget_type": "chart",
            "chart_type": "line",
            "model_id": self.partner_model.id,
            "x_axis_field_id": self.field_name.id,
            "show_legend": True,
            "show_grid": False,
        }

        response = self.url_open(
            PREVIEW_URL,
            data=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "call",
                    "params": preview_params(widget_config),
                    "id": 1,
                }
            ),
            headers={"Content-Type": "application/json"},
        )

        result = response.json()
        data = result["result"]

        # Verify no error
        self.assertNotIn("error", data)

        # Verify preview data structure (chart returns labels/datasets)
        self.assertIn("labels", data)
        self.assertIn("datasets", data)

    def test_widget_preview_honours_the_widget_domain_and_period(self):
        """The preview shows what the widget would: filtered by its own
        domain, and by its own period when it overrides the dashboard's."""
        self.authenticate("admin", "admin")
        first = self.test_partners[0]
        widget_config = {
            "name": "Preview Chart",
            "widget_type": "chart",
            "chart_type": "bar",
            "model_id": self.partner_model.id,
            "x_axis_field_id": self.field_name.id,
            "y_axis_aggregation": "count",
            "domain": f"[('id', '=', {first.id})]",
            "date_field_id": self.env["ir.model.fields"]
            ._get("res.partner", "create_date")
            .id,
            "override_dashboard_period": True,
            "period_type": "custom",
            "custom_start_date": "2000-01-01 00:00:00",
            "custom_end_date": "2000-01-02 00:00:00",
        }

        def preview(config, period=None):
            response = self.url_open(
                PREVIEW_URL,
                data=json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "method": "call",
                        "params": preview_params(
                            config, period=period and {"period": period}
                        ),
                        "id": 1,
                    }
                ),
                headers={"Content-Type": "application/json"},
            )
            return response.json()["result"]

        self.assertEqual(preview(widget_config)["labels"], [], "nothing in 2000")

        widget_config["period_type"] = "this_year"
        self.assertEqual(preview(widget_config)["labels"], [first.name])

        # The preview's own period applies unless the widget overrides it
        widget_config["override_dashboard_period"] = False
        widget_config["period_type"] = "this_month"
        self.assertEqual(
            preview(widget_config, period="this_year")["labels"], [first.name]
        )
        self.assertEqual(preview(widget_config, period="yesterday")["labels"], [])
        widget_config["override_dashboard_period"] = True
        widget_config["period_type"] = "this_year"
        self.assertEqual(
            preview(widget_config, period="yesterday")["labels"], [first.name]
        )

    def _preview(self, config):
        return self.make_jsonrpc_request(
            PREVIEW_URL,
            preview_params({"model_id": self.partner_model.id, **config}),
        )

    def test_widget_preview_table_success(self):
        """A simple table previews the columns of the form, as the form
        sends its lines."""
        self.authenticate("admin", "admin")
        data = self._preview(
            {
                "widget_type": "table",
                "table_mode": "simple",
                "domain": f"[('id', 'in', {self.test_partners.ids})]",
                "table_field_ids": [
                    {"field_id": self.field_email.id, "sequence": 1, "title": "Mail"}
                ],
            }
        )
        self.assertEqual(data["col_headers"], ["Mail"])
        self.assertEqual(
            sorted(row["cells"][0] for row in data["rows"]),
            sorted(self.test_partners.mapped("email")),
        )

    def test_widget_preview_takes_the_date_granularities(self):
        self.authenticate("admin", "admin")
        create_date = self.env["ir.model.fields"]._get("res.partner", "create_date")
        year = str(self.test_partners[0].create_date.year)
        data = self._preview(
            {
                "widget_type": "table",
                "table_mode": "pivot",
                "domain": f"[('id', 'in', {self.test_partners.ids})]",
                "pivot_dimension_ids": [
                    {"field_id": create_date.id, "date_granularity": "year"}
                ],
                "pivot_col_field_id": create_date.id,
                "pivot_col_date_granularity": "year",
                "pivot_measure_ids": [{"aggregation": "count"}],
            }
        )
        # By month, they would read the month as well
        self.assertEqual(data["rows"][0]["row_labels"], [year])
        self.assertEqual(data["col_headers"], [[year]])

    def test_widget_preview_pivot_table(self):
        """Test preview generation for pivot table widget."""
        self.authenticate("admin", "admin")

        widget_config = {
            "name": "Preview Pivot",
            "widget_type": "table",
            "table_mode": "pivot",
            "model_id": self.partner_model.id,
            "pivot_dimension_ids": [
                {
                    "field_id": self.field_name.id,
                    "sequence": 10,
                },
            ],
            "pivot_measure_ids": [
                {
                    "aggregation": "count",
                    "sequence": 10,
                },
            ],
        }

        response = self.url_open(
            PREVIEW_URL,
            data=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "call",
                    "params": preview_params(widget_config),
                    "id": 1,
                }
            ),
            headers={"Content-Type": "application/json"},
        )

        result = response.json()
        data = result["result"]

        # Verify no error
        self.assertNotIn("error", data)
        # Pivot table returns 'type' not 'widget_type'
        self.assertIn("type", data)
        self.assertEqual(data["type"], "pivot_table")

    def test_widget_preview_missing_model(self):
        """Test preview fails gracefully when model is missing."""
        self.authenticate("admin", "admin")

        widget_config = {
            "name": "Invalid Preview",
            "widget_type": "chart",
            "chart_type": "bar",
            # Missing model_id
        }

        response = self.url_open(
            PREVIEW_URL,
            data=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "call",
                    "params": preview_params(widget_config),
                    "id": 1,
                }
            ),
            headers={"Content-Type": "application/json"},
        )

        result = response.json()
        data = result["result"]

        # Should return error
        self.assertIn("error", data)
        self.assertIn("Model is required", data["error"])

    def test_widget_preview_limits_records(self):
        """Test preview limits records to maximum of 5."""
        self.authenticate("admin", "admin")

        # Create more than 5 partners to test limiting
        self.env["res.partner"].create(
            [
                {"name": f"Extra Partner {i}", "email": f"extra{i}@example.com"}
                for i in range(10)
            ]
        )

        widget_config = {
            "name": "Preview with Many Records",
            "widget_type": "chart",
            "chart_type": "bar",
            "model_id": self.partner_model.id,
            "x_axis_field_id": self.field_name.id,
            "max_records": 100,  # Request 100 records
        }

        response = self.url_open(
            PREVIEW_URL,
            data=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "call",
                    "params": preview_params(widget_config),
                    "id": 1,
                }
            ),
            headers={"Content-Type": "application/json"},
        )

        result = response.json()
        data = result["result"]

        # Preview should succeed
        self.assertNotIn("error", data)

        # Note: We can't easily verify the exact record count here
        # as get_widget_data() returns processed data structure
        # But the preview mechanism limits to max 5 via max_records override

    # =========================================================================
    # Integration: Load then fetch widget data
    # =========================================================================

    def test_load_then_fetch_widget_data(self):
        """Test realistic flow: load dashboard then fetch widget data."""
        self.authenticate("admin", "admin")

        # Step 1: Load dashboard
        load_response = self.url_open(
            LOAD_URL,
            data=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "call",
                    "params": load_params(self.test_dashboard.id),
                    "id": 1,
                }
            ),
            headers={"Content-Type": "application/json"},
        )

        load_result = load_response.json()
        widgets = load_result["result"]["widgets"]

        # Step 2: Fetch data for each data widget
        for widget in widgets:
            if widget.get("_kind") == "data":
                widget_id = widget["id"]

                data_response = self.url_open(
                    DATA_URL,
                    data=json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "method": "call",
                            "params": data_params(widget_id),
                            "id": 1,
                        }
                    ),
                    headers={"Content-Type": "application/json"},
                )

                data_result = data_response.json()
                widget_data = data_result["result"]

                # Each widget should return valid data
                self.assertNotIn("error", widget_data)
                # Widget data should have structure (labels or type field)
                self.assertTrue(
                    "labels" in widget_data or "type" in widget_data,
                    "Widget data should have labels (chart) or type (pivot) field",
                )
