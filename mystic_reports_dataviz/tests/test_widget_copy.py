"""Copying a widget: its lines come along, as lines of the copy."""

from odoo.tests import tagged

from .common import DatavizTestCase

# Fields of the lines that are not their settings
NOT_SETTINGS = {"id", "widget_id", "multi_widget_id"}


def settings(lines):
    """A recordset's values that a copy must keep."""
    names = [
        name
        for name, field in lines._fields.items()
        if field.store and not field.automatic and name not in NOT_SETTINGS
    ]
    return [{name: line[name] for name in names} for line in lines]


@tagged("post_install", "-at_install")
class TestWidgetCopy(DatavizTestCase):
    def test_a_copy_has_its_own_lines_with_their_settings(self):
        condition = "[('is_company', '=', True)]"
        pivot = self.env["mystic.dashboard.widget"].create(
            {
                "name": "Pivot",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": self.partner_model.id,
                "pivot_col_field_id": self.field_create_date.id,
                "pivot_col_date_granularity": "week",
                "pivot_dimension_ids": [
                    (0, 0, {"field_id": self.field_country.id, "sequence": 1}),
                    (
                        0,
                        0,
                        {
                            "field_id": self.field_create_date.id,
                            "date_granularity": "year",
                            "title": "Year",
                            "sequence": 2,
                        },
                    ),
                ],
                "pivot_measure_ids": [
                    (0, 0, {"aggregation": "count", "condition": condition}),
                    (0, 0, {"aggregation": "share", "condition": condition}),
                    (0, 0, {"field_id": self.field_latitude.id, "aggregation": "sum"}),
                ],
                "table_field_ids": [(0, 0, {"field_id": self.field_name.id})],
            }
        )
        copied = pivot.copy()

        self.assertEqual(copied.pivot_col_date_granularity, "week")
        for lines in ("pivot_dimension_ids", "pivot_measure_ids", "table_field_ids"):
            with self.subTest(lines=lines):
                self.assertFalse(copied[lines] & pivot[lines])
                self.assertEqual(settings(copied[lines]), settings(pivot[lines]))

    def test_a_multi_source_copy_has_its_own_sources(self):
        source = {
            "model_id": self.partner_model.id,
            "date_field_id": self.field_create_date.id,
            "chart_type": "bar",
        }
        widget = self.env["mystic.dashboard.multi.widget"].create(
            {
                "name": "Sources",
                "chart_type": "mixed",
                "x_axis_interval": "week",
                "system": True,
                "data_source_ids": [
                    (0, 0, {**source, "label": "All", "aggregation": "count"}),
                    (
                        0,
                        0,
                        {
                            **source,
                            "label": "Companies",
                            "aggregation": "sum",
                            "measure_field_id": self.field_latitude.id,
                            "domain": "[('is_company', '=', True)]",
                            "chart_type": "line",
                        },
                    ),
                ],
            }
        )
        copied = widget.copy()

        self.assertFalse(copied.system)
        self.assertFalse(copied.data_source_ids & widget.data_source_ids)
        self.assertEqual(
            settings(copied.data_source_ids), settings(widget.data_source_ids)
        )
