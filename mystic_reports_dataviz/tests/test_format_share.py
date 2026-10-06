"""Number display: shares as whole percents with one decimal under 5%,
other values with the measure's decimals."""

from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestFormatShare(HttpCase):
    def test_whole_percents_one_decimal_under_five(self):
        self.browser_js(
            "/odoo",
            """
            const cases = [
                [54.37, "54%"],
                [100, "100%"],
                [5.02, "5%"],
                // The threshold is judged on the one-decimal rounding
                [4.96, "5%"],
                [4.94, "4.9%"],
                [4, "4%"],
                [0.3, "0.3%"],
                [0.04, "0%"],
                // Negative shares are judged on their magnitude
                [-3.27, "-3.3%"],
            ];
            const started = Date.now();
            (function check() {
                const mod = odoo.loader.modules.get(
                    "@mystic_reports_dataviz/utils/format_share"
                );
                if (!mod) {
                    if (Date.now() - started > 20000) {
                        throw new Error("format_share never loaded");
                    }
                    return setTimeout(check, 50);
                }
                for (const [share, expected] of cases) {
                    const got = mod.formatShare(share);
                    if (got !== expected) {
                        throw new Error(
                            `formatShare(${share}) = ${got}, expected ${expected}`
                        );
                    }
                }
                console.log("test successful");
            })();
            """,
            login="admin",
        )

    def test_decimals_fix_the_digits_and_default_keeps_them_natural(self):
        self.browser_js(
            "/odoo",
            """
            const cases = [
                [12, undefined, "12"],
                [12.5, undefined, "12.50"],
                [12, "2", "12.00"],
                [12.345, "0", "12"],
                [12.345, "1", "12.3"],
                [0.0004, "3", "0.000"],
            ];
            const started = Date.now();
            (function check() {
                const mod = odoo.loader.modules.get(
                    "@mystic_reports_dataviz/utils/format_number"
                );
                if (!mod) {
                    if (Date.now() - started > 20000) {
                        throw new Error("format_number never loaded");
                    }
                    return setTimeout(check, 50);
                }
                for (const [value, decimals, expected] of cases) {
                    const got = mod.formatNumber(value, decimals);
                    if (got !== expected) {
                        throw new Error(
                            `formatNumber(${value}, ${decimals}) = ${got}, expected ${expected}`
                        );
                    }
                }
                console.log("test successful");
            })();
            """,
            login="admin",
        )
