"""Clean up date granularity selection entries (defensive migration).

This migration was created to defensively clean up any potential duplicate
ir.model.fields.selection records that may exist in the database.

Note: The main issue with duplicate "Month" appearing in Ukrainian UI was
actually hardcoded English placeholders in XML views (now fixed in the views).
This migration serves as a defensive cleanup to ensure database consistency.

This migration:
1. Removes any duplicate ir.model.fields.selection records (defensive)
2. Ensures only canonical selection values remain
3. Validates and normalizes any stored granularity values
"""

import logging

_logger = logging.getLogger(__name__)

# Valid selection values for date granularity fields
VALID_GRANULARITY_VALUES = ["day", "week", "month", "quarter", "year"]


def migrate(cr, version):
    """Clean up duplicate selection entries and normalize stored values."""
    if not version:
        return

    _logger.info("Starting date granularity cleanup migration")

    # Step 1: Clean up duplicate ir.model.fields.selection records
    _cleanup_duplicate_selections(cr)

    # Step 2: Validate and normalize stored values in widget tables
    _normalize_widget_granularity_values(cr)

    _logger.info("Completed date granularity cleanup migration")


def _cleanup_duplicate_selections(cr):
    """Remove duplicate ir.model.fields.selection records for granularity fields.

    Keeps only the records with the canonical selection values (day, week, month, etc.)
    and removes any duplicates that may have been created during translation imports.
    """
    _logger.info("Cleaning up duplicate ir.model.fields.selection records")

    # Fields that use date granularity selection
    granularity_fields = [
        "pivot_col_date_granularity",
        "x_axis_interval",
        "date_granularity",
    ]

    for field_name in granularity_fields:
        # Find the field record
        cr.execute(
            """
            SELECT id FROM ir_model_fields
            WHERE name = %s
            AND model IN ('dataviz.widget.mixin', 'dataviz.pivot.dimension.mixin')
            """,
            (field_name,),
        )
        field_ids = [row[0] for row in cr.fetchall()]

        if not field_ids:
            continue

        _logger.info(f"Checking field '{field_name}' (field_ids: {field_ids})")

        # For each valid value, keep only the first record and delete duplicates
        for value in VALID_GRANULARITY_VALUES:
            cr.execute(
                """
                SELECT id
                FROM ir_model_fields_selection
                WHERE field_id = ANY(%s)
                AND value = %s
                ORDER BY id
                """,
                (field_ids, value),
            )
            selection_ids = [row[0] for row in cr.fetchall()]

            if len(selection_ids) > 1:
                # Keep first, delete rest
                to_delete = selection_ids[1:]
                _logger.info(
                    f"Found {len(selection_ids)} records for value '{value}', "
                    f"keeping {selection_ids[0]}, deleting {to_delete}"
                )
                cr.execute(
                    """
                    DELETE FROM ir_model_fields_selection
                    WHERE id = ANY(%s)
                    """,
                    (to_delete,),
                )

        # Also remove any selection records with invalid/unexpected values
        cr.execute(
            """
            DELETE FROM ir_model_fields_selection
            WHERE field_id = ANY(%s)
            AND value NOT IN %s
            RETURNING id, value
            """,
            (field_ids, tuple(VALID_GRANULARITY_VALUES)),
        )
        deleted = cr.fetchall()
        if deleted:
            _logger.warning(
                f"Deleted {len(deleted)} invalid selection records for "
                f"'{field_name}': {deleted}"
            )


def _normalize_widget_granularity_values(cr):
    """Normalize any invalid stored values in widget tables.

    Ensures that only valid selection keys are stored in the database columns.
    Invalid values are set to NULL (which uses the system default).
    """
    _logger.info("Normalizing stored granularity values in widget tables")

    # Check if mystic.dashboard.widget table exists (concrete model)
    cr.execute(
        """
        SELECT EXISTS (
            SELECT FROM information_schema.tables
            WHERE table_name = 'mystic_dashboard_widget'
        )
        """
    )
    dashboard_widget_exists = cr.fetchone()[0]

    if dashboard_widget_exists:
        # Normalize pivot_col_date_granularity
        cr.execute(
            """
            UPDATE mystic_dashboard_widget
            SET pivot_col_date_granularity = NULL
            WHERE pivot_col_date_granularity IS NOT NULL
            AND pivot_col_date_granularity NOT IN %s
            RETURNING id, pivot_col_date_granularity
            """,
            (tuple(VALID_GRANULARITY_VALUES),),
        )
        updated = cr.fetchall()
        if updated:
            _logger.warning(
                f"Normalized {len(updated)} invalid pivot_col_date_granularity values:"
                f" {updated}"
            )

    # Check if pivot dimension table exists
    cr.execute(
        """
        SELECT EXISTS (
            SELECT FROM information_schema.tables
            WHERE table_name = 'mystic_dashboard_widget_pivot_dimension'
        )
        """
    )
    pivot_dimension_exists = cr.fetchone()[0]

    if pivot_dimension_exists:
        # Normalize date_granularity in pivot dimensions
        cr.execute(
            """
            UPDATE mystic_dashboard_widget_pivot_dimension
            SET date_granularity = NULL
            WHERE date_granularity IS NOT NULL
            AND date_granularity NOT IN %s
            RETURNING id, date_granularity
            """,
            (tuple(VALID_GRANULARITY_VALUES),),
        )
        updated = cr.fetchall()
        if updated:
            _logger.warning(
                f"Normalized {len(updated)} invalid date_granularity values"
                f" in pivot dimensions: {updated}"
            )

    _logger.info("Completed normalizing stored granularity values")
