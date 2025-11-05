"""Migration script to prepare for new access control system"""

from odoo.tools.sql import table_exists


def migrate(cr, version):
    """Pre-migration: Add new columns and migrate data from old structure"""
    # Add visibility column
    cr.execute(
        """
        ALTER TABLE mystic_dashboard
        ADD COLUMN IF NOT EXISTS visibility VARCHAR
        """
    )

    # Create many2many relation tables for new access control fields
    # Viewer users relation table
    cr.execute(
        """
        CREATE TABLE IF NOT EXISTS mystic_dashboard_viewer_user_rel (
            dashboard_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            PRIMARY KEY (dashboard_id, user_id)
        )
        """
    )

    # Editor users relation table
    cr.execute(
        """
        CREATE TABLE IF NOT EXISTS mystic_dashboard_editor_user_rel (
            dashboard_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            PRIMARY KEY (dashboard_id, user_id)
        )
        """
    )

    # Viewer groups relation table
    cr.execute(
        """
        CREATE TABLE IF NOT EXISTS mystic_dashboard_viewer_group_rel (
            dashboard_id INTEGER NOT NULL,
            group_id INTEGER NOT NULL,
            PRIMARY KEY (dashboard_id, group_id)
        )
        """
    )

    # Editor groups relation table
    cr.execute(
        """
        CREATE TABLE IF NOT EXISTS mystic_dashboard_editor_group_rel (
            dashboard_id INTEGER NOT NULL,
            group_id INTEGER NOT NULL,
            PRIMARY KEY (dashboard_id, group_id)
        )
        """
    )

    # Migrate data from old group_ids structure
    old_table_exists = table_exists(cr, "mystic_dashboard_res_groups_rel")

    if old_table_exists:
        # Perform migration in a single optimized SQL statement using CTE
        # Set visibility to 'shared' for dashboards with groups
        # and copy groups to viewer_group_ids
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
                AND visibility IS NULL
                RETURNING id
            )
            INSERT INTO mystic_dashboard_viewer_group_rel (dashboard_id, group_id)
            SELECT dashboard_id, groups_id
            FROM old_groups
            ON CONFLICT (dashboard_id, group_id) DO NOTHING
            """
        )

    # Set remaining dashboards without groups to 'public'
    # (These are dashboards that had no groups assigned in the old system)
    cr.execute(
        """
        UPDATE mystic_dashboard
        SET visibility = 'public'
        WHERE visibility IS NULL
        """
    )
