# License OPL-1

import os
import socket
import unittest

from odoo.exceptions import AccessError
from odoo.http import root
from odoo.tests import tagged
from odoo.tests.common import HttpCase, TransactionCase

from odoo.addons.mystic_chrome_headless.tools import chrome

from .common import run_chrome_without_sandbox

PAGE = (
    "data:text/html,<html><body style='font-family:sans-serif'>"
    "<h1>Printed by Chrome</h1></body></html>"
)
# Contents that arrive after load, like a page that draws itself
LATE_PAGE = (
    "data:text/html,<html><body><script>"
    "setTimeout(() => {document.body.dataset.ready = '1';}, 1500);"
    "</script></body></html>"
)


class TestSettings(TransactionCase):
    """Where the browser, its deadline and its address come from."""

    def test_the_browser_is_not_chosen_by_the_database(self):
        """A database-settable binary is a database-settable command to run."""
        self.env["ir.config_parameter"].sudo().set_param(
            "mystic_chrome_headless.binary", "/bin/ls"
        )

        self.assertNotEqual(chrome.settings()["binary"], "/bin/ls")

    def test_printing_fetches_from_this_server(self):
        """And not an address a database could point elsewhere: the browser is
        lent a session, which would go with it."""
        self.assertTrue(chrome.settings()["base_url"].startswith("http://127.0.0.1:"))


class TestRenderPath(TransactionCase):
    """What the browser is let in with."""

    def _printed(self):
        """Catch what would have been handed to Chrome."""
        calls = []

        def pretend(url, **kwargs):
            calls.append({"url": url, **kwargs})
            return b"%PDF-pretend"

        self.patch(chrome, "render_pdf", pretend)
        return calls

    def test_a_page_that_lets_itself_in_is_given_no_session(self):
        calls = self._printed()

        self.env["mystic.chrome.headless"]._render_path("/print/7?key=abc")

        self.assertFalse(calls[0]["cookies"])

    def test_a_page_behind_a_login_is_lent_one_for_the_render(self):
        calls = self._printed()

        self.env["mystic.chrome.headless"]._render_path("/print/7", user=self.env.user)

        [cookie] = calls[0]["cookies"]
        self.assertEqual(cookie["name"], "session_id")
        self.assertTrue(cookie["httpOnly"], "or the page could read it")
        self.assertIsNone(
            root.session_store.get(cookie["value"]).uid,
            "and the session is gone once the page is printed",
        )

    def test_only_a_path_of_this_server_may_be_printed(self):
        """An address is not a path: "@elsewhere/" points at another host."""
        self._printed()
        renderer = self.env["mystic.chrome.headless"]

        for elsewhere in (
            "@evil.example/x",
            "https://evil.example/x",
            "//evil.example/x",
        ):
            with self.assertRaises(ValueError):
                renderer._render_path(elsewhere)

    def test_printing_is_not_recorded_as_a_sign_in(self):
        """A device log for a render is evidence of something that never was."""
        session = self.env["mystic.chrome.headless"]._lend_session(self.env.user)

        try:
            self.assertTrue(session["_trace_disable"])
        finally:
            root.session_store.delete(session)


@unittest.skipUnless(chrome.find_binary(), "Chrome is not installed")
class TestChromeRenderer(TransactionCase):
    """Driving Chrome, whose failures are quiet ones."""

    def setUp(self):
        super().setUp()
        run_chrome_without_sandbox(self)

    def test_a_page_comes_back_as_a_pdf(self):
        pdf = self.env["mystic.chrome.headless"]._render_url(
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
        """A confined or too-old browser is diagnosed, not just reported."""
        # With the sandbox, so that the first flag it refuses is Chrome's own
        with self.assertRaises(chrome.ChromeError) as refused:
            chrome.render_pdf(PAGE, binary="/bin/ls", timeout=5, no_sandbox=False)

        self.assertIn("/bin/ls", str(refused.exception))
        self.assertIn("--headless", str(refused.exception))

    def test_a_server_without_chrome_says_so(self):
        with self.assertRaises(chrome.ChromeUnavailable):
            chrome.render_pdf(PAGE, binary="/nowhere/chrome")

    def test_a_page_that_cannot_be_reached_is_not_printed(self):
        """Chrome answers an address that is not listening with a sheet of
        its own, which is a PDF like any other."""
        with socket.socket() as bound:
            bound.bind(("127.0.0.1", 0))
            nobody = bound.getsockname()[1]

        with self.assertRaises(chrome.ChromeError) as unreachable:
            chrome.render_pdf(f"http://127.0.0.1:{nobody}/report", timeout=10)

        self.assertIn("could not be loaded", str(unreachable.exception))


@unittest.skipUnless(chrome.find_binary(), "Chrome is not installed")
@tagged("-at_install", "post_install")
class TestWhatTheServerAnswered(HttpCase):
    """A page the server refused is not a page to print."""

    def setUp(self):
        super().setUp()
        run_chrome_without_sandbox(self)

    def test_an_error_page_is_not_printed(self):
        """It renders like anything else, so only its status tells it apart."""
        with self.assertRaises(chrome.ChromeError) as refused:
            self.env["mystic.chrome.headless"]._render_path("/no/such/page")

        self.assertIn("404", str(refused.exception))


class TestProtocolPipes(TransactionCase):
    """The descriptors the protocol is handed down."""

    def test_a_pipe_is_moved_clear_of_the_numbers_chrome_wants(self):
        """On 3 or 4 it could not be moved into place without being lost."""
        readable, writable = os.pipe()

        raised = chrome._out_of_the_way(readable)

        try:
            self.assertGreater(raised, chrome.WRITE_FD)
            self.assertTrue(os.get_inheritable(raised), "or it closes at exec")
            os.write(writable, b"x")
            self.assertEqual(os.read(raised, 1), b"x", "and it is the same pipe")
        finally:
            os.close(raised)
            os.close(writable)


class TestWhatMayBePrinted(TransactionCase):
    """A browser prints pages; it is not a way to read the server's disk."""

    def test_a_local_file_is_not_a_page(self):
        with self.assertRaises(chrome.ChromeError):
            chrome.render_pdf("file:///etc/passwd")

    def test_printing_as_another_user_needs_the_system(self):
        """Printing as somebody else hands out what they can see."""
        # Users that are already there: this module loads before the ones
        # that add required columns to res.users, so a user created here
        # would be inserted without them
        reader = self.env.ref("base.user_admin")
        other = self.env.ref("base.public_user")
        renderer = self.env["mystic.chrome.headless"].with_user(reader)

        with self.assertRaises(AccessError):
            renderer._lend_session(other)

        root.session_store.delete(renderer._lend_session(reader))
