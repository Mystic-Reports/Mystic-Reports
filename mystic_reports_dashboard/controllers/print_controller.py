# License OPL-1

from odoo import http
from odoo.http import content_disposition, request
from odoo.tools import json_default
from odoo.tools.json import scriptsafe

PERIOD_PARAMS = ("period", "period_id", "filter_type", "custom_start", "custom_end")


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

        period = _period(params) or dashboard._default_period_params()
        print_layout = dashboard._get_layout("print")
        payload = dashboard._view_data("print" if print_layout else "screen")
        return request.render(
            "mystic_reports_dashboard.print_page",
            {
                "session_info": request.env["ir.http"].session_info(),
                "debug": request.session.debug or "",
                "title": dashboard.name,
                # Encoded as the web client's requests are, so that whatever a
                # widget draws on screen also prints (a date in a condition)
                "print_info": scriptsafe.dumps(
                    {
                        **period,
                        "dashboard_id": dashboard.id,
                        "page": print_layout._page_setup() if print_layout else None,
                        "payload": payload,
                        "snapshot": dashboard._print_snapshot(period),
                        "placeholders": dashboard.with_context(
                            **request.env[
                                "mystic.dashboard.period.mixin"
                            ]._dashboard_period_context(period)
                        )._placeholders(),
                    },
                    default=json_default,
                ),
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
        pdf = dashboard._render_print_pdf(_period(params))
        return request.make_response(
            pdf,
            headers=[
                ("Content-Type", "application/pdf"),
                ("Content-Length", len(pdf)),
                ("Content-Disposition", content_disposition(f"{dashboard.name}.pdf")),
            ],
        )
