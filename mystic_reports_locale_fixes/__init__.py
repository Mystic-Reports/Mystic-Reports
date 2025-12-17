"""
Locale fixes for read_group date formatting.

Fixes Ukrainian (and Slavic) grammatical case in month grouping:
    - MMMM (genitive: "квітня") → LLLL (nominative: "квітень")

Scope: ONLY affects read_group() with date:month granularity.
Does NOT affect normal date fields, forms, or other date formatting.

Context-aware: Only patches standalone month ("квітень 2025").
Preserves genitive for day+month ("15 квітня 2025").

References:
    - odoo/models.py:379-395 (READ_GROUP_DISPLAY_FORMAT definition)
    - odoo/models.py:2627-2635 (format application in read_group)
    - http://babel.pocoo.org/en/latest/dates.html#date-fields
"""

from odoo import models as odoo_models

# Store original format for debugging/reference
ORIGINAL_MONTH_FORMAT = odoo_models.READ_GROUP_DISPLAY_FORMAT.get("month")


def _should_patch_month_format(fmt):
    """
    Check if format should be patched: MMMM → LLLL.

    Ukrainian grammar: day+month uses genitive, standalone uses nominative.
    """
    if "MMMM" not in fmt:
        return False

    # Preserve genitive when day precedes month
    day_patterns = ["dd", "d "]
    for pattern in day_patterns:
        if pattern in fmt:
            return False

    return True


# Apply patch if appropriate
if _should_patch_month_format(ORIGINAL_MONTH_FORMAT):
    odoo_models.READ_GROUP_DISPLAY_FORMAT["month"] = ORIGINAL_MONTH_FORMAT.replace(
        "MMMM", "LLLL"
    )

# Export for testing
__all__ = ["_should_patch_month_format", "ORIGINAL_MONTH_FORMAT"]
