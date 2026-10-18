# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import unittest

from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestDashboardJS(HttpCase):
    """The module's hoot specs. They are in web.assets_unit_tests, which only
    web's own suite runs, and this repository's CI never tests web."""

    def test_js(self):
        # browser_js skips without a Chrome: a suite that never ran must fail
        try:
            self.browser_js(
                # Quoted, the filter takes this module's specs alone
                "/web/tests?headless&loglevel=2&preset=desktop&timeout=15000"
                "&filter=%22@mystic_reports_dashboard/%22",
                "",
                "",
                login="admin",
                timeout=300,
                success_signal="[HOOT] Test suite succeeded",
                error_checker=lambda message: "[HOOT]" not in message,
            )
        except unittest.SkipTest as error:
            self.fail(f"The JS tests were skipped instead of run: {error}")
