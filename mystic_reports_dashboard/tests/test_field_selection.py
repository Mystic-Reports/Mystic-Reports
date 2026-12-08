"""Tests for group-by / measure field selection (groupable_field_ids)."""

from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import Form, tagged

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

    def test_constraint_rejects_a_column_or_sort_field_it_cannot_group_by(self):
        with self.assertRaisesRegex(ValidationError, "Pivot Column"):
            self._widget(pivot_col_field_id=self.field_child_ids.id)
        with self.assertRaisesRegex(ValidationError, "Sort"):
            self._widget(simple_sort_field_id=self.field_child_ids.id)

    def test_constraint_rejects_a_pivot_row_or_measure_it_cannot_use(self):
        def pivot(row_field, measure_field):
            return self._widget(
                widget_type="table",
                table_mode="pivot",
                pivot_dimension_ids=[Command.create({"field_id": row_field.id})],
                pivot_measure_ids=[
                    Command.create({"aggregation": "sum", "field_id": measure_field.id})
                ],
            )

        with self.assertRaisesRegex(ValidationError, "Pivot Row"):
            pivot(self.field_child_ids, self.field_latitude)
        with self.assertRaisesRegex(ValidationError, "measure"):
            pivot(self.field_country, self.field_name)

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
        display_name = self.env["ir.model.fields"]._get("res.partner", "display_name")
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

    def _pivot(self):
        return self._widget(
            widget_type="table",
            table_mode="pivot",
            x_axis_field_id=False,
            pivot_dimension_ids=[(0, 0, {"field_id": self.field_country.id})],
            pivot_measure_ids=[
                (0, 0, {"field_id": self.field_latitude.id, "aggregation": "sum"})
            ],
        )

    def test_a_pivot_does_not_move_to_a_model_its_rows_are_not_on(self):
        country_model = self.env["ir.model"]._get("res.country")
        with self.assertRaises(ValidationError):
            self._pivot().write({"model_id": country_model.id})

    def test_changing_the_model_clears_every_types_fields(self):
        widget = self._widget(
            y_axis_aggregation="sum",
            y_axis_measure_id=self.field_latitude.id,
            series_field_id=self.field_country.id,
            table_field_ids=[(0, 0, {"field_id": self.field_name.id})],
            simple_sort_field_id=self.field_name.id,
            pivot_dimension_ids=[(0, 0, {"field_id": self.field_country.id})],
            pivot_measure_ids=[(0, 0, {"aggregation": "count"})],
            pivot_col_field_id=self.field_country.id,
        )
        # Through the form: each type's reset is an onchange of its own
        form = Form(widget)
        form.model_id = self.env["ir.model"]._get("res.country")
        self.assertFalse(form.x_axis_field_id)
        self.assertFalse(form.y_axis_measure_id)
        self.assertFalse(form.series_field_id)
        self.assertEqual(len(form.table_field_ids), 0)
        self.assertFalse(form.simple_sort_field_id)
        self.assertEqual(len(form.pivot_dimension_ids), 0)
        self.assertEqual(len(form.pivot_measure_ids), 0)
        self.assertFalse(form.pivot_col_field_id)

    def test_a_simple_table_takes_columns_of_its_own_model_only(self):
        country_model = self.env["ir.model"]._get("res.country")
        country_code = self.env["ir.model.fields"]._get("res.country", "code")
        table = {
            "widget_type": "table",
            "table_mode": "simple",
            "x_axis_field_id": False,
        }
        with self.assertRaises(ValidationError):
            self._widget(
                **table, table_field_ids=[(0, 0, {"field_id": country_code.id})]
            )
        widget = self._widget(
            **table, table_field_ids=[(0, 0, {"field_id": self.field_name.id})]
        )
        with self.assertRaises(ValidationError):
            widget.write({"model_id": country_model.id})
