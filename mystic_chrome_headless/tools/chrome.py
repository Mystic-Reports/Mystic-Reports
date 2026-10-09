# License OPL-1

"""Print a page to PDF with headless Chrome.

Odoo's own engine is wkhtmltopdf, which runs no JavaScript: a page that draws
itself cannot be printed that way.

Driven over the DevTools protocol, which ``--print-to-pdf`` cannot replace: it
neither waits for a page nor sets the paper. The protocol goes down inherited
pipes; a debugging port would be reachable by anything on the host, session
and all.
"""

import base64
import fcntl
import json
import logging
import os
import select
import shutil
import tempfile
import time
from urllib.parse import urlparse

from odoo.tools import config

_logger = logging.getLogger(__name__)

# The server's business, not the database's: a settable binary is a settable
# command to run, and a settable address is somewhere to send a lent session.
# Read from this section of the Odoo configuration file.
SECTION = "mystic_chrome_headless"
DEFAULT_TIMEOUT = 60
MM_PER_INCH = 25.4
BINARIES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
# A renderer that reads file:// turns "print this page" into "read any file
# this server can"
SCHEMES = ("http", "https", "data")
# Chrome reserves some 55GB of address space and dies under the cap a worker
# inherits from limit_memory_hard. Lifting that cap for Odoo would unbrake
# every worker, so it is lifted for the browser alone.
PRLIMIT = "prlimit"
# Chrome's own numbers, not a choice made here: it reads requests from 3 and
# writes answers to 4.
READ_FD, WRITE_FD = 3, 4
# What the server answered for the page itself. A sheet comes back either way:
# Chrome prints its own "cannot be reached" page, and an error page of this
# server is a page like any other.
NAVIGATION_STATUS = "performance.getEntriesByType('navigation')[0]?.responseStatus"


def _out_of_the_way(fd):
    """The same pipe, clear of the numbers Chrome wants.

    Moving a descriptor onto itself leaves it close-on-exec, and moving one
    onto the other's number destroys it.
    """
    raised = fcntl.fcntl(fd, fcntl.F_DUPFD, WRITE_FD + 1)
    os.close(fd)
    os.set_inheritable(raised, True)
    return raised


def settings():
    """How to run the browser, and where it fetches from."""
    options = config.misc.get(SECTION, {})
    return {
        "binary": find_binary(options.get("binary")),
        "timeout": int(options.get("timeout") or DEFAULT_TIMEOUT),
        # Only where the sandbox cannot run, which the browser says when it
        # refuses to start
        "no_sandbox": options.get("no_sandbox"),
        # Itself, over the loopback: the public address may be unreachable
        # from here, and printing need not go out and back
        "base_url": (
            options.get("base_url")
            or f"http://127.0.0.1:{config.get('http_port') or 8069}"
        ).rstrip("/"),
    }


class ChromeError(Exception):
    """Chrome could not print the page."""


class ChromeUnavailable(ChromeError):
    """Chrome is not installed."""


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


class _DevTools:
    """The protocol, spoken down a pipe.

    One conversation carries the browser and every page attached to it, each
    answering under its own session.
    """

    def __init__(self, to_browser, from_browser, timeout):
        self.to_browser = to_browser
        self.from_browser = from_browser
        self.timeout = timeout
        self.next_id = 0
        self.buffer = b""

    def call(self, method, session=None, **params):
        self.next_id += 1
        message = {"id": self.next_id, "method": method, "params": params}
        if session:
            message["sessionId"] = session
        os.write(self.to_browser, json.dumps(message).encode() + b"\0")
        deadline = time.time() + self.timeout
        while True:
            answer = self._read(deadline)
            if answer.get("id") != message["id"]:
                # An event, or an answer to a call that timed out
                continue
            if "error" in answer:
                raise ChromeError(f"{method}: {answer['error']}")
            return answer.get("result", {})

    def attach(self, target):
        """Attach to a page and return the session it answers under."""
        return self.call("Target.attachToTarget", targetId=target, flatten=True)[
            "sessionId"
        ]

    def _read(self, deadline):
        while b"\0" not in self.buffer:
            if time.time() > deadline:
                raise ChromeError("Chrome stopped answering")
            readable, _, _ = select.select([self.from_browser], [], [], 0.5)
            if not readable:
                continue
            chunk = os.read(self.from_browser, 65536)
            if not chunk:
                raise ChromeError("Chrome closed the connection")
            self.buffer += chunk
        message, _, self.buffer = self.buffer.partition(b"\0")
        return json.loads(message)


class ChromeSession:
    """A Chrome started for one job, and stopped with it."""

    def __init__(self, binary, timeout=60, no_sandbox=None):
        self.binary = binary
        self.timeout = timeout
        # Chrome's sandbox is a real defence and is given up only where it
        # cannot run: as root it refuses to start without this
        self.no_sandbox = os.geteuid() == 0 if no_sandbox is None else no_sandbox
        self.profile = None
        self.pid = None
        self.log = None
        self.pipes = ()

    def __enter__(self):
        self.profile = tempfile.mkdtemp(prefix="mystic-chrome-")
        # Chrome's own words, for when it refuses to start
        self.log = os.path.join(self.profile, "chrome.log")
        reads, writes = os.pipe(), os.pipe()
        # It reads what we write, and writes what we read
        child_read, self.to_browser = reads
        self.from_browser, child_write = writes
        child_read, child_write = _out_of_the_way(child_read), _out_of_the_way(
            child_write
        )
        self.pipes = (self.to_browser, self.from_browser)

        command = [
            self.binary,
            "--headless=new",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--disable-extensions",
            "--no-first-run",
            "--no-default-browser-check",
            "--hide-scrollbars",
            f"--user-data-dir={self.profile}",
            "--remote-debugging-pipe",
            "about:blank",
        ]
        if self.no_sandbox:
            command.insert(1, "--no-sandbox")
        if shutil.which(PRLIMIT):
            command = [shutil.which(PRLIMIT), "--as=unlimited"] + command

        with open(os.devnull, "wb") as quiet, open(self.log, "wb") as log:
            self.pid = os.posix_spawn(
                command[0],
                command,
                # A session of its own, so the renderers it starts die with it
                dict(os.environ, TMPDIR=self.profile, HOME=self.profile),
                file_actions=[
                    (os.POSIX_SPAWN_DUP2, child_read, READ_FD),
                    (os.POSIX_SPAWN_DUP2, child_write, WRITE_FD),
                    (os.POSIX_SPAWN_DUP2, quiet.fileno(), 1),
                    (os.POSIX_SPAWN_DUP2, log.fileno(), 2),
                ],
                setsid=True,
            )
        os.close(child_read)
        os.close(child_write)
        return self

    def __exit__(self, *exception):
        for pipe in self.pipes:
            try:
                os.close(pipe)
            except OSError:
                _logger.debug("A pipe to Chrome was already closed", exc_info=True)
        if self.pid:
            try:
                os.killpg(os.getpgid(self.pid), 9)
            except OSError:
                _logger.debug("Chrome had already stopped", exc_info=True)
            os.waitpid(self.pid, 0)
        if self.profile:
            shutil.rmtree(self.profile, ignore_errors=True)
        return False

    def complaint(self):
        """The last thing the browser said before it gave up, if anything."""
        try:
            with open(self.log, "rb") as log:
                said = log.read().decode("utf-8", "replace").strip()
        except OSError:
            return ""
        return f": {said[-500:]}" if said else ""

    def connect(self):
        """Talk to the browser, once it is listening."""
        devtools = _DevTools(self.to_browser, self.from_browser, self.timeout)
        try:
            devtools.call("Target.getTargets")
        except (ChromeError, OSError) as answered_nothing:
            raise ChromeError(
                f"{self.binary} did not start{self.complaint()}"
            ) from answered_nothing
        return devtools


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
        # A page that states its own @page size means it
        "preferCSSPageSize": True,
    }


def _answered_with(devtools, page):
    """The status this server gave for the page, or 0 if it never answered."""
    answered = devtools.call(
        "Runtime.evaluate",
        session=page,
        expression=NAVIGATION_STATUS,
        returnByValue=True,
    ).get("result", {})
    return answered.get("value") or 0


def render_pdf(
    url,
    paper=None,
    ready_expression=None,
    cookies=None,
    binary=None,
    timeout=None,
    no_sandbox=None,
):
    """Load a page in Chrome and print it.

    :param url: what to load, which Chrome fetches itself
    :param cookies: as ``Network.setCookie`` takes them; a page behind a login
        needs its session in one
    :param ready_expression: JavaScript that turns true once the page has
        finished drawing itself, which loading alone does not say
    :return: the PDF
    :raise ChromeUnavailable: Chrome is not installed
    :raise ChromeError: the page could not be loaded, Chrome failed, or the
        page never became ready
    """
    if urlparse(url).scheme not in SCHEMES:
        raise ChromeError(f"a browser prints pages, not {url.split(':')[0]}: {url}")
    chosen = settings()
    # Named outright, or whatever the server was configured with
    binary = find_binary(binary) if binary else chosen["binary"]
    if not binary:
        raise ChromeUnavailable("Chrome is not installed")
    timeout = chosen["timeout"] if timeout is None else timeout
    no_sandbox = chosen["no_sandbox"] if no_sandbox is None else no_sandbox

    ready_expression = ready_expression or "document.readyState === 'complete'"
    started = time.time()
    with ChromeSession(binary, timeout=timeout, no_sandbox=no_sandbox) as browser:
        devtools = browser.connect()
        target = devtools.call("Target.createTarget", url="about:blank")["targetId"]
        page = devtools.attach(target)
        devtools.call("Page.enable", session=page)
        devtools.call("Network.enable", session=page)
        for cookie in cookies or []:
            devtools.call("Network.setCookie", session=page, **cookie)
        navigation = devtools.call("Page.navigate", url=url, session=page)
        if navigation.get("errorText"):
            raise ChromeError(f"{url} could not be loaded: {navigation['errorText']}")
        status = _answered_with(devtools, page)
        if status == 404:
            # Odoo serves a session's database only for a host its dbfilter
            # accepts; otherwise the request runs without one, where this
            # page does not exist
            raise ChromeError(
                f"{url} answered 404: the page is not served at this address. "
                "Check base_url in [mystic_chrome_headless] against the "
                "server's dbfilter for that host."
            )
        if status >= 400:
            raise ChromeError(f"{url} answered {status}")

        deadline = started + timeout
        while True:
            ready = devtools.call(
                "Runtime.evaluate",
                session=page,
                expression=ready_expression,
                returnByValue=True,
            ).get("result", {})
            if ready.get("value"):
                break
            if time.time() > deadline:
                raise ChromeError(f"the page was not ready within {timeout}s: {url}")
            time.sleep(0.1)
        pdf = devtools.call("Page.printToPDF", session=page, **_paper_args(paper))
    _logger.info("Printed %s with Chrome in %.1fs", url, time.time() - started)
    return base64.b64decode(pdf["data"])
