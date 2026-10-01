# License OPL-1

from odoo import api, http, models

from ..tools import chrome

DEFAULT_TIMEOUT = 60


class ReportChrome(models.AbstractModel):
    """Printing a page of this server the way a reader sees it."""

    _name = "report.chrome"
    _description = "Headless Chrome Rendering"

    @api.model
    def _settings(self):
        params = self.env["ir.config_parameter"].sudo()
        return {
            "binary": chrome.find_binary(params.get_param("report_chrome.binary")),
            "timeout": int(
                params.get_param("report_chrome.timeout") or DEFAULT_TIMEOUT
            ),
            # The address the public reaches is not always one this server can
            # talk to, and the round trip through it would be slower and more
            # exposed than printing needs
            "base_url": (
                params.get_param("report_chrome.base_url")
                or params.get_param("web.base.url")
                or ""
            ).rstrip("/"),
        }

    @api.model
    def is_available(self):
        """Whether this server can print with Chrome at all."""
        return bool(self._settings()["binary"]) and chrome.websocket is not None

    @api.model
    def render_url(self, url, paper=None, ready_expression=None, cookies=None):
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
        )

    @api.model
    def render_path(self, path, paper=None, ready_expression=None, user=None):
        """Print a page of this server, as the user it is drawn for.

        Chrome arrives without a session of its own, so it is lent one: made
        here, carried in a cookie, and thrown away with the page. The page
        itself stays an ordinary one behind an ordinary login -- nothing has to
        be opened to the public for a document to be printed.

        :param path: an absolute path of this server, query and all
        :return: the PDF
        """
        session = self._lend_session(user or self.env.user)
        try:
            return self.render_url(
                f"{self._settings()['base_url']}{path}",
                paper=paper,
                ready_expression=ready_expression,
                cookies=[
                    {
                        "name": "session_id",
                        "value": session.sid,
                        "url": self._settings()["base_url"],
                    }
                ],
            )
        finally:
            http.root.session_store.delete(session)

    @api.model
    def _lend_session(self, user):
        """A session for the browser doing the printing, and nobody else."""
        session = http.root.session_store.new()
        session.update(http.get_default_session(), db=self.env.registry.db_name)
        session.update(
            {
                "login": user.login,
                "uid": user.id,
                "context": dict(self.env["res.users"].with_user(user).context_get()),
                "session_token": user._compute_session_token(session.sid),
            }
        )
        http.root.session_store.save(session)
        return session
