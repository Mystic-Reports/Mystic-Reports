"""
Migration script for mystic_reports_dashboard 18.0.2.2.1

This migration handles the refactoring from separate text_widget and page_break_widget
models to a unified mystic.dashboard.static.widget model with a static_type field.

Changes:
- Rename mystic_dashboard_text_widget table to mystic_dashboard_static_widget
- Add static_type field with default 'text' for existing records
- Update mystic.dashboard.item references to point to new model name
- Add new fields for text widget configuration
"""

import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """Pre-migration: Rename text widget table and update references"""

    _logger.info("Starting migration to unified static widget model")

    # Check if old table exists
    cr.execute(
        """
        SELECT EXISTS (
            SELECT FROM information_schema.tables
            WHERE table_name = 'mystic_dashboard_text_widget'
        )
    """
    )
    old_table_exists = cr.fetchone()[0]

    if not old_table_exists:
        _logger.info(
            "Old mystic_dashboard_text_widget table not found, skipping migration"
        )
        return

    # Step 1: Rename the table
    _logger.info(
        "Renaming mystic_dashboard_text_widget to mystic_dashboard_static_widget"
    )
    cr.execute(
        """
        ALTER TABLE mystic_dashboard_text_widget
        RENAME TO mystic_dashboard_static_widget
    """
    )

    # Step 2: Add static_type column
    _logger.info("Adding static_type column with default 'text'")
    cr.execute(
        """
        ALTER TABLE mystic_dashboard_static_widget
        ADD COLUMN IF NOT EXISTS static_type VARCHAR
    """
    )

    # Step 3: Set static_type = 'text' for all existing records
    cr.execute(
        """
        UPDATE mystic_dashboard_static_widget
        SET static_type = 'text'
        WHERE static_type IS NULL
    """
    )

    # Step 4: Update mystic.dashboard.item references
    _logger.info("Updating dashboard item references to new model name")
    cr.execute(
        """
        UPDATE mystic_dashboard_item
        SET item_model = 'mystic.dashboard.static.widget'
        WHERE item_model = 'mystic.dashboard.text.widget'
    """
    )

    # Step 5: Get count of migrated records for logging
    cr.execute(
        """
        SELECT COUNT(*)
        FROM mystic_dashboard_static_widget
        WHERE static_type = 'text'
    """
    )
    migrated_count = cr.fetchone()[0]

    _logger.info(
        "Migration complete: %d text widgets migrated to static widgets",
        migrated_count,
    )
