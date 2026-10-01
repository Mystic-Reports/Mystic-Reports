# License OPL-1

import unittest

from odoo.tests.common import TransactionCase

from odoo.addons.report_chrome.tools import chrome

PAGE = (
    "data:text/html,<html><body style='font-family:sans-serif'>"
    "<h1>Printed by Chrome</h1></body></html>"
)
# A page whose contents arrive after it has loaded, like one that draws itself
LATE_PAGE = (
    "data:text/html,<html><body><script>"
    "setTimeout(() => {document.body.dataset.ready = '1';}, 1500);"
    "</script></body></html>"
)


@unittest.skipUnless(chrome.find_binary(), "Chrome is not installed")
class TestChromeRenderer(TransactionCase):
    """Driving Chrome, where the cost of being wrong is a blank page."""

    def test_a_page_comes_back_as_a_pdf(self):
        pdf = self.env["report.chrome"].render_url(
            PAGE, paper={"width_mm": 210, "height_mm": 297, "margin_mm": 10}
        )

        self.assertTrue(pdf.startswith(b"%PDF"))
        # A blank page is a fraction of this
        self.assertGreater(len(pdf), 1000)

    def test_printing_waits_for_the_page_to_say_it_is_ready(self):
        """Waiting for the document to load would catch this page empty."""
        pdf = chrome.render_pdf(
            LATE_PAGE,
            ready_expression="!!document.body.dataset.ready",
            timeout=20,
        )

        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_a_page_that_never_gets_ready_is_given_up_on(self):
        with self.assertRaises(chrome.ChromeError):
            chrome.render_pdf(PAGE, ready_expression="false", timeout=3)

    def test_a_browser_that_will_not_start_says_why(self):
        """A confined or ancient browser is diagnosed, not merely reported."""
        with self.assertRaises(chrome.ChromeError) as refused:
            chrome.render_pdf(PAGE, binary="/bin/ls", timeout=5)

        self.assertIn("/bin/ls", str(refused.exception))
        self.assertIn("--headless", str(refused.exception))

    def test_a_server_without_chrome_says_so_rather_than_failing_oddly(self):
        with self.assertRaises(chrome.ChromeUnavailable):
            chrome.render_pdf(PAGE, binary="/nowhere/chrome")
