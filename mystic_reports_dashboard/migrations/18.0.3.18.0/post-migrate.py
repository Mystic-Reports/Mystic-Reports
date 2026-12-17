"""Each measure of a pivot table takes its widget's colour scale and palette,
so the table keeps its shading. The widget's column is still there when this
runs: Odoo drops it with its field at the end of the update."""

from odoo.tools.sql import column_exists


def migrate(cr, version):
    # A database older than the colour scale has nothing to carry over
    if not column_exists(cr, "mystic_dashboard_widget", "pivot_color_scale"):
        return
    cr.execute("""
        UPDATE mystic_dashboard_widget_pivot_measure measure
           SET color_scale = widget.pivot_color_scale,
               palette_id = widget.palette_id
          FROM mystic_dashboard_widget widget
         WHERE widget.id = measure.widget_id
           AND widget.pivot_color_scale != 'none'
        """)
