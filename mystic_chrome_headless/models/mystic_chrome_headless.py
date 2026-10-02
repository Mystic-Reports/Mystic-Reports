# License OPL-1

from contextlib import contextmanager
from urllib.parse import urlparse

from odoo import api, http, models
from odoo.exceptions import AccessError

from ..tools import chrome


class MysticChromeHeadless(models.AbstractModel):
    """Printing a page of this server the way a reader sees it."""

    _name = "mystic.chrome.headless"
    _description = "Headless Chrome Rendering"

    @api.model
    def _is_available(self):
        """Whether this server can print with Chrome at all."""
        return bool(chrome.settings()["binary"])

    @api.model
    def _render_url(self, url, paper=None, ready_expression=None, user=None):
        """Print a page Chrome can reach.

        :param paper: dict with ``width_mm``, ``height_mm`` and ``margin_mm``
        :param ready_expression: JavaScript that turns true once the page has
            finished drawing itself
        :param user: who to lend a session to, or None to let the page say
        :return: the PDF
        """
        with self._lent_session(user, url) as cookies:
            return chrome.render_pdf(
                url,
                paper=paper,
                ready_expression=ready_expression,
                cookies=cookies,
            )

    @api.model
    def _render_path(self, path, paper=None, ready_expression=None, user=None):
        """Print a page of this server.

        :param path: an absolute path of this server, query and all
        :return: the PDF
        """
        base_url = chrome.settings()["base_url"]
        url = f"{base_url}{path}"
        # A path, and nothing that turns into another host: "@elsewhere/" would
        # read as a password and leave the address pointing anywhere
        if (
            not path.startswith("/")
            or path.startswith("//")
            or urlparse(url).netloc != urlparse(base_url).netloc
        ):
            raise ValueError(f"not a path of this server: {path}")
        return self._render_url(
            url, paper=paper, ready_expression=ready_expression, user=user
        )

    @api.model
    @contextmanager
    def _lent_session(self, user, url):
        """What the browser is let in with, for the length of one render.

        Chrome has no session. A page that carries its own key needs none; one
        behind a login is lent its reader's, in a cookie that dies with the
        render.
        """
        if not user:
            yield None
            return
        session = self._lend_session(user)
        try:
            yield [
                {
                    "name": "session_id",
                    "value": session.sid,
                    "url": url,
                    # Out of reach of whatever the page runs, and sent nowhere
                    # but back to the page it was issued for
                    "httpOnly": True,
                    "sameSite": "Strict",
                    "secure": url.startswith("https:"),
                }
            ]
        finally:
            http.root.session_store.delete(session)

    @api.model
    def _lend_session(self, user):
        """A session for the browser doing the printing, and nobody else.

        Printing as somebody else hands out what that person can see, so it is
        left to code running as the system.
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
                # A print is not a sign-in
                "_trace_disable": True,
            }
        )
        http.root.session_store.save(session)
        return session
