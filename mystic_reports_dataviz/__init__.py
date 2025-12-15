from . import models
from . import controllers


# Patch Odoo's read_group date display formats for proper grammatical case
# LLLL gives standalone month names (nominative: "жовтень")
# MMMM gives format month names (genitive: "жовтня")
def _patch_read_group_formats():
    """Apply date format patches for read_group."""
    from odoo import models as odoo_models

    # Use standalone forms for proper grammatical case in all locales
    odoo_models.READ_GROUP_DISPLAY_FORMAT["month"] = "LLLL yyyy"


_patch_read_group_formats()
