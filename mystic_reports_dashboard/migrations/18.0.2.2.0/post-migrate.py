import logging

from odoo.tools.sql import table_exists

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """
    Migrate existing dashboard widgets to the new unified dashboard.item structure.

    This migration creates mystic.dashboard.item records for all existing:
    - mystic.dashboard.widget (charts/tables)
    - mystic.dashboard.text.widget (headings)

    Also migrates size configuration from widgets to dashboard items.

    Uses bulk INSERT with NOT EXISTS to efficiently handle idempotency.
    """
    _logger.info("Starting migration to unified dashboard.item structure...")

    # Check if dashboard.item table exists
    cr.execute(
        """
        SELECT EXISTS (
            SELECT FROM information_schema.tables
            WHERE table_schema = 'public'
            AND table_name = 'mystic_dashboard_item'
        )
        """
    )
    if not cr.fetchone()[0]:
        _logger.warning(
            "mystic_dashboard_item table does not exist yet, skipping migration"
        )
        return

    # Get a valid user ID for audit fields (prefer admin, fallback to any user)
    cr.execute(
        """
        SELECT id FROM res_users
        WHERE active = true
        ORDER BY id
        LIMIT 1
        """
    )
    user_result = cr.fetchone()
    user_id = user_result[0] if user_result else None

    if not user_id:
        _logger.error(
            "No active users found, cannot set audit fields. Aborting migration."
        )
        return

    try:
        # Migrate data widgets (charts/tables) - bulk insert with NOT EXISTS
        # Default size to '2' = 50% (size field removed from widget model)
        cr.execute(
            """
            INSERT INTO mystic_dashboard_item
                (dashboard_id, sequence, item_model, item_id, size,
                 active, create_uid, create_date, write_uid, write_date)
            SELECT
                w.dashboard_id,
                w.sequence,
                'mystic.dashboard.widget',
                w.id,
                '2',
                w.active,
                %s,
                NOW(),
                %s,
                NOW()
            FROM mystic_dashboard_widget w
            WHERE NOT EXISTS (
                SELECT 1 FROM mystic_dashboard_item i
                WHERE i.item_model = 'mystic.dashboard.widget'
                AND i.item_id = w.id
            )
            """,
            (user_id, user_id),
        )
        data_count = cr.rowcount
        _logger.info(
            "Migrated %d data widgets (charts/tables) to dashboard.item", data_count
        )

        # Migrate text widgets (headings) - bulk insert with NOT EXISTS
        # Default size to '4' = 100% (size field removed from widget model)
        if table_exists(cr, "mystic_dashboard_text_widget"):
            cr.execute(
                """
                INSERT INTO mystic_dashboard_item
                    (dashboard_id, sequence, item_model, item_id, size,
                    active, create_uid, create_date, write_uid, write_date)
                SELECT
                    w.dashboard_id,
                    w.sequence,
                    'mystic.dashboard.text.widget',
                    w.id,
                    '4',
                    w.active,
                    %s,
                    NOW(),
                    %s,
                    NOW()
                FROM mystic_dashboard_text_widget w
                WHERE NOT EXISTS (
                    SELECT 1 FROM mystic_dashboard_item i
                    WHERE i.item_model = 'mystic.dashboard.text.widget'
                    AND i.item_id = w.id
                )
                """,
                (user_id, user_id),
            )
            text_count = cr.rowcount
            _logger.info(
                "Migrated %d text widgets (headings) to dashboard.item", text_count
            )
        else:
            text_count = 0

        _logger.info(
            "Migration complete! Total items created: %d", data_count + text_count
        )

    except Exception as e:
        _logger.error("Migration failed: %s", str(e), exc_info=True)
        raise
