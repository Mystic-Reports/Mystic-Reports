"""Tests for group-by / measure field selection (groupable_field_ids)."""

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import DatavizTestCase


@tagged("post_install", "-at_install")
class TestFieldSelection(DatavizTestCase):
    """Only SQL-groupable fields may be offered/accepted as dimensions."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Widget = cls.env["mystic.dashboard.widget"]
        # One2many: store=True but no column_type -> NOT groupable by read_group.
        cls.field_child_ids = cls.env["ir.model.fields"]._get(
            "res.partner", "child_ids"
        )

    def _widget(self, **kwargs):
        values = {
            "name": "W",
            "widget_type": "chart",
            "chart_type": "bar",
            "model_id": self.partner_model.id,
            # Valid default dimension so chart validation passes; override per test.
            "x_axis_field_id": self.field_name.id,
        }
        values.update(kwargs)
        return self.Widget.create(values)

    def test_groupable_excludes_one2many(self):
        widget = self._widget()
        groupable = widget.groupable_field_ids
        # Stored scalar and many2one are groupable.
        self.assertIn(self.field_name, groupable)
        self.assertIn(self.field_country, groupable)
        # One2many is excluded (read_group cannot render it to SQL).
        self.assertNotIn(self.field_child_ids, groupable)

    def test_aggregatable_is_numeric_only(self):
        widget = self._widget()
        self.assertIn(self.field_latitude, widget.aggregatable_field_ids)
        self.assertNotIn(self.field_name, widget.aggregatable_field_ids)
        self.assertNotIn(self.field_child_ids, widget.aggregatable_field_ids)

    def test_constraint_rejects_one2many_dimension(self):
        with self.assertRaises(ValidationError):
            self._widget(x_axis_field_id=self.field_child_ids.id)

    def test_constraint_rejects_non_numeric_measure(self):
        with self.assertRaises(ValidationError):
            self._widget(y_axis_measure_id=self.field_name.id)
