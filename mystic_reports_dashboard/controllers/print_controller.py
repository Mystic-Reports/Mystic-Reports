# License OPL-1

from odoo import http
from odoo.http import content_disposition, request

from .dashboard_controller import MysticDashboardController

PERIOD_PARAMS = ("period", "filter_type", "custom_start", "custom_end")


def _period(params):
    return {key: params[key] for key in PERIOD_PARAMS if params.get(key)}


class MysticDashboardPrintController(http.Controller):
    """The dashboard alone on a page, for previewing and for printing.

    The PDF is this page printed by a browser, so preview and paper cannot
    disagree.
    """

    @http.route("/mystic_dashboard/print/<int:dashboard_id>", type="http", auth="user")
    def print_preview(self, dashboard_id, **params):
        """The print page, with everything it draws embedded in it."""
        dashboard = request.env["mystic.dashboard"].browse(dashboard_id).exists()
        if not dashboard:
            raise request.not_found()
        dashboard.check_access("read")

        period = _period(params)
        layout = dashboard.get_layout("print") or dashboard.get_layout("screen")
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
        """The print page as a PDF."""
        dashboard = request.env["mystic.dashboard"].browse(dashboard_id).exists()
        if not dashboard:
            raise request.not_found()
        dashboard.check_access("read")
        pdf = dashboard.render_print_pdf(_period(params))
        return request.make_response(
            pdf,
            headers=[
                ("Content-Type", "application/pdf"),
                ("Content-Length", len(pdf)),
                ("Content-Disposition", content_disposition(f"{dashboard.name}.pdf")),
            ],
        )
