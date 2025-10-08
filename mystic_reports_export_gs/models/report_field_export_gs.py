import logging
from datetime import datetime, timedelta

from odoo import _, api, exceptions, fields, models

_logger = logging.getLogger(__name__)


class ReportFieldExportGS(models.Model):
    _name = "mystic.report.field.export.gs"
    _description = "Field Export to Google Sheets Configuration"
    _order = "name"

    name = fields.Char(required=True, index=True)

    model_id = fields.Many2one(
        comodel_name="ir.model",
        string="Model",
        required=True,
        index=True,
        ondelete="cascade",
        domain="[('transient', '=', False)]",
        help="The model to export data from",
    )
    model_name = fields.Char(
        related="model_id.model",
        string="Model Technical Name",
        readonly=True,
        store=True,
    )

    period_type = fields.Selection(
        [("daily", "Daily"), ("weekly", "Weekly"), ("monthly", "Monthly")],
        string="Period Type",
        required=True,
        default="daily",
        index=True,
    )
    period_start = fields.Datetime(
        string="Period Start",
        compute="_compute_period_dates",
        readonly=True,
        store=False,
    )
    period_end = fields.Datetime(
        string="Period End", compute="_compute_period_dates", readonly=True, store=False
    )

    field_ids = fields.Many2many(
        comodel_name="ir.model.fields",
        relation="mystic_field_export_gs_fields_rel",
        column1="export_id",
        column2="field_id",
        string="Fields to Export",
        domain="[('model_id', '=', model_id), ('store', '=', True)]",
    )
    field_count = fields.Integer(compute="_compute_field_count", readonly=True)

    document_id = fields.Many2one(
        comodel_name="mystic.gs.document",
        string="Google Spreadsheet",
    )
    page_id = fields.Many2one(
        comodel_name="mystic.gs.document.page",
        string="Sheet/Page",
        domain="[('document_id', '=', document_id)]",
    )

    cron_enabled = fields.Boolean(string="Enable Scheduled Export", default=False)
    cron_interval = fields.Integer(
        string="Export Interval (Minutes)", default=60, help="Minutes between exports"
    )
    cron_id = fields.Many2one(
        comodel_name="ir.cron", string="Scheduled Action", readonly=True
    )

    last_export_date = fields.Datetime(string="Last Export", readonly=True)
    active = fields.Boolean(default=True, index=True)

    @api.depends("period_type")
    def _compute_period_dates(self):
        for record in self:
            now = datetime.now()
            if record.period_type == "daily":
                record.period_start = now - timedelta(days=1)
                record.period_end = now
            elif record.period_type == "weekly":
                record.period_start = now - timedelta(weeks=1)
                record.period_end = now
            elif record.period_type == "monthly":
                record.period_start = now - timedelta(days=30)
                record.period_end = now
            else:
                record.period_start = now
                record.period_end = now

    @api.depends("field_ids")
    def _compute_field_count(self):
        for record in self:
            record.field_count = len(record.field_ids)

    def _get_default_field_ids(self):
        """Get all stored fields from selected model, excluding technical fields."""
        self.ensure_one()
        if not self.model_id:
            return []

        excluded_fields = {
            "id",
            "create_uid",
            "create_date",
            "write_uid",
            "write_date",
            "__last_update",
            "time",
        }
        fields_to_select = self.env["ir.model.fields"].search(
            [
                ("model_id", "=", self.model_id.id),
                ("store", "=", True),
                ("name", "not in", list(excluded_fields)),
            ]
        )
        return fields_to_select.ids

    @api.constrains("field_ids")
    def _check_field_ids(self):
        for record in self:
            if not record.field_ids:
                raise exceptions.ValidationError(
                    _("At least one field must be selected for export.")
                )

    @api.constrains("cron_interval")
    def _check_cron_interval(self):
        for record in self:
            if record.cron_enabled and record.cron_interval <= 0:
                raise exceptions.ValidationError(
                    _("Export interval must be > 0 when scheduled export is enabled.")
                )

    def _get_period_domain(self):
        """Get domain for records within report period.

        Override this method in inherited modules to customize date field.
        Default uses 'date' field.
        """
        self.ensure_one()
        return [
            ("date", ">=", self.period_start),
            ("date", "<=", self.period_end),
        ]

    def _get_record_data(self) -> dict:
        """Fetch record data with selected fields."""
        self.ensure_one()
        if not self.model_name:
            return {}

        records = self.env[self.model_name].search(self._get_period_domain())
        field_names = [f.name for f in self.field_ids]
        if not field_names:
            return {}
        records_list = records.read(field_names)
        return {r["id"]: r for r in records_list}

    def _prepare_export_data(self):
        """Prepare data for export to Google Sheets."""
        self.ensure_one()
        record_data = self._get_record_data()
        if not record_data:
            return {}, {}

        headers = [f.name for f in self.field_ids]
        headers_dict = {h: i for i, h in enumerate(headers)}
        return record_data, headers_dict

    def get_spreadsheet_settings(self):
        """Get Google Sheets configuration."""
        self.ensure_one()
        if not self.document_id or not self.page_id:
            raise exceptions.ValidationError(
                _("Google Sheets document and page must be configured.")
            )

        return (
            self.document_id.spreadsheet_id,
            self.page_id.page_name,
            self.page_id.page_id or 0,
        )

    def action_export_to_gs(self):
        """Export report to Google Sheets."""
        self.ensure_one()

        from odoo.addons.mystic_reports_utils_gs import GoogleSheetRenderer

        from ..generators.field_export_gs import ReportFieldExportGS

        renderer = GoogleSheetRenderer(*self.get_spreadsheet_settings())
        generator = ReportFieldExportGS(renderer, self)
        generator.generate_data()
        renderer.send_data()

        self.write({"last_export_date": fields.Datetime.now()})

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Export to Google Sheets"),
                "message": _("Successfully exported to Google Sheets"),
                "type": "success",
                "sticky": False,
            },
        }

    def cron_export_to_gs(self):
        """Called by cron to export data."""
        for record in self:
            if not record.cron_enabled:
                continue
            try:
                record.action_export_to_gs()
            except Exception as e:
                self.env["ir.logging"].sudo().create(
                    {
                        "name": "mystic.report.field.export.gs",
                        "type": "server",
                        "level": "error",
                        "message": _("Failed to export report %s: %s")
                        % (record.name, str(e)),
                        "path": "cron_export_to_gs",
                        "func": "cron_export_to_gs",
                        "line": 0,
                    }
                )

    def _create_or_update_cron(self):
        """Create or update cron record."""
        self.ensure_one()
        if self.cron_enabled:
            if not self.cron_id:
                cron = (
                    self.env["ir.cron"]
                    .sudo()
                    .create(
                        {
                            "name": _("Field Export: %s") % self.name,
                            "model_id": self.env["ir.model"]
                            ._get("mystic.report.field.export.gs")
                            .id,
                            "state": "code",
                            "code": f"model.browse({self.id}).cron_export_to_gs()",
                            "interval_number": self.cron_interval,
                            "interval_type": "minutes",
                            "active": True,
                            "user_id": self.env.ref("base.user_root").id,
                        }
                    )
                )
                self.write({"cron_id": cron.id})
            else:
                self.cron_id.sudo().write(
                    {
                        "name": _("Field Export: %s") % self.name,
                        "interval_number": self.cron_interval,
                        "active": True,
                    }
                )
        elif self.cron_id:
            self.cron_id.sudo().write({"active": False})

    @api.onchange("model_id")
    def _onchange_model_id(self):
        """Clear field selection when model changes."""
        if self.model_id:
            self.field_ids = [(5, 0, 0)]

    def write(self, vals):
        result = super().write(vals)
        if "cron_enabled" in vals or "cron_interval" in vals or "name" in vals:
            for record in self:
                record._create_or_update_cron()
        return result

    def unlink(self):
        crons = self.mapped("cron_id")
        result = super().unlink()
        crons.sudo().unlink()
        return result
