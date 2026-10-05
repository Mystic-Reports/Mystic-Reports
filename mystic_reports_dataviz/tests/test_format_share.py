"""Share display: whole percents, one decimal under 5%."""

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
