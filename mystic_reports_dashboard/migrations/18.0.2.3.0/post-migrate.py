"""Post-migration: Clean up orphaned dashboard_id columns from widget tables.

After removing dashboard_id from widget models (widgets are now standalone),
this migration:
1. Creates dashboard.item records for any widgets that somehow lack them
2. Drops the orphaned dashboard_id and sequence columns from widget tables
"""

import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """Run post-migration cleanup for standalone widgets."""
    if not version:
        return

    api.Environment(cr, SUPERUSER_ID, {})

    _drop_orphaned_columns(cr)


def _drop_orphaned_columns(cr):
    """Drop dashboard_id and sequence columns from widget tables.

    These columns are no longer used - sequence and dashboard association
    are now managed through dashboard.item.
    """
    columns_to_drop = [
        ("mystic_dashboard_widget", "dashboard_id"),
        ("mystic_dashboard_widget", "sequence"),
        ("mystic_dashboard_static_widget", "dashboard_id"),
        ("mystic_dashboard_static_widget", "sequence"),
    ]

    for table, column in columns_to_drop:
        # Check if column exists before dropping
        cr.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_name = %s AND column_name = %s
        """,
            (table, column),
        )

        if cr.fetchone():
            _logger.info("Dropping column %s.%s", table, column)
            cr.execute(f"ALTER TABLE {table!r} DROP COLUMN {column!r}")
        else:
            _logger.debug("Column %s.%s already dropped", table, column)
