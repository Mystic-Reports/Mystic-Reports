"""Each source of a multi-source widget takes its widget's Y-axis label, so
the one axis they share keeps its title. The widget's column is still there
when this runs: Odoo drops it with its field at the end of the update."""


def migrate(cr, version):
    cr.execute("""
        UPDATE mystic_dashboard_multi_widget_data_source source
           SET y_axis_label = widget.y_axis_label
          FROM mystic_dashboard_multi_widget widget
         WHERE widget.id = source.multi_widget_id
           AND widget.y_axis_label IS NOT NULL
        """)
