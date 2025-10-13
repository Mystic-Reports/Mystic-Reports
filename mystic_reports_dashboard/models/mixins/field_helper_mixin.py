from odoo import fields, models


class DashboardFieldHelperMixin(models.AbstractModel):
    """Mixin providing field value serialization and conversion utilities"""

    _name = "dashboard.field.helper.mixin"
    _description = "Dashboard Field Helper Mixin"
    _auto = False

    def _serialize_value(self, value):
        """Convert Odoo field values to chart-compatible scalars"""
        if isinstance(value, tuple):
            return value[1] if len(value) > 1 else str(value[0])
        if isinstance(value, list):
            return ", ".join(
                str(item[1] if isinstance(item, tuple) else item) for item in value
            )
        if isinstance(value, (fields.Datetime, fields.Date)):
            return value.isoformat() if value else ""
        if hasattr(value, "_name"):
            return (
                str(value.display_name)
                if hasattr(value, "display_name")
                else str(value)
            )
        return str(value) if value is not None else ""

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
