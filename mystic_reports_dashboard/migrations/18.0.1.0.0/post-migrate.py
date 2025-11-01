"""Migration script to convert old group_ids to new access control system"""

from odoo.tools.sql import table_exists


def migrate(cr, version):
    """Post-migration: Set visibility for existing dashboards"""
    # Check if old group_ids relation table exists and has data
    old_table_exists = table_exists(cr, "mystic_dashboard_res_groups_rel")

    if old_table_exists:
        # Perform migration in a single optimized SQL statement using CTE
        cr.execute(
            """
            WITH old_groups AS (
                SELECT dashboard_id, groups_id
                FROM mystic_dashboard_res_groups_rel
            ),
            updated_shared AS (
                UPDATE mystic_dashboard
                SET visibility = 'shared'
                WHERE id IN (SELECT DISTINCT dashboard_id FROM old_groups)
                AND visibility = 'private'
                RETURNING id
            )
            INSERT INTO mystic_dashboard_viewer_group_rel (dashboard_id, group_id)
            SELECT dashboard_id, groups_id
            FROM old_groups
            ON CONFLICT (dashboard_id, group_id) DO NOTHING
            """
        )

    # Set remaining 'private' dashboards to 'public'
    # (These are dashboards that had no groups assigned)
    cr.execute(
        """
        UPDATE mystic_dashboard
        SET visibility = 'public'
        WHERE visibility = 'private'
        """
    )
