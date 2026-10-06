from odoo import api, fields, models


class MysticDashboardWidgetPivotDimensionGroup(models.Model):
    """One listed group of a dashboard widget's pivot row dimension."""

    _name = "mystic.dashboard.widget.pivot.dimension.group"
    _description = "Dashboard Widget Pivot Dimension Group"
    _inherit = ["dataviz.pivot.dimension.group.mixin"]

    dimension_id = fields.Many2one(
        "mystic.dashboard.widget.pivot.dimension",
        required=True,
        ondelete="cascade",
        index=True,
    )

    @api.depends("dimension_id.field_id")
    def _compute_field_info(self):
        return super()._compute_field_info()

    @api.depends("dimension_id.display_field_id")
    def _compute_name(self):
        return super()._compute_name()

    def _group_field(self):
        return self.sudo().dimension_id.field_id

    def _group_display_field(self):
        return self.sudo().dimension_id.display_field_id
