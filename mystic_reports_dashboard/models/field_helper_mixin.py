from odoo import fields, models


class DashboardFieldHelperMixin(models.AbstractModel):
    """Mixin providing field value serialization and conversion utilities"""

    _name = "dashboard.field.helper.mixin"
    _description = "Dashboard Field Helper Mixin"
    _auto = False

    def _serialize_value(self, value, _depth=0):
        """Convert Odoo field values to chart-compatible scalars (recursive)"""
        if _depth > 10:
            return ""

        if value is False or value is None:
            return ""

        if isinstance(value, bool):
            return str(value)

        if isinstance(value, (int, float)):
            return str(value)

        if isinstance(value, str):
            return value

        if isinstance(value, (fields.Datetime, fields.Date)):
            return value.isoformat() if value else ""

        if isinstance(value, tuple):
            inner = value[1] if len(value) > 1 else value[0]
            return self._serialize_value(inner, _depth + 1)

        if isinstance(value, list):
            return ", ".join(self._serialize_value(item, _depth + 1) for item in value)

        if isinstance(value, models.BaseModel):
            if not value:
                return ""
            return self._serialize_value(value.display_name, _depth + 1)

        return ""

    def _get_numeric_value(self, value):
        """Extract numeric value from field value, safely handling invalid types"""
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str) and value:
            try:
                return float(value)
            except ValueError:
                return 0.0
        return 0.0

    def _get_field_label(self, model_name, field_name, serialized_value):
        try:
            field_obj = self.sudo().env[model_name]._fields.get(field_name)
            if not field_obj or field_obj.type != "selection":
                return serialized_value

            selection_dict = dict(field_obj._description_selection(self.env))
            return selection_dict.get(serialized_value, serialized_value)
        except Exception:
            return serialized_value
