# License OPL-1

from odoo import http
from odoo.http import content_disposition, request

from .dashboard_controller import MysticDashboardController

# What the page passes on to the widgets, straight from the address
PERIOD_PARAMS = ("period", "filter_type", "custom_start", "custom_end")


class MysticDashboardPrintController(http.Controller):
    """The dashboard alone on a page: what a reader previews, and what the
    printer draws from.

    The printed document is this page, rather than a second rendering of it in
    a report template -- the browser that draws a dashboard on screen is the
    one that puts it on paper.
    """

    @http.route("/mystic_dashboard/print/<int:dashboard_id>", type="http", auth="user")
    def print_preview(self, dashboard_id, **params):
        """The page itself, for a reader or for the printer.

        An ordinary page behind an ordinary login: the browser that prints it
        is lent a session of its own for the one page it draws.
        """
        dashboard = request.env["mystic.dashboard"].browse(dashboard_id).exists()
        if not dashboard:
            raise request.not_found()
        dashboard.check_access("read")

        period = {key: params.get(key) for key in PERIOD_PARAMS if params.get(key)}
        layout = dashboard.get_layout("print") or dashboard.get_layout("screen")
        # The page asks the server for nothing once it has this: one moment's
        # data, drawn once, with nothing left to wait for
        payload = MysticDashboardController().load_dashboard(
            dashboard.id, layout_kind=layout.kind if layout else "screen"
        )
        return request.render(
            "mystic_reports_dashboard.print_page",
            {
                "session_info": request.env["ir.http"].session_info(),
                "debug": request.session.debug or "",
                "title": dashboard.name,
                "print_info": {
                    **period,
                    "dashboard_id": dashboard.id,
                    "page": layout.page_setup() if layout.kind == "print" else None,
                    "payload": payload,
                    "snapshot": dashboard.print_snapshot(period),
                },
            },
        )

    @http.route(
        "/mystic_dashboard/print_pdf/<int:dashboard_id>", type="http", auth="user"
    )
    def print_pdf(self, dashboard_id, **params):
        """The same page, printed."""
        dashboard = request.env["mystic.dashboard"].browse(dashboard_id).exists()
        if not dashboard:
            raise request.not_found()
        pdf = dashboard.render_print_pdf(
            {key: params[key] for key in PERIOD_PARAMS if params.get(key)}
        )
        return request.make_response(
            pdf,
            headers=[
                ("Content-Type", "application/pdf"),
                ("Content-Length", len(pdf)),
                ("Content-Disposition", content_disposition(f"{dashboard.name}.pdf")),
            ],
        )
