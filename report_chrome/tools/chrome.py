# License OPL-1

"""Print a page to PDF with headless Chrome.

Odoo renders reports with wkhtmltopdf, whose browser is older than CSS grid
and runs no JavaScript: a page that draws itself -- a chart, a dashboard --
cannot be printed that way. Chrome prints what the reader sees.

Chrome is driven over the DevTools protocol rather than ``--print-to-pdf``,
which gives no way to wait for a page to say it is ready and no control over
the paper beyond the defaults.
"""

import base64
import json
import logging
import os
import shutil
import socket
import subprocess
import tempfile
import time

import requests

_logger = logging.getLogger(__name__)

try:
    import websocket
except ImportError:  # pragma: no cover - the module reports it at runtime
    websocket = None

MM_PER_INCH = 25.4
BINARIES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
# Chrome maps far more address space than it uses; a worker started under
# Odoo's limit_memory_hard passes that cap on to it, where it dies
PRLIMIT = "prlimit"


class ChromeError(Exception):
    """Chrome could not print the page."""


class ChromeUnavailable(ChromeError):
    """Chrome, or the library used to drive it, is not installed."""


def find_binary(configured=None):
    """Path of the Chrome to drive, or None when there is none.

    :param configured: a path from the configuration, which wins when set
    """
    if configured:
        return configured if os.path.isfile(configured) else None
    for name in BINARIES:
        found = shutil.which(name)
        if found:
            return found
    return None


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class _DevTools:
    """One conversation with Chrome over a DevTools websocket."""

    def __init__(self, url, timeout):
        self.connection = websocket.create_connection(url, timeout=timeout)
        self.next_id = 0

    def call(self, method, **params):
        self.next_id += 1
        ident = self.next_id
        self.connection.send(
            json.dumps({"id": ident, "method": method, "params": params})
        )
        while True:
            message = json.loads(self.connection.recv())
            if message.get("id") != ident:
                # An event, or an answer to a call that timed out
                continue
            if "error" in message:
                raise ChromeError(f"{method}: {message['error']}")
            return message.get("result", {})

    def close(self):
        try:
            self.connection.close()
        except Exception:
            _logger.debug("Chrome's socket was already gone", exc_info=True)


class ChromeSession:
    """A Chrome started for one job, and stopped with it."""

    def __init__(self, binary, timeout=60):
        self.binary = binary
        self.timeout = timeout
        self.profile = None
        self.process = None
        self.port = None
        self.log = None
        self.log_file = None

    def __enter__(self):
        self.profile = tempfile.mkdtemp(prefix="report-chrome-")
        self.port = _free_port()
        # Kept rather than discarded: a browser that will not start says why
        # here, and "it stopped" on its own is no help to anyone
        self.log = os.path.join(self.profile, "chrome.log")
        self.log_file = open(self.log, "wb")
        command = [
            self.binary,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--disable-extensions",
            "--no-first-run",
            "--no-default-browser-check",
            "--hide-scrollbars",
            f"--user-data-dir={self.profile}",
            f"--remote-debugging-port={self.port}",
            # Chrome refuses a websocket whose Origin it was not told about
            "--remote-allow-origins=*",
            "about:blank",
        ]
        if shutil.which(PRLIMIT):
            command = [PRLIMIT, "--as=unlimited"] + command
        self.process = subprocess.Popen(
            command,
            # Its own profile, and a session of its own so the renderers it
            # starts are killed with it
            env=dict(os.environ, TMPDIR=self.profile, HOME=self.profile),
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=self.log_file,
        )
        return self

    def __exit__(self, *exception):
        if self.log_file:
            self.log_file.close()
        if self.process:
            try:
                os.killpg(os.getpgid(self.process.pid), 9)
            except OSError:
                _logger.debug("Chrome had already stopped", exc_info=True)
            self.process.wait()
        if self.profile:
            shutil.rmtree(self.profile, ignore_errors=True)
        return False

    def _devtools_json(self, path):
        response = requests.get(f"http://127.0.0.1:{self.port}/json/{path}", timeout=5)
        response.raise_for_status()
        return response.json()

    def complaint(self):
        """The last thing the browser said before it gave up, if anything."""
        try:
            with open(self.log, "rb") as log:
                said = log.read().decode("utf-8", "replace").strip()
        except OSError:
            return ""
        return f": {said[-500:]}" if said else ""

    def browser_url(self):
        """Wait for Chrome to open its debugging port and give its address."""
        deadline = time.time() + self.timeout
        while time.time() < deadline:
            if self.process.poll() is not None:
                raise ChromeError(
                    f"{self.binary} stopped before it was ready{self.complaint()}"
                )
            try:
                return self._devtools_json("version")["webSocketDebuggerUrl"]
            except Exception:
                time.sleep(0.1)
        raise ChromeError(
            f"{self.binary} never opened its debugging port{self.complaint()}"
        )

    def open_page(self, browser):
        """Open a tab and return a conversation with it."""
        target = browser.call("Target.createTarget", url="about:blank")["targetId"]
        for page in self._devtools_json("list"):
            if page.get("id") == target:
                return _DevTools(page["webSocketDebuggerUrl"], self.timeout)
        raise ChromeError("Chrome opened no page")


def _paper_args(paper):
    """Paper settings, in the inches Chrome asks for."""
    paper = paper or {}
    width = paper.get("width_mm", 210)
    height = paper.get("height_mm", 297)
    margin = paper.get("margin_mm", 0) / MM_PER_INCH
    return {
        "paperWidth": width / MM_PER_INCH,
        "paperHeight": height / MM_PER_INCH,
        "marginTop": margin,
        "marginBottom": margin,
        "marginLeft": margin,
        "marginRight": margin,
        "printBackground": True,
        # A page that states its own @page size means it, these are the default
        "preferCSSPageSize": True,
    }


def render_pdf(
    url, binary=None, paper=None, ready_expression=None, timeout=60, cookies=None
):
    """Load a page in Chrome and print it.

    :param url: what to load, which Chrome fetches itself
    :param cookies: what to carry when fetching it, as ``Network.setCookie``
        takes them -- a page behind a login needs the session in one
    :param ready_expression: JavaScript that turns true when the page has
        finished drawing itself. Waiting for the document to load is not
        enough for a page whose contents arrive afterwards.
    :return: the PDF
    :raise ChromeUnavailable: Chrome, or websocket-client, is not installed
    :raise ChromeError: Chrome failed or the page never became ready
    """
    if websocket is None:
        raise ChromeUnavailable("python3-websocket-client is not installed")
    binary = find_binary(binary)
    if not binary:
        raise ChromeUnavailable("Chrome is not installed")

    ready_expression = ready_expression or "document.readyState === 'complete'"
    started = time.time()
    with ChromeSession(binary, timeout=timeout) as session:
        browser = _DevTools(session.browser_url(), timeout)
        page = None
        try:
            page = session.open_page(browser)
            page.call("Page.enable")
            page.call("Network.enable")
            for cookie in cookies or []:
                page.call("Network.setCookie", **cookie)
            page.call("Page.navigate", url=url)
            deadline = started + timeout
            while True:
                ready = page.call(
                    "Runtime.evaluate",
                    expression=ready_expression,
                    returnByValue=True,
                ).get("result", {})
                if ready.get("value"):
                    break
                if time.time() > deadline:
                    raise ChromeError(
                        f"the page was not ready within {timeout}s: {url}"
                    )
                time.sleep(0.1)
            pdf = page.call("Page.printToPDF", **_paper_args(paper))
        finally:
            if page:
                page.close()
            browser.close()
    _logger.info("Printed %s with Chrome in %.1fs", url, time.time() - started)
    return base64.b64decode(pdf["data"])
