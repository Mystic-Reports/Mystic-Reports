import datetime
import logging

from odoo import fields, models

_logger = logging.getLogger(__name__)


class FieldHelperMixin(models.AbstractModel):
    """Mixin providing field value serialization and conversion utilities"""

    _name = "mystic.field.helper.mixin"
    _description = "Mystic Field Helper Mixin"

    def _serialize_value(
        self, value, _depth=0, with_escape=False, field_type=None, options=None
    ):
        """Convert Odoo field values to chart-compatible scalars (recursive)

        :param field_type: the type of the field the value was read from, as
            ``ir.model.fields`` names it, when the caller knows it
        :param options: extra formatting options:
            ``tz`` - timezone to convert UTC datetimes to,
            ``datetime_format`` - strftime format for datetimes
        """
        if _depth > 10:
            return ""

        if field_type == "boolean":
            return "TRUE" if value else "FALSE"

        if value is False or value is None:
            return ""

        if isinstance(value, bool):
            return str(value)

        if isinstance(value, (int, float)):
            return str(value)

        if isinstance(value, str):
            return self.escape_for_gsheet(value) if with_escape else value

        if isinstance(
            value,
            (
                datetime.datetime,
                datetime.date,
                datetime.time,
                fields.Datetime,
                fields.Date,
            ),
        ):
            return self._format_datetime(value, options) if value else ""

        if isinstance(value, tuple):
            inner = value[1] if len(value) > 1 else value[0]
            return self._serialize_value(inner, _depth + 1)

        if isinstance(value, list):
            return ", ".join(self._serialize_value(item, _depth + 1) for item in value)

        if isinstance(value, models.BaseModel):
            if not value:
                return ""
            if len(value) == 1:
                return self._serialize_value(value.display_name, _depth + 1)
            return ", ".join(self._serialize_value(v, _depth + 1) for v in value)

        # Value objects of custom field types (e.g. MGRS coordinates)
        # serialize via their string form.  Only with the field's type: the
        # callers without one serialize read_group scalars, which never
        # contain value objects, and keep the conservative "" fallback.
        # Binary values are excluded (their string form is repr noise and
        # may exceed the spreadsheet cell size limit).
        if (
            field_type
            and field_type != "binary"
            and type(value).__str__ is not object.__str__
        ):
            try:
                text = str(value)
            except Exception:
                return ""
            return self.escape_for_gsheet(text) if with_escape else text

        return ""

    def _format_datetime(self, value, options=None):
        """Serialize a date/time value; ISO format by default.

        A datetime with ``options`` is converted from UTC to
        ``options["tz"]`` and formatted with ``options["datetime_format"]``.
        """
        if options and isinstance(value, datetime.datetime):
            datetime_value = value
            if tz := options.get("tz"):
                datetime_value = fields.Datetime.context_timestamp(
                    self.with_context(tz=tz), value
                ).replace(tzinfo=None)
            if datetime_format := options.get("datetime_format"):
                return datetime_value.strftime(datetime_format)
            return datetime_value.isoformat()
        return value.isoformat()

    def escape_for_gsheet(self, value: str) -> str:
        if value.startswith(("+", "=")):
            return "'" + value
        return value

    def _get_field_label(self, model_name, field_name, serialized_value):
        try:
            field_obj = self.sudo().env[model_name]._fields.get(field_name)
            if not field_obj or field_obj.type != "selection":
                return serialized_value

            selection_dict = dict(field_obj._description_selection(self.env))
            return selection_dict.get(serialized_value, serialized_value)
        except Exception:
            return serialized_value
