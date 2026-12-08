from odoo import api, exceptions, fields, models


class MysticDashboardWidgetTable(models.Model):
    """What both tables share: the mode that chooses between the simple table
    and the pivot table, how their headers are drawn, and their place on a
    dashboard."""

    # A file per type of widget (`mystic.dashboard.widget`)
    # pylint: disable-next=consider-merging-classes-inherited
    _inherit = "mystic.dashboard.widget"

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    table_mode = fields.Selection(
        [
            ("simple", "Table"),
            ("pivot", "Pivot Table"),
        ],
        default="simple",
        help="Table shows raw records, pivot table shows aggregated cross-tabulation",
    )

    table_header_orientation = fields.Selection(
        [
            ("horizontal", "Horizontal"),
            ("vertical", "Vertical (90°)"),
        ],
        default="horizontal",
        help="Turn column headers to fit more columns on screen. Only headers "
        "over a single column turn; a header spanning several already has the "
        "width.",
    )

    # -------------------------------------------------------------------------
    # CHECKS
    # -------------------------------------------------------------------------

    def _table_is(self, mode):
        """Whether the widget is a table of this mode. A chart keeps the mode
        it had as a table, or the default one, so the mode alone does not
        say."""
        return self.widget_type == "table" and self.table_mode == mode

    @api.constrains("widget_type", "table_mode")
    def _check_table_config(self):
        """Refuse a table without a mode."""
        for record in self.filtered(lambda widget: widget.widget_type == "table"):
            if not record.table_mode:
                raise exceptions.ValidationError(
                    self.env._("Table Mode is required for tables.")
                )

    # -------------------------------------------------------------------------
    # ON A DASHBOARD
    # -------------------------------------------------------------------------

    def _dashboard_sketch_kind(self):
        if self.widget_type == "table":
            return "table"
        return super()._dashboard_sketch_kind()

    def _dashboard_min_size(self):
        # A table scrolls inside its box, so a header and a line or two is a
        # usable table
        if self.widget_type == "table":
            return (4, 2)
        return super()._dashboard_min_size()

    def _dashboard_default_height(self, size):
        if self.widget_type == "table":
            return 6
        return super()._dashboard_default_height(size)
