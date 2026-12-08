from odoo import api, exceptions, fields, models


class MysticDashboardWidgetTable(models.Model):
    """What both tables share: the mode that chooses between the simple table
    and the pivot table, how their headers are drawn, and the hand-off to
    each mode's code."""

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

    @api.constrains("widget_type", "table_mode")
    def _check_table_config(self):
        """Refuse a table without a mode."""
        for record in self.filtered(lambda widget: widget.widget_type == "table"):
            if not record.table_mode:
                raise exceptions.ValidationError(
                    self.env._("Table Mode is required for tables.")
                )

    # -------------------------------------------------------------------------
    # DATA
    # -------------------------------------------------------------------------

    def _table_data(self):
        """The table's data, as its mode computes them.

        :raise NotImplementedError: for a mode nothing computes
        """
        self.ensure_one()
        if self.table_mode == "simple":
            return self._table_simple_data()
        if self.table_mode == "pivot":
            return self._table_pivot_data()
        raise NotImplementedError(f"No data for table mode {self.table_mode!r}")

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

    def _table_dataset_view(self):
        """The dataset view of the table's mode (`_dataset_view`).

        :raise NotImplementedError: for a mode no view is chosen for
        """
        if self.table_mode == "simple":
            return self._table_simple_dataset_view()
        if self.table_mode == "pivot":
            return self._table_pivot_dataset_view()
        raise NotImplementedError(f"No dataset view for table mode {self.table_mode!r}")
