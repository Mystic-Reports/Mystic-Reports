from odoo import models as odoo_models
from odoo.tests import TransactionCase

try:
    from odoo.addons.mystic_reports_locale_fixes import _should_patch_month_format
except ImportError:
    from .. import _should_patch_month_format


class TestLocaleFixes(TransactionCase):
    """Test locale fixes for READ_GROUP_DISPLAY_FORMAT."""

    def test_month_format_patched_to_nominative(self):
        """Month format uses LLLL (nominative), not MMMM (genitive)."""
        month_format = odoo_models.READ_GROUP_DISPLAY_FORMAT.get("month")

        self.assertIn("LLLL", month_format)
        self.assertNotIn("MMMM", month_format)

    def test_month_format_preserves_year(self):
        """Month format includes year suffix."""
        month_format = odoo_models.READ_GROUP_DISPLAY_FORMAT.get("month")
        self.assertIn("yyyy", month_format)

    def test_day_format_unchanged(self):
        """Day format unchanged (uses short month MMM)."""
        day_format = odoo_models.READ_GROUP_DISPLAY_FORMAT.get("day")
        self.assertEqual("dd MMM yyyy", day_format)

    def test_hour_format_unchanged(self):
        """Hour format unchanged."""
        hour_format = odoo_models.READ_GROUP_DISPLAY_FORMAT.get("hour")
        self.assertEqual("hh:00 dd MMM", hour_format)

    def test_other_granularities_unchanged(self):
        """Other granularities unchanged."""
        week_format = odoo_models.READ_GROUP_DISPLAY_FORMAT.get("week")
        quarter_format = odoo_models.READ_GROUP_DISPLAY_FORMAT.get("quarter")
        year_format = odoo_models.READ_GROUP_DISPLAY_FORMAT.get("year")

        self.assertEqual("'W'w YYYY", week_format)
        self.assertEqual("QQQ yyyy", quarter_format)
        self.assertEqual("yyyy", year_format)

    def test_patch_logic_respects_day_context(self):
        """Patch logic: standalone month (nominative), day+month (genitive)."""
        # With day → keep genitive MMMM
        formats_with_day = ["dd MMMM yyyy", "d MMMM yyyy", "hh:00 dd MMMM"]
        for fmt in formats_with_day:
            with self.subTest(format=fmt):
                self.assertFalse(_should_patch_month_format(fmt))

        # Without day → use nominative LLLL
        formats_without_day = ["MMMM yyyy", "MMMM"]
        for fmt in formats_without_day:
            with self.subTest(format=fmt):
                self.assertTrue(_should_patch_month_format(fmt))

        # No MMMM → nothing to patch
        formats_without_mmmm = ["MMM yyyy", "dd MMM yyyy", "yyyy"]
        for fmt in formats_without_mmmm:
            with self.subTest(format=fmt):
                self.assertFalse(_should_patch_month_format(fmt))

        # Verify actual month format
        month_format = odoo_models.READ_GROUP_DISPLAY_FORMAT.get("month")
        self.assertNotIn("dd", month_format)
        self.assertNotIn("d ", month_format)
        self.assertIn("LLLL", month_format)
