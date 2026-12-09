"""Number display: shares as whole percents with one decimal under 5%,
other values with the measure's decimals."""

import json

from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestFormatShare(HttpCase):
    def _check_in_browser(self, module, function, cases):
        """Run ``function`` of the asset module on every ``(args, expected)``."""
        self.browser_js(
            "/odoo",
            """
            const started = Date.now();
            (function check() {
                const mod = odoo.loader.modules.get(%(module)r);
                // The module loads before the localization it formats with
                const localization = odoo.loader.modules.get(
                    "@web/core/l10n/localization"
                );
                let ready = false;
                try {
                    ready = Boolean(mod && localization.localization.grouping);
                } catch {
                    ready = false;
                }
                if (!ready) {
                    if (Date.now() - started > 20000) {
                        throw new Error("%(module)s or the localization never loaded");
                    }
                    return setTimeout(check, 50);
                }
                for (const [args, expected] of %(cases)s) {
                    const got = mod.%(function)s(...args);
                    if (got !== expected) {
                        throw new Error(
                            `%(function)s(${args}) = ${got}, expected ${expected}`
                        );
                    }
                }
                console.log("test successful");
            })();
            """ % {"module": module, "function": function, "cases": json.dumps(cases)},
            login="admin",
        )

    def test_whole_percents_one_decimal_under_five(self):
        self._check_in_browser(
            "@mystic_reports_dashboard/utils/format_share",
            "formatShare",
            [
                [[54.37], "54%"],
                [[100], "100%"],
                [[5.02], "5%"],
                # The threshold is judged on the one-decimal rounding
                [[4.96], "5%"],
                [[4.94], "4.9%"],
                [[4], "4%"],
                [[0.3], "0.3%"],
                [[0.04], "0%"],
                # Negative shares are judged on their magnitude
                [[-3.27], "-3.3%"],
            ],
        )

    def test_decimals_fix_the_digits_and_default_keeps_them_natural(self):
        self._check_in_browser(
            "@mystic_reports_dashboard/utils/format_number",
            "formatNumber",
            [
                [[12], "12"],
                [[12.5], "12.50"],
                [[12, "2"], "12.00"],
                [[12.345, "0"], "12"],
                [[12.345, "1"], "12.3"],
                [[0.0004, "3"], "0.000"],
            ],
        )
