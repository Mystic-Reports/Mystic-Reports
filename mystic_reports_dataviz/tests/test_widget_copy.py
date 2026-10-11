"""Test widget copy functionality including O2M field copying and date granularity."""

from odoo.tests import tagged

from .common import DatavizTestCase


@tagged("post_install", "-at_install")
class TestWidgetCopy(DatavizTestCase):
    """Copying a widget: its lines and settings come along."""

    @classmethod
    def setUpClass(cls):
        """Set up test-specific data."""
        super().setUpClass()

        # Use dashboard widget as concrete implementation of dataviz.widget.mixin
        cls.Widget = cls.env["mystic.dashboard.widget"]

        # Alias for compatibility
        cls.field_date = cls.field_create_date

    # =========================================================================
    # HELPER METHODS
    #
    # Widget creation helpers with sensible defaults. Override via **kwargs.
    # =========================================================================

    def _create_simple_table(self, name="Simple Table", fields=None, **kwargs):
        """Create simple table widget with field configuration."""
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

    def _create_pivot(
        self, name="Test Pivot", dimensions=None, measures=None, **kwargs
    ):
        """Create pivot widget with dimensions and measures."""
        if dimensions is None:
            dimensions = [(self.field_country, None)]
        if measures is None:
            measures = [("count", None)]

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

    # =========================================================================
    # TESTS
    # =========================================================================

    def test_simple_table_widget_copy_with_fields(self):
        """Test that simple table widget copying includes all table fields."""
        table_widget = self._create_simple_table(
            "Simple Table",
            fields=[self.field_name, self.field_email, self.field_country],
        )

        # Copy widget
        copied = table_widget.copy()

        # Verify table fields were copied
        self.assertEqual(len(copied.table_field_ids), 3)

        # Verify field IDs are different (actual copies)
        original_field_ids = set(table_widget.table_field_ids.ids)
        copied_field_ids = set(copied.table_field_ids.ids)
        self.assertEqual(len(original_field_ids & copied_field_ids), 0)

        # Verify field configuration preserved
        copied_fields = copied.table_field_ids.sorted("sequence")
        original_fields = table_widget.table_field_ids.sorted("sequence")

        for idx in range(3):
            self.assertEqual(copied_fields[idx].field_id, original_fields[idx].field_id)
            self.assertEqual(copied_fields[idx].sequence, original_fields[idx].sequence)

    def test_pivot_table_widget_copy_with_dimensions(self):
        """Test that pivot widget copying includes dimensions without date granularity."""
        # Create pivot widget
        pivot_widget = self.Widget.create(
            {
                "name": "Basic Pivot",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": self.partner_model.id,
                "pivot_dimension_ids": [
                    (0, 0, {"field_id": self.field_country.id, "sequence": 10}),
                    (0, 0, {"field_id": self.field_name.id, "sequence": 20}),
                ],
                "pivot_measure_ids": [
                    (0, 0, {"aggregation": "count", "sequence": 10}),
                ],
            }
        )

        # Copy widget
        copied = pivot_widget.copy()

        # Verify dimensions copied
        self.assertEqual(len(copied.pivot_dimension_ids), 2)
        self.assertEqual(len(copied.pivot_measure_ids), 1)

        # Verify IDs are different
        self.assertNotEqual(
            set(copied.pivot_dimension_ids.ids),
            set(pivot_widget.pivot_dimension_ids.ids),
        )

        # Verify configuration preserved
        copied_dims = copied.pivot_dimension_ids.sorted("sequence")
        original_dims = pivot_widget.pivot_dimension_ids.sorted("sequence")

        self.assertEqual(copied_dims[0].field_id, original_dims[0].field_id)
        self.assertEqual(copied_dims[1].field_id, original_dims[1].field_id)

    def test_pivot_widget_copy_with_date_granularity_on_dimensions(self):
        """Test dimension date_granularity preserved during copy."""
        pivot_widget = self._create_pivot(
            "Pivot with Date Granularity",
            dimensions=[
                (self.field_country, None),
                (self.field_date, "quarter"),
            ],
        )

        copied = pivot_widget.copy()
        copied_dims = copied.pivot_dimension_ids.sorted("sequence")

        self.assertEqual(len(copied_dims), 2)
        self.assertFalse(copied_dims[0].date_granularity)  # Country
        self.assertEqual(copied_dims[1].date_granularity, "quarter")  # Date

    def test_pivot_widget_copy_with_pivot_col_date_granularity(self):
        """Test that pivot_col_date_granularity field is preserved during copy."""
        # Create pivot with date granularity on column field
        pivot_widget = self.Widget.create(
            {
                "name": "Pivot with Column Date Granularity",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": self.partner_model.id,
                "pivot_col_field_id": self.field_date.id,
                "pivot_col_date_granularity": "month",
                "pivot_dimension_ids": [
                    (0, 0, {"field_id": self.field_country.id, "sequence": 10}),
                ],
                "pivot_measure_ids": [
                    (0, 0, {"aggregation": "count", "sequence": 10}),
                ],
            }
        )

        # Copy widget
        copied = pivot_widget.copy()

        # Verify pivot_col_date_granularity preserved
        self.assertEqual(copied.pivot_col_date_granularity, "month")
        self.assertEqual(copied.pivot_col_field_id, self.field_date)

    def test_pivot_widget_copy_with_all_date_granularity_fields(self):
        """Test comprehensive pivot copy with date granularity
        on both columns and row dimensions."""
        pivot_widget = self.Widget.create(
            {
                "name": "Complex Pivot",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": self.partner_model.id,
                "pivot_col_field_id": self.field_date.id,
                "pivot_col_date_granularity": "week",
                "pivot_dimension_ids": [
                    (0, 0, {"field_id": self.field_country.id, "sequence": 10}),
                    (
                        0,
                        0,
                        {
                            "field_id": self.field_date.id,
                            "date_granularity": "year",
                            "sequence": 20,
                        },
                    ),
                ],
                "pivot_measure_ids": [(0, 0, {"aggregation": "count", "sequence": 10})],
            }
        )

        copied = pivot_widget.copy()
        copied_dims = copied.pivot_dimension_ids.sorted("sequence")

        # Verify all granularity settings preserved
        self.assertEqual(copied.pivot_col_date_granularity, "week")
        self.assertFalse(copied_dims[0].date_granularity)
        self.assertEqual(copied_dims[1].date_granularity, "year")

    def test_pivot_widget_copy_with_measures(self):
        """Test that pivot measures are properly copied with configuration."""
        # Create pivot with multiple measures
        pivot_widget = self.Widget.create(
            {
                "name": "Pivot with Measures",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": self.partner_model.id,
                "pivot_dimension_ids": [
                    (0, 0, {"field_id": self.field_country.id, "sequence": 10}),
                ],
                "pivot_measure_ids": [
                    (0, 0, {"aggregation": "count", "sequence": 10}),
                    (
                        0,
                        0,
                        {
                            "field_id": self.field_latitude.id,
                            "aggregation": "sum",
                            "sequence": 20,
                        },
                    ),
                ],
            }
        )

        # Copy widget
        copied = pivot_widget.copy()

        # Verify measures copied
        self.assertEqual(len(copied.pivot_measure_ids), 2)

        # Verify IDs are different
        self.assertNotEqual(
            set(copied.pivot_measure_ids.ids), set(pivot_widget.pivot_measure_ids.ids)
        )

        # Verify configuration preserved
        copied_measures = copied.pivot_measure_ids.sorted("sequence")
        pivot_widget.pivot_measure_ids.sorted("sequence")

        # First measure (count)
        self.assertEqual(copied_measures[0].aggregation, "count")
        self.assertFalse(copied_measures[0].field_id)

        # Second measure (sum)
        self.assertEqual(copied_measures[1].aggregation, "sum")
        self.assertEqual(copied_measures[1].field_id, self.field_latitude)

    def test_a_copy_keeps_the_conditions_of_its_measures(self):
        filtered = "[('is_company', '=', True)]"
        pivot_widget = self.Widget.create(
            {
                "name": "Pivot with conditions",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": self.partner_model.id,
                "pivot_dimension_ids": [(0, 0, {"field_id": self.field_country.id})],
                "pivot_measure_ids": [
                    (0, 0, {"aggregation": "count", "condition": filtered}),
                    (0, 0, {"aggregation": "share", "condition": filtered}),
                ],
            }
        )
        copied = pivot_widget.copy()
        self.assertEqual(copied.pivot_measure_ids.mapped("condition"), [filtered] * 2)

    def test_widget_copy_preserves_all_configurations(self):
        """Test that widget copy preserves all table/pivot configurations together."""
        # Create comprehensive widget
        widget = self.Widget.create(
            {
                "name": "Comprehensive Widget",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": self.partner_model.id,
                "show_legend": True,
                "pivot_col_field_id": self.field_date.id,
                "pivot_col_date_granularity": "quarter",
                "pivot_show_row_totals": True,
                "pivot_show_col_totals": False,
                "pivot_dimension_ids": [
                    (
                        0,
                        0,
                        {
                            "field_id": self.field_date.id,
                            "date_granularity": "month",
                            "sequence": 10,
                        },
                    ),
                ],
                "pivot_measure_ids": [
                    (0, 0, {"aggregation": "count", "sequence": 10}),
                ],
                "table_field_ids": [
                    (0, 0, {"field_id": self.field_name.id, "sequence": 10}),
                ],
            }
        )

        # Copy widget
        copied = widget.copy()

        # Verify all configurations preserved
        self.assertEqual(copied.widget_type, "table")
        self.assertEqual(copied.table_mode, "pivot")
        self.assertEqual(copied.show_legend, True)
        self.assertEqual(copied.pivot_col_date_granularity, "quarter")
        self.assertEqual(copied.pivot_show_row_totals, True)
        self.assertEqual(copied.pivot_show_col_totals, False)

        # Verify O2M fields copied
        self.assertEqual(len(copied.pivot_dimension_ids), 1)
        self.assertEqual(len(copied.pivot_measure_ids), 1)
        self.assertEqual(len(copied.table_field_ids), 1)

        # Verify date granularity in dimension
        self.assertEqual(copied.pivot_dimension_ids[0].date_granularity, "month")
