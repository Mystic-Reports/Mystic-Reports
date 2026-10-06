from odoo import api, fields, models


class MysticDashboardWidgetPivotColGroup(models.Model):
    """One listed group of a dashboard widget's pivot column."""

    _name = "mystic.dashboard.widget.pivot.col.group"
    _description = "Dashboard Widget Pivot Column Group"
    _inherit = ["dataviz.pivot.dimension.group.mixin"]

    widget_id = fields.Many2one(
        "mystic.dashboard.widget",
        required=True,
        ondelete="cascade",
        index=True,
    )

    @api.depends("widget_id.pivot_col_field_id")
    def _compute_field_info(self):
        return super()._compute_field_info()

    @api.depends("widget_id.pivot_col_display_field_id")
    def _compute_name(self):
        return super()._compute_name()

    def _group_field(self):
        return self.sudo().widget_id.pivot_col_field_id

    def _group_display_field(self):
        return self.sudo().widget_id.pivot_col_display_field_id
