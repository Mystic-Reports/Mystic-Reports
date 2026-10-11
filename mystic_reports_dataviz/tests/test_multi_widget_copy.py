"""Test multi-widget copy functionality including data source copying."""

from odoo.tests import tagged

from .common import DatavizTestCase


@tagged("post_install", "-at_install")
class TestMultiWidgetCopy(DatavizTestCase):
    """Copying a multi-source widget: its sources and settings come along."""

    @classmethod
    def setUpClass(cls):
        """Set up test-specific data."""
        super().setUpClass()

        # Use dashboard multi-widget as concrete implementation
        cls.MultiWidget = cls.env["mystic.dashboard.multi.widget"]

        # Alias for compatibility
        cls.partner_create_date = cls.field_create_date

    # =========================================================================
    # HELPER METHODS
    #
    # Multi-widget creation with data source helpers. Override via **kwargs.
    # =========================================================================

    def _create_multi_widget(self, name="Multi Widget", data_sources=None, **kwargs):
        """Create multi-widget with data sources."""
        if data_sources is None:
            data_sources = [
                {
                    "label": "Partners",
                    "model_id": self.partner_model.id,
                    "date_field_id": self.partner_create_date.id,
                    "aggregation": "count",
                    "chart_type": "line",
                    "sequence": 10,
                }
            ]

        source_ids = [(0, 0, source) for source in data_sources]

        values = {
            "name": name,
            "chart_type": "mixed",
            "x_axis_interval": "month",
            "data_source_ids": source_ids,
        }
        values.update(kwargs)
        return self.MultiWidget.create(values)

    def _data_source(
        self,
        label,
        model=None,
        date_field=None,
        aggregation="count",
        chart_type="line",
        **kwargs
    ):
        """Create data source configuration dict."""
        if model is None:
            model = self.partner_model
        if date_field is None:
            date_field = self.partner_create_date

        source = {
            "label": label,
            "model_id": model.id,
            "date_field_id": date_field.id,
            "aggregation": aggregation,
            "chart_type": chart_type,
        }
        source.update(kwargs)
        return source

    # =========================================================================
    # TESTS
    # =========================================================================

    def test_multi_widget_copy_with_single_data_source(self):
        """Test multi-widget copying includes data sources."""
        multi_widget = self.MultiWidget.create(
            {
                "name": "Multi Widget",
                "chart_type": "mixed",
                "x_axis_interval": "month",
                "data_source_ids": [
                    (
                        0,
                        0,
                        {
                            "label": "Partner Growth",
                            "model_id": self.partner_model.id,
                            "date_field_id": self.partner_create_date.id,
                            "aggregation": "count",
                            "chart_type": "line",
                            "sequence": 10,
                        },
                    ),
                ],
            }
        )

        copied = multi_widget.copy()

        # Verify data source copied with same configuration
        self.assertEqual(len(copied.data_source_ids), 1)
        copied_source = copied.data_source_ids[0]

        self.assertEqual(copied_source.label, "Partner Growth")
        self.assertEqual(copied_source.aggregation, "count")
        self.assertEqual(copied_source.chart_type, "line")

    def test_multi_widget_copy_with_multiple_data_sources(self):
        """Test copying multi-widget with multiple data sources from different models."""
        multi_widget = self._create_multi_widget(
            "Growth Dashboard",
            data_sources=[
                self._data_source(
                    "New Partners",
                    model=self.partner_model,
                    chart_type="bar",
                    sequence=10,
                ),
                self._data_source(
                    "New Users",
                    model=self.user_model,
                    date_field=self.user_create_date,
                    chart_type="line",
                    sequence=20,
                ),
            ],
            x_axis_interval="week",
        )

        copied = multi_widget.copy()

        # Verify all sources copied
        self.assertEqual(len(copied.data_source_ids), 2)
        copied_sources = copied.data_source_ids.sorted("sequence")

        self.assertEqual(copied_sources[0].label, "New Partners")
        self.assertEqual(copied_sources[0].chart_type, "bar")
        self.assertEqual(copied_sources[1].label, "New Users")
        self.assertEqual(copied_sources[1].chart_type, "line")

    def test_multi_widget_copy_with_domain_filters(self):
        """Test data source domain filters preserved during copy."""
        multi_widget = self.MultiWidget.create(
            {
                "name": "Filtered Partners",
                "chart_type": "bar",
                "x_axis_interval": "day",
                "data_source_ids": [
                    (
                        0,
                        0,
                        {
                            "label": "Company Partners",
                            "model_id": self.partner_model.id,
                            "date_field_id": self.partner_create_date.id,
                            "aggregation": "count",
                            "chart_type": "bar",
                            "domain": "[('is_company', '=', True)]",
                            "sequence": 10,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "label": "Individual Partners",
                            "model_id": self.partner_model.id,
                            "date_field_id": self.partner_create_date.id,
                            "aggregation": "count",
                            "chart_type": "line",
                            "domain": "[('is_company', '=', False)]",
                            "sequence": 20,
                        },
                    ),
                ],
            }
        )

        copied = multi_widget.copy()
        copied_sources = copied.data_source_ids.sorted("sequence")

        # Verify domains preserved
        self.assertEqual(copied_sources[0].domain, "[('is_company', '=', True)]")
        self.assertEqual(copied_sources[1].domain, "[('is_company', '=', False)]")

    def test_multi_widget_copy_preserves_all_widget_config(self):
        """Test multi-widget copy preserves widget-level configuration."""
        multi_widget = self.MultiWidget.create(
            {
                "name": "Complex Multi Widget",
                "chart_type": "mixed",
                "x_axis_interval": "quarter",
                "show_legend": True,
                "legend_position": "bottom",
                "show_grid": False,
                "x_axis_label": "Time Period",
                "y_axis_label": "Value",
                "data_source_ids": [
                    (
                        0,
                        0,
                        {
                            "label": "Source 1",
                            "model_id": self.partner_model.id,
                            "date_field_id": self.partner_create_date.id,
                            "aggregation": "count",
                            "chart_type": "bar",
                            "sequence": 10,
                        },
                    ),
                ],
            }
        )

        copied = multi_widget.copy()

        # Verify config preserved
        self.assertEqual(copied.chart_type, "mixed")
        self.assertEqual(copied.x_axis_interval, "quarter")
        self.assertEqual(copied.show_legend, True)
        self.assertEqual(copied.legend_position, "bottom")
        self.assertEqual(len(copied.data_source_ids), 1)

    def test_multi_widget_copy_empty_data_sources(self):
        """Test copying multi-widget with no data sources."""
        multi_widget = self.MultiWidget.create(
            {
                "name": "Empty Multi Widget",
                "chart_type": "line",
                "x_axis_interval": "month",
            }
        )

        copied = multi_widget.copy()

        # Verify config copied and no data sources
        self.assertEqual(copied.chart_type, "line")
        self.assertEqual(len(copied.data_source_ids), 0)

    def test_system_multi_widget_copy_not_marked_system(self):
        """Test copying system multi-widget creates non-system copy."""
        system_widget = self.MultiWidget.with_context(from_install=True).create(
            {
                "name": "System Multi Widget",
                "chart_type": "bar",
                "x_axis_interval": "week",
                "system": True,
                "data_source_ids": [
                    (
                        0,
                        0,
                        {
                            "label": "System Source",
                            "model_id": self.partner_model.id,
                            "date_field_id": self.partner_create_date.id,
                            "aggregation": "count",
                            "chart_type": "bar",
                            "sequence": 10,
                        },
                    ),
                ],
            }
        )

        copied = system_widget.copy()

        # Verify copy is not system and sources copied
        self.assertFalse(copied.system)
        self.assertEqual(len(copied.data_source_ids), 1)
