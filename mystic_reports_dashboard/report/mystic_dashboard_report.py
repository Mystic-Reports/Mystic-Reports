# License OPL-1

from odoo import api, fields, models


class ReportDashboard(models.AbstractModel):
    """Values the dashboard PDF is rendered from."""

    _name = "report.mystic_reports_dashboard.report_dashboard"
    _description = "Dashboard Report"

    @api.model
    def _get_report_values(self, docids, data=None):
        dashboards = self.env["mystic.dashboard"].browse(docids)
        labels = dict(self.env["mystic.dashboard"]._fields["default_period"].selection)
        # The period on screen is the reader's own choice, so it travels in the
        # context; a dashboard printed without one falls back to its default
        period = (
            self.env.context.get("dashboard_period") or dashboards[:1].default_period
        )
        return {
            "doc_ids": docids,
            "doc_model": "mystic.dashboard",
            "docs": dashboards,
            "period_label": labels.get(period, "All time"),
            "generated_at": fields.Datetime.context_timestamp(
                dashboards, fields.Datetime.now()
            ).strftime("%d.%m.%Y %H:%M"),
        }


class IrActionsReport(models.Model):
    _inherit = "ir.actions.report"

    def get_paperformat(self):
        """Print a dashboard on the paper its print layout asks for."""
        self.ensure_one()
        landscape = self.env.context.get("mystic_dashboard_landscape")
        if (
            landscape
            and self.report_name == "mystic_reports_dashboard.report_dashboard"
        ):
            return self.env.ref(
                "mystic_reports_dashboard.paperformat_dashboard_landscape"
            )
        return super().get_paperformat()
