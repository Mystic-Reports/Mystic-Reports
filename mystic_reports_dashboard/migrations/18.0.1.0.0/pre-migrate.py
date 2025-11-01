"""Migration script to prepare for new access control system"""

import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """Pre-migration: Add new columns before model changes"""
    _logger.info("Starting pre-migration for mystic_reports_dashboard access control")

    # Add visibility column
    cr.execute(
        """
        ALTER TABLE mystic_dashboard
        ADD COLUMN IF NOT EXISTS visibility VARCHAR
        """
    )
    _logger.info("Added visibility column")

    # Set default value for all existing records to 'private'
    # This prevents NULL constraint errors when Odoo loads the model
    # Post-migrate will update these to proper values based on old group_ids
    cr.execute(
        """
        UPDATE mystic_dashboard
        SET visibility = 'private'
        WHERE visibility IS NULL
        """
    )
    existing_count = cr.rowcount
    _logger.info(
        f"Set {existing_count} existing dashboards to temporary 'private' visibility"
    )

    # Create many2many relation tables for new access control fields
    # These will be populated in post-migrate based on old group_ids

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
    _logger.info("Created mystic_dashboard_viewer_user_rel table")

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
    _logger.info("Created mystic_dashboard_editor_user_rel table")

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
    _logger.info("Created mystic_dashboard_viewer_group_rel table")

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
    _logger.info("Created mystic_dashboard_editor_group_rel table")

    _logger.info("Pre-migration completed successfully")
