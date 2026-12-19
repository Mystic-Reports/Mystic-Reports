from datetime import datetime

from odoo.tests.common import TransactionCase


class ValueObject:
    """Stand-in for value objects of custom field types (e.g. the MGRS
    coordinate fields), which read back as objects with a meaningful
    string form."""

    def __str__(self):
        return "36U UA 12345 12345"


class ValueObjectEscape:
    def __str__(self):
        return "=FORMULA()"


class ValueObjectRaising:
    def __str__(self):
        raise RuntimeError("broken __str__")


class PlainObject:
    """No custom __str__: str() would only produce repr noise."""


class TestSerializeValue(TransactionCase):
    def setUp(self):
        super().setUp()
        self.helper = self.env["mystic.field.helper.mixin"]

    def test_value_object_with_field_serialized_via_str(self):
        self.assertEqual(
            self.helper._serialize_value(ValueObject(), field_type="char"),
            "36U UA 12345 12345",
        )

    def test_value_object_without_field_stays_empty(self):
        # Field-less callers serialize read_group scalars; unknown objects
        # keep the conservative empty fallback there.
        self.assertEqual(self.helper._serialize_value(ValueObject()), "")

    def test_value_object_escaped(self):
        self.assertEqual(
            self.helper._serialize_value(
                ValueObjectEscape(), with_escape=True, field_type="char"
            ),
            "'=FORMULA()",
        )

    def test_binary_field_stays_empty(self):
        self.assertEqual(
            self.helper._serialize_value(b"PNG...", field_type="binary"), ""
        )

    def test_raising_str_stays_empty(self):
        self.assertEqual(
            self.helper._serialize_value(ValueObjectRaising(), field_type="char"),
            "",
        )

    def test_plain_object_stays_empty(self):
        self.assertEqual(
            self.helper._serialize_value(PlainObject(), field_type="char"), ""
        )

    def test_scalars_unchanged(self):
        self.assertEqual(self.helper._serialize_value("text"), "text")
        self.assertEqual(self.helper._serialize_value(42), "42")
        self.assertEqual(self.helper._serialize_value(False), "")

    def test_datetime_without_options_iso(self):
        self.assertEqual(
            self.helper._serialize_value(datetime(2026, 1, 15, 10, 30, 5)),
            "2026-01-15T10:30:05",
        )

    def test_datetime_timezone_option(self):
        # Kyiv is UTC+2 in winter
        self.assertEqual(
            self.helper._serialize_value(
                datetime(2026, 1, 15, 10, 30, 5), options={"tz": "Europe/Kyiv"}
            ),
            "2026-01-15T12:30:05",
        )

    def test_datetime_timezone_and_format_options(self):
        self.assertEqual(
            self.helper._serialize_value(
                datetime(2026, 1, 15, 22, 30, 5),
                options={"tz": "Europe/Kyiv", "datetime_format": "%d.%m.%Y %H:%M"},
            ),
            "16.01.2026 00:30",
        )

    def test_datetime_format_option_in_utc(self):
        self.assertEqual(
            self.helper._serialize_value(
                datetime(2026, 1, 15, 10, 30, 5),
                options={"datetime_format": "%Y-%m-%d %H:%M:%S"},
            ),
            "2026-01-15 10:30:05",
        )

    def test_empty_datetime_with_options(self):
        self.assertEqual(
            self.helper._serialize_value(False, options={"tz": "Europe/Kyiv"}), ""
        )
