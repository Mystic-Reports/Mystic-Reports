"""Test dashboard and widget CRUD operations, relationships, and data integrity."""

from datetime import date, datetime, time, timedelta

import pytz

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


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

    def test_widget_creation_all_types(self):
        """Test creating one of each widget type and verify structure."""
        # Create chart widget
        chart_widget = self.Widget.create(
            {
                "name": "Test Bar Chart",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": self.partner_model.id,
                "x_axis_field_id": self.field_name.id,
            }
        )

        self.assertRecordValues(
            chart_widget,
            [
                {
                    "name": "Test Bar Chart",
                    "widget_type": "chart",
                    "chart_type": "bar",
                    "active": True,
                    "system": False,
                }
            ],
        )

        # Create table widget with required fields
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

        self.assertRecordValues(
            table_widget,
            [
                {
                    "name": "Test Table",
                    "widget_type": "table",
                    "table_mode": "simple",
                    "active": True,
                    "system": False,
                }
            ],
        )

        # Create text widget
        text_widget = self.StaticWidget.create(
            {
                "name": "Test Heading",
                "static_type": "text",
                "text_content": "<h1>Test Content</h1>",
                "text_style": "heading_1",
                "text_align": "center",
            }
        )

        self.assertRecordValues(
            text_widget,
            [
                {
                    "name": "Test Heading",
                    "static_type": "text",
                    "text_style": "heading_1",
                    "text_align": "center",
                    "active": True,
                    "system": False,
                }
            ],
        )

        # Create page break widget
        page_break = self.StaticWidget.create(
            {
                "name": "Page Break",
                "static_type": "page_break",
            }
        )

        self.assertRecordValues(
            page_break,
            [
                {
                    "name": "Page Break",
                    "static_type": "page_break",
                    "active": True,
                    "system": False,
                }
            ],
        )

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

        page_break_item = self.DashboardItem.create(
            {
                "dashboard_id": self.base_dashboard.id,
                "item_model": "mystic.dashboard.static.widget",
                "item_id": page_break.id,
                "sequence": 40,
                "size": "4",
            }
        )

        # Verify polymorphic references
        self.assertEqual(chart_item.item_model, "mystic.dashboard.widget")
        self.assertEqual(chart_item.item_id, chart_widget.id)
        self.assertEqual(chart_item.item_name, "Test Bar Chart")

        self.assertEqual(table_item.item_model, "mystic.dashboard.widget")
        self.assertEqual(table_item.item_id, table_widget.id)
        self.assertEqual(table_item.item_name, "Test Table")

        self.assertEqual(text_item.item_model, "mystic.dashboard.static.widget")
        self.assertEqual(text_item.item_id, text_widget.id)
        self.assertEqual(text_item.item_name, "Test Heading")

        self.assertEqual(page_break_item.item_model, "mystic.dashboard.static.widget")
        self.assertEqual(page_break_item.item_id, page_break.id)

        # Verify dashboard computed fields
        self.assertEqual(self.base_dashboard.widget_count, 4)
        self.assertEqual(len(self.base_dashboard.item_ids), 4)

    def test_dashboard_load_all_widgets(self):
        """Test complete dashboard loading with all widget types."""
        # Create dashboard with 4 widgets
        dashboard = self.Dashboard.create(
            {
                "name": "Full Dashboard",
                "visibility": "private",
            }
        )

        chart_widget = self.Widget.create(
            {
                "name": "Chart Widget",
                "widget_type": "chart",
                "chart_type": "line",
                "model_id": self.partner_model.id,
                "x_axis_field_id": self.field_name.id,
            }
        )

        table_widget = self.Widget.create(
            {
                "name": "Table Widget",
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
                "name": "Heading Widget",
                "static_type": "text",
                "text_content": "<h2>Section</h2>",
                "text_style": "heading_2",
            }
        )

        page_break = self.StaticWidget.create(
            {
                "name": "Break",
                "static_type": "page_break",
            }
        )

        # Create items in specific order
        self.DashboardItem.create(
            [
                {
                    "dashboard_id": dashboard.id,
                    "item_model": "mystic.dashboard.widget",
                    "item_id": chart_widget.id,
                    "sequence": 5,
                    "size": "2",
                },
                {
                    "dashboard_id": dashboard.id,
                    "item_model": "mystic.dashboard.static.widget",
                    "item_id": text_widget.id,
                    "sequence": 10,
                    "size": "4",
                },
                {
                    "dashboard_id": dashboard.id,
                    "item_model": "mystic.dashboard.widget",
                    "item_id": table_widget.id,
                    "sequence": 15,
                    "size": "3",
                },
                {
                    "dashboard_id": dashboard.id,
                    "item_model": "mystic.dashboard.static.widget",
                    "item_id": page_break.id,
                    "sequence": 20,
                    "size": "4",
                },
            ]
        )

        # Verify items loaded in correct order
        items = dashboard.item_ids.sorted("sequence")
        self.assertEqual(len(items), 4)

        # Verify first item (chart)
        chart_item = items[0]
        self.assertEqual(chart_item.item_model, "mystic.dashboard.widget")
        self.assertEqual(chart_item.item_name, "Chart Widget")
        self.assertIn("Chart", chart_item.item_type_display)

        # Verify second item (text)
        text_item = items[1]
        self.assertEqual(text_item.item_model, "mystic.dashboard.static.widget")
        self.assertEqual(text_item.item_name, "Heading Widget")
        self.assertIn("Heading", text_item.item_type_display)

        # Verify third item (table)
        table_item = items[2]
        self.assertEqual(table_item.item_model, "mystic.dashboard.widget")
        self.assertEqual(table_item.item_name, "Table Widget")
        self.assertIn("Table", table_item.item_type_display)

        # Verify fourth item (page break)
        break_item = items[3]
        self.assertEqual(break_item.item_model, "mystic.dashboard.static.widget")
        self.assertEqual(break_item.item_type_display, "Page Break")

        # Verify polymorphic resolution works
        resolved_widget = chart_item.item_id
        widget_record = self.env["mystic.dashboard.widget"].browse(resolved_widget)
        self.assertTrue(widget_record.exists())
        self.assertEqual(widget_record._name, "mystic.dashboard.widget")

    # =========================================================================
    # EXTENDED TESTS (5-13): Computed fields, cascades, cloning, etc.
    # =========================================================================

    def test_widget_computed_field_dashboard_names(self):
        """Test the computed field that shows where widgets are used."""
        # Create widget
        widget = self.Widget.create(
            {
                "name": "Shared Widget",
                "widget_type": "chart",
                "chart_type": "pie",
                "model_id": self.partner_model.id,
                "x_axis_field_id": self.field_name.id,
            }
        )

        # Create first dashboard and add widget
        dashboard_a = self.Dashboard.create(
            {
                "name": "Dashboard A",
                "visibility": "private",
            }
        )

        self.DashboardItem.create(
            {
                "dashboard_id": dashboard_a.id,
                "item_model": "mystic.dashboard.widget",
                "item_id": widget.id,
                "sequence": 10,
            }
        )

        # Verify dashboard_names contains Dashboard A
        self.assertIn("Dashboard A", widget.dashboard_names)

        # Create second dashboard and add same widget
        dashboard_b = self.Dashboard.create(
            {
                "name": "Dashboard B",
                "visibility": "private",
            }
        )

        self.DashboardItem.create(
            {
                "dashboard_id": dashboard_b.id,
                "item_model": "mystic.dashboard.widget",
                "item_id": widget.id,
                "sequence": 10,
            }
        )

        # Force recompute of dashboard_names
        widget.invalidate_recordset(["dashboard_names"])

        # Verify dashboard_names contains both
        self.assertIn("Dashboard A", widget.dashboard_names)
        self.assertIn("Dashboard B", widget.dashboard_names)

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

    def test_dashboard_deletion_cascade(self):
        """Test cascading deletes from dashboard to items.

        Note: Dashboard deletion CASCADE deletes items at DB level,
        which bypasses item.unlink() method. Therefore widgets are
        NOT automatically deleted when dashboard is deleted.
        """
        # Create dashboard with 2 widgets
        dashboard = self.Dashboard.create(
            {
                "name": "Cascade Test Dashboard",
                "visibility": "private",
            }
        )

        widget1 = self.Widget.create(
            {
                "name": "Widget 1",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": self.partner_model.id,
                "x_axis_field_id": self.field_name.id,
            }
        )

        widget2 = self.StaticWidget.create(
            {
                "name": "Widget 2",
                "static_type": "text",
                "text_content": "<p>Text</p>",
                "text_style": "paragraph",
            }
        )

        item1 = self.DashboardItem.create(
            {
                "dashboard_id": dashboard.id,
                "item_model": "mystic.dashboard.widget",
                "item_id": widget1.id,
                "sequence": 10,
            }
        )

        item2 = self.DashboardItem.create(
            {
                "dashboard_id": dashboard.id,
                "item_model": "mystic.dashboard.static.widget",
                "item_id": widget2.id,
                "sequence": 20,
            }
        )

        item_ids = [item1.id, item2.id]

        # Delete dashboard
        dashboard.unlink()

        # Verify items are deleted (CASCADE from dashboard)
        items_exist = self.DashboardItem.search([("id", "in", item_ids)])
        self.assertFalse(items_exist)

        # Widgets should still exist (CASCADE doesn't trigger unlink())
        # They become orphaned but remain in database
        data_widget_exists = self.Widget.search([("id", "=", widget1.id)])
        static_widget_exists = self.StaticWidget.search([("id", "=", widget2.id)])
        self.assertTrue(data_widget_exists)
        self.assertTrue(static_widget_exists)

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

        # Verify widget is archived
        self.assertFalse(widget.active)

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
        self.assertEqual(item.item_is_system, widget.system)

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

    def test_pivot_widget_copy_with_date_granularity(self):
        """Test pivot widget copying preserves date granularity on dimensions and columns."""
        # Realistic pivot: Country × Creation Month, with quarterly row breakdown
        pivot_widget = self._create_pivot_widget(
            "Pivot with Date Granularity",
            dimensions=[
                (self.field_country, None),
                (self.field_create_date, "quarter"),
            ],
            pivot_col_field_id=self.field_create_date.id,
            pivot_col_date_granularity="month",
        )

        copied = pivot_widget.copy()

        # Verify column date granularity
        self.assertEqual(copied.pivot_col_date_granularity, "month")

        # Verify dimension configurations
        copied_dims = copied.pivot_dimension_ids.sorted("sequence")
        self.assertEqual(len(copied_dims), 2)
        self.assertFalse(copied_dims[0].date_granularity)  # Country has no granularity
        self.assertEqual(copied_dims[1].date_granularity, "quarter")  # Date has quarter

    def test_dashboard_copy_preserves_pivot_date_granularity(self):
        """Test dashboard copy preserves date granularity
        through dashboard→item→widget chain."""
        dashboard = self._create_dashboard("Dashboard with Pivot")

        pivot_widget = self._create_pivot_widget(
            "Pivot Widget",
            dimensions=[
                (self.field_country, None),
                (self.field_create_date, "year"),
            ],
            pivot_col_field_id=self.field_create_date.id,
            pivot_col_date_granularity="week",
        )

        self._add_widget_to_dashboard(dashboard, pivot_widget)

        copied_dashboard = dashboard.copy()
        copied_widget = self.Widget.browse(copied_dashboard.item_ids[0].item_id)

        # Verify granularity preserved through full copy chain
        self.assertEqual(copied_widget.pivot_col_date_granularity, "week")
        self.assertEqual(copied_widget.pivot_dimension_ids[1].date_granularity, "year")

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

        # Test 1: Direct widget copy adds "(copy)" suffix
        direct_copy = chart_widget.copy()
        self.assertEqual(direct_copy.name, "Sales Chart copy")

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

        domain = widget._build_period_domain(
            {
                "period": "custom",
                "custom_start": datetime(2026, 8, 18, 21, 0),
                "custom_end": datetime(2026, 8, 19, 20, 59, 59),
                "filter_type": "date",
            }
        )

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

        domain = widget._build_period_domain(
            {
                "period": "custom",
                "custom_start": datetime(2026, 8, 19, 7, 30),
                "custom_end": datetime(2026, 8, 19, 8, 45),
                "filter_type": "datetime",
            }
        )

        self.assertEqual(
            domain,
            [
                ("create_date", ">=", datetime(2026, 8, 19, 7, 30)),
                ("create_date", "<=", datetime(2026, 8, 19, 8, 45)),
            ],
        )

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

        domain = multi_widget._build_period_domain_for_source(
            source,
            {
                "period": "custom",
                "custom_start": datetime(2026, 8, 18, 21, 0),
                "custom_end": datetime(2026, 8, 19, 20, 59, 59),
                "filter_type": "date",
            },
        )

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

        domain = multi_widget._build_period_domain_for_source(
            source,
            {
                "period": "mystic_period",
                "period_id": self._week_to_yesterday().id,
                "filter_type": "datetime",
            },
        )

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

        domain = widget._build_period_domain(
            {"period": "mystic_period", "period_id": 999999, "filter_type": "datetime"}
        )

        self.assertEqual(domain, [])

    def test_period_context_carries_the_predefined_period(self):
        context = self.Dashboard._period_context(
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
