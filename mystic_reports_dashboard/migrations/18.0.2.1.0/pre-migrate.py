"""Migration script to convert legacy single-row pivot configuration
to multi-dimensional structure"""

from odoo.tools.sql import column_exists, table_exists


def migrate(cr, version):
    """
    Legacy fields (deprecated):
    - pivot_row_field_id -> becomes first dimension in pivot_dimension_ids
    - pivot_row_display_field_id -> becomes display_field_id of first dimension
    - pivot_measure_field_ids -> becomes pivot_measure_ids with sum aggregation

    New structure:
    - pivot_dimension_ids: One2many to mystic.dashboard.widget.pivot.dimension
    - pivot_measure_ids: One2many to mystic.dashboard.widget.pivot.measure
    """

    # Skip migration if new tables don't exist yet (fresh install)
    if not table_exists(cr, "mystic_dashboard_widget_pivot_dimension"):
        return
    if not table_exists(cr, "mystic_dashboard_widget_pivot_measure"):
        return

    # Skip migration if legacy columns don't exist (already cleaned up)
    if not column_exists(cr, "mystic_dashboard_widget", "pivot_row_field_id"):
        return

    # Skip if legacy many2many table doesn't exist
    if not table_exists(cr, "ir_model_fields_mystic_dashboard_widget_rel"):
        return

    # Batch migrate dimensions from pivot_row_field_id
    cr.execute(
        """
        INSERT INTO mystic_dashboard_widget_pivot_dimension
            (widget_id, sequence, field_id, display_field_id,
             create_uid, create_date, write_uid, write_date)
        SELECT
            id,
            10,
            pivot_row_field_id,
            pivot_row_display_field_id,
            1,
            NOW(),
            1,
            NOW()
        FROM mystic_dashboard_widget
        WHERE widget_type = 'table'
          AND table_mode = 'pivot'
          AND pivot_row_field_id IS NOT NULL
          AND NOT EXISTS (
              SELECT 1 FROM mystic_dashboard_widget_pivot_dimension
              WHERE widget_id = mystic_dashboard_widget.id
          )
        """
    )

    # Batch migrate measures from pivot_measure_field_ids
    cr.execute(
        """
        INSERT INTO mystic_dashboard_widget_pivot_measure
            (widget_id, sequence, field_id, aggregation,
             create_uid, create_date, write_uid, write_date)
        SELECT
            w.id,
            (ROW_NUMBER() OVER (PARTITION BY w.id ORDER BY rel.ir_model_fields_id)) * 10,
            rel.ir_model_fields_id,
            'sum',
            1,
            NOW(),
            1,
            NOW()
        FROM mystic_dashboard_widget w
        INNER JOIN ir_model_fields_mystic_dashboard_widget_rel rel
            ON rel.mystic_dashboard_widget_id = w.id
        WHERE w.widget_type = 'table'
          AND w.table_mode = 'pivot'
          AND w.pivot_row_field_id IS NOT NULL
          AND NOT EXISTS (
              SELECT 1 FROM mystic_dashboard_widget_pivot_measure
              WHERE widget_id = w.id
          )
        """
    )
