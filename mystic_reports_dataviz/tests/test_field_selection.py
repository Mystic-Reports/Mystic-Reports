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

    def test_groupable_includes_many2many(self):
        widget = self._widget()
        cat = self.env["ir.model.fields"]._get("res.partner", "category_id")
        self.assertTrue(cat)
        self.assertEqual(cat.ttype, "many2many")
        # Stored m2m is groupable (read_group special-cases it) but not numeric.
        self.assertIn(cat, widget.groupable_field_ids)
        self.assertNotIn(cat, widget.aggregatable_field_ids)

    def test_groupable_excludes_computed_non_stored(self):
        widget = self._widget()
        # display_name: computed, not stored, not related -> no SQL representation.
        display_name = self.env["ir.model.fields"]._get(
            "res.partner", "display_name"
        )
        self.assertTrue(display_name)
        self.assertNotIn(display_name, widget.groupable_field_ids)

    def test_groupable_includes_delegated_inherited_field(self):
        # res.users _inherits res.partner: partner fields are delegated (inherited,
        # related, non-stored). They must resolve as groupable, and the
        # ir.model.fields row must exist under model='res.users'.
        user_model = self.env["ir.model"]._get("res.users")
        login_field = self.env["ir.model.fields"]._get("res.users", "login")
        widget = self.Widget.create(
            {
                "name": "U",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": user_model.id,
                "x_axis_field_id": login_field.id,
            }
        )
        email_on_users = self.env["ir.model.fields"]._get("res.users", "email")
        self.assertTrue(
            email_on_users,
            "delegated partner field must be reflected on res.users",
        )
        self.assertTrue(email_on_users.related)
        self.assertIn(email_on_users, widget.groupable_field_ids)
