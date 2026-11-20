"""Test dashboard and widget CRUD operations, relationships, and data integrity."""

from datetime import date, datetime, time, timedelta

import pytz

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger

from odoo.addons.mystic_reports_dataviz.tools.drilldown import drilldown_action


@tagged("post_install", "-at_install")
class TestDashboardWidgets(TransactionCase):
    """Test dashboard creation, widget management via polymorphic items."""

    @classmethod
    def setUpClass(cls):
        """Set up shared test data for all test methods."""
        super().setUpClass()
        cls.maxDiff = None

        # Model references
        cls.Dashboard = cls.env["mystic.dashboard"]
        cls.DashboardItem = cls.env["mystic.dashboard.item"]
        cls.Widget = cls.env["mystic.dashboard.widget"]
        cls.StaticWidget = cls.env["mystic.dashboard.static.widget"]
        cls.MultiWidget = cls.env["mystic.dashboard.multi.widget"]

        # Test data: partners for widget data source
        cls.partner_model = cls.env["ir.model"]._get("res.partner")
        cls.field_name = cls.env["ir.model.fields"]._get("res.partner", "name")
        cls.field_email = cls.env["ir.model.fields"]._get("res.partner", "email")
        cls.field_country = cls.env["ir.model.fields"]._get("res.partner", "country_id")

        cls.test_partners = cls.env["res.partner"].create(
            [
                {"name": "Test Partner 1", "email": "test1@example.com"},
                {"name": "Test Partner 2", "email": "test2@example.com"},
                {"name": "Test Partner 3", "email": "test3@example.com"},
            ]
        )

        # Base dashboard for testing
        cls.base_dashboard = cls.Dashboard.create(
            {
                "name": "Test Dashboard",
                "visibility": "private",
            }
        )

        # Field reference for date testing
        cls.field_create_date = cls.env["ir.model.fields"]._get(
            "res.partner", "create_date"
        )

    # =========================================================================
    # HELPER METHODS
    #
    # These helpers reduce boilerplate in tests by providing sensible defaults
    # for common widget/dashboard creation patterns. Use **kwargs to override
    # any default values when needed.
    # =========================================================================

    def _create_chart_widget(self, name="Test Chart", chart_type="bar", **kwargs):
        """Create a chart widget with sensible defaults."""
        values = {
            "name": name,
            "widget_type": "chart",
            "chart_type": chart_type,
            "model_id": self.partner_model.id,
            "x_axis_field_id": self.field_name.id,
        }
        values.update(kwargs)
        return self.Widget.create(values)

    def _create_table_widget(self, name="Test Table", fields=None, **kwargs):
        """Create a simple table widget with field configuration."""
        if fields is None:
            fields = [self.field_name, self.field_email]

        field_ids = [
            (0, 0, {"field_id": field.id, "sequence": idx * 10})
            for idx, field in enumerate(fields, start=1)
        ]

        values = {
            "name": name,
            "widget_type": "table",
            "table_mode": "simple",
            "model_id": self.partner_model.id,
            "table_field_ids": field_ids,
        }
        values.update(kwargs)
        return self.Widget.create(values)

    def _create_pivot_widget(
        self, name="Test Pivot", dimensions=None, measures=None, **kwargs
    ):
        """Create a pivot table widget with dimensions and measures."""
        if dimensions is None:
            dimensions = [(self.field_country, None)]  # (field, granularity)
        if measures is None:
            measures = [("count", None)]  # (aggregation, field)

        dimension_ids = [
            (
                0,
                0,
                {
                    "field_id": field.id,
                    "date_granularity": granularity,
                    "sequence": idx * 10,
                },
            )
            for idx, (field, granularity) in enumerate(dimensions, start=1)
        ]

        measure_ids = [
            (
                0,
                0,
                {
                    "aggregation": aggregation,
                    "field_id": field.id if field else False,
                    "sequence": idx * 10,
                },
            )
            for idx, (aggregation, field) in enumerate(measures, start=1)
        ]

        values = {
            "name": name,
            "widget_type": "table",
            "table_mode": "pivot",
            "model_id": self.partner_model.id,
            "pivot_dimension_ids": dimension_ids,
            "pivot_measure_ids": measure_ids,
        }
        values.update(kwargs)
        return self.Widget.create(values)

    def _create_static_widget(self, name="Test Text", static_type="text", **kwargs):
        """Create a static widget (text or page break)."""
        values = {
            "name": name,
            "static_type": static_type,
        }
        if static_type == "text":
            values.update(
                {
                    "text_content": "<p>Test content</p>",
                    "text_style": "paragraph",
                }
            )
        values.update(kwargs)
        return self.StaticWidget.create(values)

    def _create_dashboard(self, name="Test Dashboard", **kwargs):
        """Create a dashboard with sensible defaults."""
        values = {"name": name, "visibility": "private"}
        values.update(kwargs)
        return self.Dashboard.create(values)

    def _add_widget_to_dashboard(self, dashboard, widget, sequence=10, size="4"):
        """Create a dashboard item linking a widget to a dashboard."""
        widget_model = widget._name
        return self.DashboardItem.create(
            {
                "dashboard_id": dashboard.id,
                "item_model": widget_model,
                "item_id": widget.id,
                "sequence": sequence,
                "size": size,
            }
        )

    # =========================================================================
    # BAREBONES TESTS (1-4): Core dashboard and widget functionality
    # =========================================================================

    def test_dashboard_create_basic(self):
        """Test basic dashboard creation and initial state."""
        dashboard = self.Dashboard.create(
            {
                "name": "New Dashboard",
                "visibility": "private",
            }
        )

        # Verify basic fields
        self.assertRecordValues(
            dashboard,
            [
                {
                    "name": "New Dashboard",
                    "visibility": "private",
                    "active": True,
                    "system": False,
                }
            ],
        )

        # Verify computed fields
        self.assertEqual(dashboard.widget_count, 0)
        self.assertTrue(dashboard.is_owner)
        self.assertTrue(dashboard.can_edit)

        # Verify no items
        self.assertEqual(len(dashboard.item_ids), 0)

    def test_dashboard_add_widgets_via_items(self):
        """Test adding all 4 widget types to dashboard via item creation."""
        # Create 4 widgets
        chart_widget = self.Widget.create(
            {
                "name": "Test Bar Chart",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": self.partner_model.id,
                "x_axis_field_id": self.field_name.id,
            }
        )

        table_widget = self.Widget.create(
            {
                "name": "Test Table",
                "widget_type": "table",
                "table_mode": "simple",
                "model_id": self.partner_model.id,
                "table_field_ids": [
                    (
                        0,
                        0,
                        {
                            "field_id": self.field_name.id,
                            "sequence": 10,
                        },
                    ),
                ],
            }
        )

        text_widget = self.StaticWidget.create(
            {
                "name": "Test Heading",
                "static_type": "text",
                "text_content": "<h1>Test</h1>",
                "text_style": "heading_1",
            }
        )

        page_break = self.StaticWidget.create(
            {
                "name": "Page Break",
                "static_type": "page_break",
            }
        )

        # Create dashboard items linking each widget
        chart_item = self.DashboardItem.create(
            {
                "dashboard_id": self.base_dashboard.id,
                "item_model": "mystic.dashboard.widget",
                "item_id": chart_widget.id,
                "sequence": 10,
                "size": "4",
            }
        )

        table_item = self.DashboardItem.create(
            {
                "dashboard_id": self.base_dashboard.id,
                "item_model": "mystic.dashboard.widget",
                "item_id": table_widget.id,
                "sequence": 20,
                "size": "2",
            }
        )

        text_item = self.DashboardItem.create(
            {
                "dashboard_id": self.base_dashboard.id,
                "item_model": "mystic.dashboard.static.widget",
                "item_id": text_widget.id,
                "sequence": 30,
                "size": "4",
            }
        )

        self.DashboardItem.create(
            {
                "dashboard_id": self.base_dashboard.id,
                "item_model": "mystic.dashboard.static.widget",
                "item_id": page_break.id,
                "sequence": 40,
                "size": "4",
            }
        )

        # Verify polymorphic references
        self.assertEqual(chart_item.item_name, "Test Bar Chart")

        self.assertEqual(table_item.item_name, "Test Table")

        self.assertEqual(text_item.item_name, "Test Heading")

        # Verify dashboard computed fields
        self.assertEqual(self.base_dashboard.widget_count, 4)
        self.assertEqual(len(self.base_dashboard.item_ids), 4)

    def test_widget_deletion_cascade_to_item(self):
        """Test feature flag delete_widget_with_item behavior."""
        # Create widget and item
        widget = self.Widget.create(
            {
                "name": "Temporary Widget",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": self.partner_model.id,
                "x_axis_field_id": self.field_name.id,
            }
        )

        dashboard = self.Dashboard.create(
            {
                "name": "Temp Dashboard",
                "visibility": "private",
            }
        )

        item = self.DashboardItem.create(
            {
                "dashboard_id": dashboard.id,
                "item_model": "mystic.dashboard.widget",
                "item_id": widget.id,
                "sequence": 10,
            }
        )

        widget_id = widget.id

        # Delete item
        item.unlink()

        # Widget should be deleted if flag is True
        widget_exists = self.Widget.search([("id", "=", widget_id)])
        self.assertFalse(widget_exists, "Widget should be deleted with item")

    def _text(self, name):
        return self.StaticWidget.create(
            {"name": name, "static_type": "text", "text_content": "<p>Text</p>"}
        )

    def _item(self, dashboard, widget, **values):
        return self.DashboardItem.create(
            {
                "dashboard_id": dashboard.id,
                "item_model": widget._name,
                "item_id": widget.id,
                **values,
            }
        )

    def test_a_deleted_dashboard_takes_the_widgets_only_it_holds(self):
        dashboard, other = self.Dashboard.create([{"name": "Gone"}, {"name": "Kept"}])
        chart = self.Widget.create(
            {
                "name": "Chart",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": self.partner_model.id,
                "x_axis_field_id": self.field_country.id,
            }
        )
        archived, shared = self._text("Archived"), self._text("Shared")
        self._item(dashboard, chart)
        self._item(dashboard, archived, active=False)
        self._item(dashboard, shared)
        self._item(other, shared)

        dashboard.unlink()

        self.assertFalse(chart.exists())
        self.assertFalse(archived.exists())
        self.assertTrue(shared.exists())

    def test_a_deleted_item_keeps_a_widget_another_item_holds(self):
        dashboard, other = self.Dashboard.create([{"name": "One"}, {"name": "Two"}])
        shared = self._text("Shared")
        item = self._item(dashboard, shared)
        self._item(other, shared, active=False)

        item.unlink()

        self.assertTrue(shared.exists())

    def test_widget_clone_via_copy(self):
        """Test widget.copy() method for cloning."""
        # Create complex chart widget
        widget = self.Widget.create(
            {
                "name": "Original Chart",
                "widget_type": "chart",
                "chart_type": "line",
                "model_id": self.partner_model.id,
                "x_axis_field_id": self.field_name.id,
                "show_legend": True,
                "show_grid": True,
            }
        )

        # Clone widget
        cloned = widget.copy()

        # Verify clone exists and has correct properties
        self.assertTrue(" copy" in cloned.name)
        self.assertEqual(cloned.widget_type, widget.widget_type)
        self.assertEqual(cloned.chart_type, widget.chart_type)
        self.assertEqual(cloned.model_id, widget.model_id)
        self.assertEqual(cloned.x_axis_field_id, widget.x_axis_field_id)
        self.assertFalse(cloned.system)
        self.assertNotEqual(cloned.id, widget.id)

    def test_widget_archive_behavior(self):
        """Test widget archiving (active=False)."""
        # Create widget and item
        widget = self.Widget.create(
            {
                "name": "Archive Test Widget",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": self.partner_model.id,
                "x_axis_field_id": self.field_name.id,
            }
        )

        dashboard = self.Dashboard.create(
            {
                "name": "Archive Test Dashboard",
                "visibility": "private",
            }
        )

        item = self.DashboardItem.create(
            {
                "dashboard_id": dashboard.id,
                "item_model": "mystic.dashboard.widget",
                "item_id": widget.id,
                "sequence": 10,
            }
        )

        # Archive widget
        widget.active = False

        # Verify item still exists
        self.assertTrue(item.exists())

        # Verify get_widget_data returns placeholder
        data = widget.get_widget_data()
        # Should return deleted/placeholder state
        self.assertTrue(data.get("is_deleted") or data.get("widget_type") == "deleted")

    def test_item_computed_fields(self):
        """Test all computed fields on dashboard items."""
        # Create chart widget and item
        widget = self.Widget.create(
            {
                "name": "Computed Test Widget",
                "widget_type": "chart",
                "chart_type": "pie",
                "model_id": self.partner_model.id,
                "x_axis_field_id": self.field_name.id,
            }
        )

        dashboard = self.Dashboard.create(
            {
                "name": "Computed Test Dashboard",
                "visibility": "private",
            }
        )

        item = self.DashboardItem.create(
            {
                "dashboard_id": dashboard.id,
                "item_model": "mystic.dashboard.widget",
                "item_id": widget.id,
                "sequence": 10,
            }
        )

        # Verify computed fields
        self.assertEqual(item.item_name, widget.name)
        self.assertIn("Chart", item.item_type_display)

    def test_table_widget_with_fields(self):
        """Test table widget with O2M field configuration."""
        # Create simple table widget with fields
        table_widget = self.Widget.create(
            {
                "name": "Test Table with Fields",
                "widget_type": "table",
                "table_mode": "simple",
                "model_id": self.partner_model.id,
                "table_field_ids": [
                    (
                        0,
                        0,
                        {
                            "field_id": self.field_name.id,
                            "sequence": 10,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "field_id": self.field_email.id,
                            "sequence": 20,
                        },
                    ),
                ],
            }
        )

        # Verify fields are linked
        self.assertEqual(len(table_widget.table_field_ids), 2)

        # Clone widget
        cloned = table_widget.copy()

        # Verify O2M records are also copied
        self.assertEqual(len(cloned.table_field_ids), 2)
        self.assertNotEqual(
            cloned.table_field_ids[0].id, table_widget.table_field_ids[0].id
        )
        self.assertNotEqual(
            cloned.table_field_ids[1].id, table_widget.table_field_ids[1].id
        )

    def test_table_mode_pivot_widget_with_fields(self):
        """Test pivot table widget with O2M dimension and measure configuration."""
        # Create pivot table widget with dimensions and measures
        pivot_widget = self.Widget.create(
            {
                "name": "Test Pivot Table",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": self.partner_model.id,
                "pivot_dimension_ids": [
                    (
                        0,
                        0,
                        {
                            "field_id": self.field_country.id,
                            "sequence": 10,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "field_id": self.field_name.id,
                            "sequence": 20,
                        },
                    ),
                ],
                "pivot_measure_ids": [
                    (
                        0,
                        0,
                        {
                            "aggregation": "count",
                            "sequence": 10,
                        },
                    ),
                ],
            }
        )

        # Verify dimensions and measures are linked
        self.assertEqual(len(pivot_widget.pivot_dimension_ids), 2)
        self.assertEqual(len(pivot_widget.pivot_measure_ids), 1)

        # Verify basic fields
        self.assertRecordValues(
            pivot_widget,
            [
                {
                    "name": "Test Pivot Table",
                    "widget_type": "table",
                    "table_mode": "pivot",
                    "active": True,
                    "system": False,
                }
            ],
        )

        # Clone widget
        cloned = pivot_widget.copy()

        # Verify O2M records are also copied
        self.assertEqual(len(cloned.pivot_dimension_ids), 2)
        self.assertEqual(len(cloned.pivot_measure_ids), 1)

        # Verify cloned O2M records have different IDs
        self.assertNotEqual(
            cloned.pivot_dimension_ids[0].id, pivot_widget.pivot_dimension_ids[0].id
        )
        self.assertNotEqual(
            cloned.pivot_dimension_ids[1].id, pivot_widget.pivot_dimension_ids[1].id
        )
        self.assertNotEqual(
            cloned.pivot_measure_ids[0].id, pivot_widget.pivot_measure_ids[0].id
        )

        # Verify cloned dimensions/measures have same configuration
        cloned_dims = cloned.pivot_dimension_ids.sorted("sequence")
        original_dims = pivot_widget.pivot_dimension_ids.sorted("sequence")
        self.assertEqual(cloned_dims[0].field_id, original_dims[0].field_id)
        self.assertEqual(cloned_dims[1].field_id, original_dims[1].field_id)

        cloned_measures = cloned.pivot_measure_ids.sorted("sequence")
        pivot_widget.pivot_measure_ids.sorted("sequence")
        # Measure is count (no field)
        self.assertFalse(cloned_measures[0].field_id)
        self.assertEqual(cloned_measures[0].aggregation, "count")

    def test_static_widget_text_type(self):
        """Test static text widget configuration."""
        # Create text widget with HTML content
        text_widget = self.StaticWidget.create(
            {
                "name": "Test Heading Widget",
                "static_type": "text",
                "text_content": "<h1>Test Content</h1>",
                "text_style": "heading_1",
                "text_align": "center",
                "show_background": True,
            }
        )

        # Verify all text fields
        self.assertRecordValues(
            text_widget,
            [
                {
                    "name": "Test Heading Widget",
                    "static_type": "text",
                    "text_content": "<h1>Test Content</h1>",
                    "text_style": "heading_1",
                    "text_align": "center",
                    "show_background": True,
                }
            ],
        )

        # Call get_widget_data and verify structure
        data = text_widget.get_widget_data()
        self.assertEqual(data["widget_type"], "text_line")
        self.assertEqual(data["text_style"], "heading_1")
        self.assertEqual(data["text_align"], "center")
        self.assertTrue(data["show_background"])

    def test_static_widget_page_break(self):
        """Test page break widget."""
        # Create page break widget
        page_break = self.StaticWidget.create(
            {
                "name": "Test Page Break",
                "static_type": "page_break",
            }
        )

        # Verify basic fields
        self.assertRecordValues(
            page_break,
            [
                {
                    "name": "Test Page Break",
                    "static_type": "page_break",
                }
            ],
        )

        # Call get_widget_data and verify structure
        data = page_break.get_widget_data()
        self.assertEqual(data["widget_type"], "page_break")

    def test_dashboard_copy_with_all_widgets(self):
        """Test dashboard.copy() creates complete deep copy with all widget types."""
        dashboard = self._create_dashboard("Original Dashboard")

        # Create widgets using helpers
        chart_widget = self._create_chart_widget("Chart Widget", show_legend=True)
        table_widget = self._create_table_widget("Table Widget")
        static_widget = self._create_static_widget(
            "Text Widget", text_content="<h2>Section</h2>", text_style="heading_2"
        )

        # Add to dashboard
        self._add_widget_to_dashboard(dashboard, chart_widget, sequence=10)
        self._add_widget_to_dashboard(dashboard, table_widget, sequence=20, size="2")
        self._add_widget_to_dashboard(dashboard, static_widget, sequence=30)

        # Copy dashboard
        copied_dashboard = dashboard.copy()

        # Verify dashboard copy
        self.assertEqual(copied_dashboard.name, "Original Dashboard (copy)")
        self.assertFalse(copied_dashboard.system)
        self.assertEqual(copied_dashboard.visibility, dashboard.visibility)
        self.assertNotEqual(copied_dashboard.id, dashboard.id)

        # Verify items were copied
        self.assertEqual(len(copied_dashboard.item_ids), 3)
        self.assertNotEqual(
            copied_dashboard.item_ids.ids, dashboard.item_ids.ids, "Items should be new"
        )

        # Verify widgets were copied (not shared)
        copied_items = copied_dashboard.item_ids.sorted("sequence")
        dashboard.item_ids.sorted("sequence")

        # Chart widget
        copied_chart_id = copied_items[0].item_id
        self.assertNotEqual(copied_chart_id, chart_widget.id, "Widget should be copied")
        copied_chart = self.Widget.browse(copied_chart_id)
        self.assertEqual(copied_chart.name, "Chart Widget")
        self.assertEqual(copied_chart.widget_type, chart_widget.widget_type)
        self.assertEqual(copied_chart.chart_type, chart_widget.chart_type)
        self.assertEqual(copied_chart.show_legend, chart_widget.show_legend)

        # Table widget with fields
        copied_table_id = copied_items[1].item_id
        self.assertNotEqual(copied_table_id, table_widget.id, "Widget should be copied")
        copied_table = self.Widget.browse(copied_table_id)
        self.assertEqual(copied_table.name, "Table Widget")
        self.assertEqual(len(copied_table.table_field_ids), 2)
        self.assertEqual(
            copied_table.table_field_ids[0].field_id,
            table_widget.table_field_ids[0].field_id,
        )

        # Static widget
        copied_static_id = copied_items[2].item_id
        self.assertNotEqual(
            copied_static_id, static_widget.id, "Widget should be copied"
        )
        copied_static = self.StaticWidget.browse(copied_static_id)
        self.assertEqual(copied_static.name, "Text Widget")
        self.assertEqual(copied_static.text_content, static_widget.text_content)

    def test_system_widget_copy_not_marked_system(self):
        """Test that copying system widget creates non-system copy."""
        # Create system widget
        system_widget = self.Widget.with_context(from_install=True).create(
            {
                "name": "System Widget",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": self.partner_model.id,
                "x_axis_field_id": self.field_name.id,
                "system": True,
            }
        )

        # Copy widget
        copied = system_widget.copy()

        # Verify copy is not system
        self.assertFalse(copied.system)
        self.assertEqual(copied.name, "System Widget copy")

        heading = self.env["mystic.dashboard.static.widget"].create(
            {
                "name": "System Heading",
                "static_type": "text",
                "text_content": "<p>Heading</p>",
                "system": True,
            }
        )
        self.assertFalse(heading.copy().system)
        sources = self.MultiWidget.create({"name": "System Sources", "system": True})
        self.assertFalse(sources.copy().system)

    def test_system_dashboard_copy_not_marked_system(self):
        """Test that copying system dashboard creates non-system copy."""
        # Create system dashboard
        system_dashboard = self.Dashboard.with_context(from_install=True).create(
            {
                "name": "System Dashboard",
                "visibility": "private",
                "system": True,
            }
        )

        # Copy dashboard
        copied = system_dashboard.copy()

        # Verify copy is not system
        self.assertFalse(copied.system)
        self.assertEqual(copied.name, "System Dashboard (copy)")

    def test_widget_copy_name_behavior_differs_by_context(self):
        """Test widgets get copy suffix only when copied directly, not via dashboard copy."""
        # Create dashboard with multiple widget types
        dashboard = self._create_dashboard("Original Dashboard")

        chart_widget = self._create_chart_widget("Sales Chart", "bar")
        static_widget = self._create_static_widget("Header", "text")
        multi_widget = self.MultiWidget.create(
            {
                "name": "Multi Chart",
                "chart_type": "mixed",
                "x_axis_interval": "month",
            }
        )

        self._add_widget_to_dashboard(dashboard, chart_widget)
        self._add_widget_to_dashboard(dashboard, static_widget)
        self.DashboardItem.create(
            {
                "dashboard_id": dashboard.id,
                "item_model": "mystic.dashboard.multi.widget",
                "item_id": multi_widget.id,
                "sequence": 30,
                "size": "4",
            }
        )

        # Test 1: a widget copied alone is named "<name> copy", whatever its kind
        self.assertEqual(
            [
                widget.copy().name
                for widget in (chart_widget, static_widget, multi_widget)
            ],
            ["Sales Chart copy", "Header copy", "Multi Chart copy"],
        )

        # Test 2: Dashboard copy preserves widget names (no suffix)
        copied_dashboard = dashboard.copy()
        self.assertEqual(copied_dashboard.name, "Original Dashboard (copy)")

        # Get copied widgets
        copied_items = copied_dashboard.item_ids.sorted("sequence")
        self.assertEqual(len(copied_items), 3)

        copied_chart = self.Widget.browse(copied_items[0].item_id)
        copied_static = self.StaticWidget.browse(copied_items[1].item_id)
        copied_multi = self.MultiWidget.browse(copied_items[2].item_id)

        # Verify widget names preserved (no copy suffix)
        self.assertEqual(copied_chart.name, "Sales Chart")
        self.assertEqual(copied_static.name, "Header")
        self.assertEqual(copied_multi.name, "Multi Chart")

    def test_dashboard_custom_date_domain_uses_user_timezone_for_datetime_field(self):
        widget = self._create_chart_widget(
            date_field_id=self.field_create_date.id,
        ).with_context(tz="Europe/Kyiv")

        domain = widget.with_context(
            dashboard_period="custom",
            dashboard_custom_start=datetime(2026, 8, 18, 21, 0),
            dashboard_custom_end=datetime(2026, 8, 19, 20, 59, 59),
            dashboard_filter_type="date",
        )._build_period_domain()

        self.assertEqual(
            domain,
            [
                ("create_date", ">=", datetime(2026, 8, 18, 21, 0)),
                ("create_date", "<=", datetime(2026, 8, 19, 20, 59, 59, 999999)),
            ],
        )

    def test_dashboard_custom_datetime_domain_keeps_utc_bounds_for_datetime_field(self):
        widget = self._create_chart_widget(
            date_field_id=self.field_create_date.id,
        ).with_context(tz="Europe/Kyiv")

        domain = widget.with_context(
            dashboard_period="custom",
            dashboard_custom_start=datetime(2026, 8, 19, 7, 30),
            dashboard_custom_end=datetime(2026, 8, 19, 8, 45),
            dashboard_filter_type="datetime",
        )._build_period_domain()

        self.assertEqual(
            domain,
            [
                ("create_date", ">=", datetime(2026, 8, 19, 7, 30)),
                ("create_date", "<=", datetime(2026, 8, 19, 8, 45)),
            ],
        )

    def _users_source(self, domain):
        """A multi-source chart counting the users ``domain`` selects."""
        multi_widget = self.MultiWidget.create(
            {"name": "Users", "chart_type": "bar", "x_axis_interval": "year"}
        )
        source = self.env["mystic.dashboard.multi.widget.data.source"].create(
            {
                "multi_widget_id": multi_widget.id,
                "label": "Users",
                "model_id": self.env["ir.model"]._get("res.users").id,
                "date_field_id": self.env["ir.model.fields"]
                ._get("res.users", "create_date")
                .id,
                "domain": domain,
            }
        )
        return multi_widget, source

    def test_a_multi_source_filter_is_evaluated_as_a_widget_s(self):
        """It may use ``datetime``, as a widget's filter does."""
        self.env["res.users"].create({"name": "Probe", "login": "multi_source_probe"})
        multi_widget, source = self._users_source(
            "[('login', '=', 'multi_source_probe'), "
            "('create_date', '>', datetime.datetime(2000, 1, 1))]"
        )

        values, _labels = multi_widget._fetch_source_data(source)
        self.assertEqual(sum(values.values()), 1)

    @mute_logger("odoo.addons.mystic_reports_utils.models.domain_mixin")
    def test_a_multi_source_filter_that_is_not_a_list_selects_nothing(self):
        """``False`` is no domain: Odoo refuses to join it with the dashboard
        period, which would fail the whole chart, every source included. The
        years of the period are shown, at zero."""
        multi_widget, source = self._users_source("[]")
        # Past the domain check, which guards saves, not what a row holds
        self.env.cr.execute(
            "UPDATE mystic_dashboard_multi_widget_data_source SET domain = 'False' "
            "WHERE id = %s",
            (source.id,),
        )
        source.invalidate_recordset(["domain"])

        values, _labels = multi_widget.with_context(
            dashboard_period="custom",
            dashboard_custom_start=datetime(2000, 1, 1),
            dashboard_custom_end=datetime(2100, 1, 1),
            dashboard_filter_type="datetime",
        )._fetch_source_data(source)
        self.assertEqual(set(values.values()), {0})

    def test_a_drill_down_opens_where_the_model_s_action_needs_a_record(self):
        """The model's only action may expect a record's button to open it."""
        group_sets = self.env.ref("mystic_reports_dashboard.action_dataviz_group_set")
        group_sets.context = "{'default_name': active_id}"

        action = drilldown_action(
            self.env, "dataviz.group.set", [("id", "=", 0)], "Sets"
        )

        # The model's own action, without the context it cannot evaluate
        self.assertEqual(action["view_mode"], group_sets.view_mode)
        self.assertNotIn("default_name", action["context"])

    def test_multi_widget_custom_date_domain_uses_user_timezone_for_datetime_field(
        self,
    ):
        multi_widget = self.MultiWidget.create(
            {
                "name": "Timezone Multi Chart",
                "chart_type": "mixed",
                "x_axis_interval": "day",
            }
        ).with_context(tz="Europe/Kyiv")
        source = self.env["mystic.dashboard.multi.widget.data.source"].create(
            {
                "multi_widget_id": multi_widget.id,
                "label": "Partners",
                "model_id": self.partner_model.id,
                "date_field_id": self.field_create_date.id,
            }
        )
        chart = multi_widget.with_context(
            dashboard_period="custom",
            dashboard_custom_start=datetime(2026, 8, 18, 21, 0),
            dashboard_custom_end=datetime(2026, 8, 19, 20, 59, 59),
            dashboard_filter_type="date",
        )._source_chart(source)

        domain = chart._build_period_domain()

        self.assertEqual(
            domain,
            [
                ("create_date", ">=", datetime(2026, 8, 18, 21, 0)),
                ("create_date", "<=", datetime(2026, 8, 19, 20, 59, 59, 999999)),
            ],
        )

    def test_widget_fixed_start_domain_uses_user_local_midnight_for_datetime_field(
        self,
    ):
        widget = self._create_chart_widget(
            date_field_id=self.field_create_date.id,
            period_type="fixed_start",
            fixed_start_date=date(2026, 8, 19),
        ).with_context(tz="Europe/Kyiv")

        before = fields.Datetime.now()
        domain = widget._build_period_domain()
        after = fields.Datetime.now()

        self.assertEqual(domain[0], ("create_date", ">=", datetime(2026, 8, 18, 21, 0)))
        end_field, end_op, end_value = domain[1]
        self.assertEqual((end_field, end_op), ("create_date", "<="))
        self.assertTrue(before <= end_value <= after)

    def test_get_user_timezone_falls_back_to_utc_for_unknown_timezone(self):
        widget = self.Widget.with_context(tz="Not/ARealZone")

        self.assertEqual(widget._get_user_timezone(), pytz.UTC)

    def test_mystic_period_is_anchored_on_the_dashboard_period(self):
        week_to_end = self.env["mystic.period"].create(
            {"kind": "before_end", "span": 7, "unit": "day"}
        )
        widget = self._create_chart_widget(
            date_field_id=self.field_create_date.id,
            override_dashboard_period=True,
            period_type="mystic_period",
            mystic_period_id=week_to_end.id,
        ).with_context(
            tz="Europe/Kyiv",
            dashboard_period="custom",
            # 08:00 to 08:00 Kyiv, 24-25.09
            dashboard_custom_start=datetime(2026, 9, 24, 5, 0),
            dashboard_custom_end=datetime(2026, 9, 25, 5, 0),
            dashboard_filter_type="datetime",
        )

        domain = widget._build_domain()

        # Seven whole Kyiv days, 19.09 to 25.09, in UTC
        self.assertEqual(
            domain,
            [
                "&",
                ("create_date", ">=", datetime(2026, 9, 18, 21, 0)),
                ("create_date", "<=", datetime(2026, 9, 25, 20, 59, 59, 999999)),
            ],
        )

    def test_mystic_period_must_be_chosen_with_its_period_type(self):
        with self.assertRaises(ValidationError):
            self._create_chart_widget(
                date_field_id=self.field_create_date.id,
                override_dashboard_period=True,
                period_type="mystic_period",
            )

    def _week_to_yesterday(self):
        return self.env["mystic.period"].create(
            {"kind": "to_date", "span": 7, "unit": "day", "include_anchor": False}
        )

    def _local_midnight_utc(self, widget, days_ago):
        today = fields.Datetime.context_timestamp(widget, fields.Datetime.now()).date()
        return widget._user_datetime_to_utc(
            datetime.combine(today - timedelta(days=days_ago), time.min)
        )

    def test_dashboard_predefined_period_filters_every_widget(self):
        widget = self._create_chart_widget(
            date_field_id=self.field_create_date.id,
        ).with_context(
            tz="Europe/Kyiv",
            dashboard_period="mystic_period",
            dashboard_period_id=self._week_to_yesterday().id,
            dashboard_filter_type="datetime",
        )

        domain = widget._build_domain()

        self.assertEqual(
            domain,
            [
                "&",
                ("create_date", ">=", self._local_midnight_utc(widget, 7)),
                (
                    "create_date",
                    "<=",
                    self._local_midnight_utc(widget, 0) - timedelta(microseconds=1),
                ),
            ],
        )

    def test_widget_period_is_anchored_on_a_predefined_dashboard_period(self):
        previous = self.env["mystic.period"].create({"kind": "previous"})
        widget = self._create_chart_widget(
            date_field_id=self.field_create_date.id,
            override_dashboard_period=True,
            period_type="mystic_period",
            mystic_period_id=previous.id,
        ).with_context(
            tz="Europe/Kyiv",
            dashboard_period="mystic_period",
            dashboard_period_id=self._week_to_yesterday().id,
        )

        domain = widget._build_domain()

        # The seven days before the dashboard's seven days to yesterday
        self.assertEqual(
            domain,
            [
                "&",
                ("create_date", ">=", self._local_midnight_utc(widget, 14)),
                (
                    "create_date",
                    "<=",
                    self._local_midnight_utc(widget, 7) - timedelta(microseconds=1),
                ),
            ],
        )

    def test_multi_widget_source_follows_a_predefined_dashboard_period(self):
        multi_widget = self.MultiWidget.create(
            {
                "name": "Predefined Multi",
                "chart_type": "mixed",
                "x_axis_interval": "day",
            }
        ).with_context(tz="Europe/Kyiv")
        source = self.env["mystic.dashboard.multi.widget.data.source"].create(
            {
                "multi_widget_id": multi_widget.id,
                "label": "Partners",
                "model_id": self.partner_model.id,
                "date_field_id": self.field_create_date.id,
            }
        )

        chart = multi_widget.with_context(
            dashboard_period="mystic_period",
            dashboard_period_id=self._week_to_yesterday().id,
            dashboard_filter_type="datetime",
        )._source_chart(source)

        domain = chart._build_period_domain()

        self.assertEqual(
            domain,
            [
                ("create_date", ">=", self._local_midnight_utc(multi_widget, 7)),
                (
                    "create_date",
                    "<=",
                    self._local_midnight_utc(multi_widget, 0)
                    - timedelta(microseconds=1),
                ),
            ],
        )

    def test_a_deleted_predefined_period_filters_nothing(self):
        widget = self._create_chart_widget(date_field_id=self.field_create_date.id)

        domain = widget.with_context(
            dashboard_period="mystic_period",
            dashboard_period_id=999999,
            dashboard_filter_type="datetime",
        )._build_period_domain()

        self.assertEqual(domain, [])

    def test_period_context_carries_the_predefined_period(self):
        context = self.env["mystic.dashboard.period.mixin"]._dashboard_period_context(
            {"period": "mystic_period", "period_id": "7"}
        )

        self.assertEqual(context["dashboard_period"], "mystic_period")
        self.assertEqual(context["dashboard_period_id"], 7)

    def test_default_predefined_period_round_trips_through_the_config(self):
        period = self._week_to_yesterday()
        dashboard = self.Dashboard.create({"name": "Opens on a predefined period"})

        dashboard.write(
            {"default_period": "mystic_period", "default_period_id": period.id}
        )

        self.assertEqual(
            dashboard.default_config,
            {
                "period": "mystic_period",
                "filterType": "datetime",
                "periodId": period.id,
            },
        )
        dashboard.invalidate_recordset(["default_period", "default_period_id"])
        self.assertEqual(dashboard.default_period_id, period)

        dashboard.default_period = "this_week"
        self.assertNotIn("periodId", dashboard.default_config)
        dashboard.invalidate_recordset(["default_period", "default_period_id"])
        self.assertFalse(dashboard.default_period_id)
