# License OPL-1

from odoo import api, http, models
from odoo.exceptions import AccessError
from odoo.tools import config

from ..tools import chrome

# Which browser to run, how long to wait for it and where it fetches from are
# the server's business, not the database's: a settable binary is a settable
# command to run, and a settable address is somewhere to send the session
# cookie this module lends out. They are read from the [mystic_chrome_headless]
# section of the Odoo configuration file.
SECTION = "mystic_chrome_headless"
DEFAULT_TIMEOUT = 60


class MysticChromeHeadless(models.AbstractModel):
    """Printing a page of this server the way a reader sees it."""

    _name = "mystic.chrome.headless"
    _description = "Headless Chrome Rendering"

    @api.model
    def _settings(self):
        options = config.misc.get(SECTION, {})
        return {
            "binary": chrome.find_binary(options.get("binary")),
            "timeout": int(options.get("timeout") or DEFAULT_TIMEOUT),
            # Only where the sandbox cannot run, which the browser says when
            # it refuses to start
            "no_sandbox": options.get("no_sandbox"),
            # Itself, over the loopback: the public address may be unreachable
            # from here, and printing need not go out and back
            "base_url": (
                options.get("base_url")
                or f"http://127.0.0.1:{config.get('http_port') or 8069}"
            ).rstrip("/"),
        }

    @api.model
    def _is_available(self):
        """Whether this server can print with Chrome at all."""
        return bool(self._settings()["binary"])

    @api.model
    def _render_url(self, url, paper=None, ready_expression=None, cookies=None):
        """Print a page Chrome can reach.

        :param paper: dict with ``width_mm``, ``height_mm`` and ``margin_mm``
        :param ready_expression: JavaScript that turns true once the page has
            finished drawing itself
        :return: the PDF
        """
        settings = self._settings()
        return chrome.render_pdf(
            url,
            binary=settings["binary"],
            paper=paper,
            ready_expression=ready_expression,
            timeout=settings["timeout"],
            cookies=cookies,
            no_sandbox=settings["no_sandbox"],
        )

    @api.model
    def _render_path(
        self, path, paper=None, ready_expression=None, cookies=None, user=None
    ):
        """Print a page of this server.

        Chrome arrives with no session. How the page lets it in is the page's
        own business: a one-time key in the address asks the least of it, and
        is what a page should use when it can. Naming a ``user`` instead lends
        the browser that user's session for the length of the render, which a
        page needs only if it goes on asking the server for things once it is
        open.

        :param path: an absolute path of this server, query and all
        :param user: who to lend a session to, or None to let the page say
        :return: the PDF
        """
        base_url = self._settings()["base_url"]
        session = self._lend_session(user) if user else None
        if session:
            cookies = (cookies or []) + [
                {
                    "name": "session_id",
                    "value": session.sid,
                    "url": base_url,
                    # Out of reach of whatever the page runs, and sent nowhere
                    # but back to the page it was issued for
                    "httpOnly": True,
                    "sameSite": "Strict",
                    "secure": base_url.startswith("https:"),
                }
            ]
        try:
            return self._render_url(
                f"{base_url}{path}",
                paper=paper,
                ready_expression=ready_expression,
                cookies=cookies,
            )
        finally:
            if session:
                http.root.session_store.delete(session)

    @api.model
    def _lend_session(self, user):
        """A session for the browser doing the printing, and nobody else.

        Printing as somebody else is how a report hands out what its reader
        may not see, so it is left to code running as the system -- a cron
        sending a document to the person it is for, say.
        """
        if user != self.env.user and not self.env.su:
            raise AccessError(
                self.env._("Printing as another user is not allowed here.")
            )
        session = http.root.session_store.new()
        session.update(http.get_default_session(), db=self.env.registry.db_name)
        session.update(
            {
                "login": user.login,
                "uid": user.id,
                "context": dict(self.env["res.users"].with_user(user).context_get()),
                "session_token": user._compute_session_token(session.sid),
                # A print is not a sign-in: logging it as a device of the
                # user's would be evidence of something that never happened
                "_trace_disable": True,
            }
        )
        http.root.session_store.save(session)
        return session
