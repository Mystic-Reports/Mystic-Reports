"""Each source of a multi-source widget takes its widget's Y-axis label, so
the one axis they share keeps its title. The widget's column is still there
when this runs: Odoo drops it with its field at the end of the update."""

from odoo.tools.sql import column_exists


def migrate(cr, version):
    # A database older than the multi-source widget gets its tables in this
    # update, from code without the widget's label
    if not column_exists(cr, "mystic_dashboard_multi_widget", "y_axis_label"):
        return
    cr.execute("""
        UPDATE mystic_dashboard_multi_widget_data_source source
           SET y_axis_label = widget.y_axis_label
          FROM mystic_dashboard_multi_widget widget
         WHERE widget.id = source.multi_widget_id
           AND widget.y_axis_label IS NOT NULL
        """)
