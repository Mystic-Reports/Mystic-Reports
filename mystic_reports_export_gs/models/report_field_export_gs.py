from datetime import date, datetime, time, timedelta

from odoo import _, api, exceptions, fields, models
from odoo.fields import Command
from odoo.osv import expression
from odoo.tools.safe_eval import safe_eval

from odoo.addons.mystic_reports_utils_gs import GoogleSheetRenderer
from odoo.addons.mystic_reports_utils_gs.renderer.google_sheet_renderer import (
    GS_NOTIFICATION_NO_DATA,
    GS_NOTIFICATION_SUCCESS,
)


class ReportFieldExportGSField(models.Model):
    _name = "mystic.report.field.export.gs.field"
    _description = "Field Export Line"
    _order = "sequence,id"

    mystic_export_id = fields.Many2one(
        comodel_name="mystic.report.field.export.gs",
        string="Export Configuration",
        required=True,
        ondelete="cascade",
        index=True,
    )
    field_id = fields.Many2one(
        comodel_name="ir.model.fields",
        string="Field",
        required=True,
        ondelete="cascade",
        delegate=True,
    )
    sequence = fields.Integer(string="Sequence", default=10, index=True)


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
    domain = fields.Char(
        string="Filter Domain",
        default="[]",
        help="Additional domain filter to restrict which records are exported",
    )

    period_type = fields.Selection(
        [
            ("day", "Day"),
            ("week", "Week"),
            ("month", "Month"),
            ("year", "Year"),
            ("fixed_start", "Fixed Start Date"),
        ],
        string="Period Type",
        default="week",
        index=True,
    )
    fixed_start_date = fields.Date(
        string="Start Date",
        help="Fixed start date for the period (used when period type is 'Fixed Start Date')",
    )

    date_field_id = fields.Many2one(
        comodel_name="ir.model.fields",
        string="Date Field",
        domain="["
        "('model_id', '=', model_id), ('ttype', 'in', ['date', 'datetime']),"
        " ('store', '=', True)]",
        help="Datetime field to use for filtering and ordering records",
    )
    date_field_name = fields.Char(
        related="date_field_id.name",
        string="Date Field Name",
        readonly=True,
        store=True,
    )

    field_line_ids = fields.One2many(
        comodel_name="mystic.report.field.export.gs.field",
        inverse_name="mystic_export_id",
        string="Fields to Export",
        copy=True,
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

    cron_enabled = fields.Boolean(
        string="Enable Scheduled Export",
        default=False,
        index=True,
        help="Enable automatic scheduled exports",
    )
    cron_interval = fields.Integer(
        string="Export Interval (Minutes)", default=60, help="Minutes between exports"
    )
    cron_id = fields.Many2one(
        comodel_name="ir.cron", string="Scheduled Action", readonly=True
    )

    last_export_date = fields.Datetime(string="Last Export", readonly=True)
    active = fields.Boolean(default=True, index=True)
    show_oldest_first = fields.Boolean(
        string="Show Oldest First",
        default=False,
        help="Reverse order to show oldest records first",
    )

    is_export_ready = fields.Boolean(compute="_compute_is_export_ready", store=False)
    report_period = fields.Char(
        compute="_compute_report_period", string="Report Period", store=False
    )

    def _get_period_start(self):
        """Calculate period start based on period_type and fixed_start_date."""
        self.ensure_one()
        now = datetime.now()

        if self.period_type == "fixed_start":
            if self.fixed_start_date:
                return datetime.combine(self.fixed_start_date, time.min)
            return now - timedelta(weeks=1)
        elif self.period_type == "day":
            return now - timedelta(days=1)
        elif self.period_type == "week":
            return now - timedelta(weeks=1)
        elif self.period_type == "month":
            return now - timedelta(days=30)
        elif self.period_type == "year":
            return now - timedelta(days=365)
        return now - timedelta(weeks=1)

    def _get_period_end(self):
        """Period end is always now."""
        return datetime.now()

    @api.depends("field_line_ids")
    def _compute_field_count(self):
        for record in self:
            record.field_count = len(record.field_line_ids)

    @api.depends("document_id", "page_id", "field_line_ids")
    def _compute_is_export_ready(self):
        for record in self:
            record.is_export_ready = bool(
                record.document_id and record.page_id and record.field_line_ids
            )

    @api.depends("period_type", "fixed_start_date")
    def _compute_report_period(self):
        for record in self:
            if record.period_type == "fixed_start" and record.fixed_start_date:
                record.report_period = (
                    f"from {record.fixed_start_date.strftime('%d.%m.%y')}"
                )
            else:
                period_type_label = dict(self._fields["period_type"].selection).get(
                    record.period_type, "Week"
                )
                record.report_period = period_type_label

    @api.onchange("model_id")
    def _onchange_model_id(self):
        self.date_field_id = False
        self.domain = "[]"
        self.field_line_ids = [Command.clear()]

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
        }
        fields_to_select = self.env["ir.model.fields"].search(
            [
                ("model_id", "=", self.model_id.id),
                ("store", "=", True),
                ("name", "not in", list(excluded_fields)),
            ]
        )
        return fields_to_select.ids

    @api.constrains("cron_interval")
    def _check_cron_interval(self):
        for record in self:
            if record.cron_enabled and record.cron_interval <= 0:
                raise exceptions.ValidationError(
                    _("Export interval must be > 0 when scheduled export is enabled.")
                )

    @api.constrains("date_field_id", "model_id")
    def _check_date_field(self):
        for record in self:
            if record.model_id and not record.date_field_id:
                raise exceptions.ValidationError(
                    _("Please select a Date Field for filtering and ordering records.")
                )

    def _get_full_domain(self):
        """Get combined domain for filtering records.

        Combines period-based filtering with custom domain filter.
        """
        self.ensure_one()
        date_field = self.date_field_name or "date"
        period_domain = [
            (date_field, ">=", self._get_period_start()),
            (date_field, "<=", self._get_period_end()),
        ]

        custom_domain = safe_eval(self.domain or "[]")
        return expression.AND([period_domain, custom_domain])

    def _serialize_value(self, value):
        """Convert Odoo field values to Google Sheets-compatible scalars."""
        if value is False or value is None:
            return ""
        if isinstance(value, tuple):
            return value[1] if len(value) > 1 else str(value[0])
        elif isinstance(value, list):
            return ", ".join(
                str(item[1] if isinstance(item, tuple) else item) for item in value
            )
        elif isinstance(value, (datetime, date, time)):
            return value.isoformat()
        elif hasattr(value, "_name"):
            return self._serialize_value(value.read())
        return str(value)

    def _get_record_data(self):
        """Fetch record data with selected fields."""
        self.ensure_one()
        domain = self._get_full_domain()

        ordered_fields = self.field_line_ids.sorted("sequence").mapped("field_id")
        field_names = [f.name for f in ordered_fields]
        if not field_names:
            return {}

        date_field = self.date_field_name or "create_date"
        order = f"{date_field} ASC" if self.show_oldest_first else f"{date_field} DESC"
        records_list = (
            self.env[self.model_name]
            .sudo()
            .search_read(domain, field_names, order=order)
        )
        return {r["id"]: r for r in records_list}

    def _prepare_export_data(self):
        """Prepare data for export to Google Sheets."""
        self.ensure_one()
        record_data = self._get_record_data()
        if not record_data:
            return {}, {}

        ordered_fields = self.field_line_ids.sorted("sequence").mapped("field_id")
        name_to_desc = {f.name: f.field_description for f in ordered_fields}

        serialized_data = {}
        for record_id, record in record_data.items():
            serialized_data[record_id] = {
                name_to_desc.get(key, key): self._serialize_value(val)
                for key, val in record.items()
            }

        headers = [f.field_description for f in ordered_fields]
        headers_dict = {h: i for i, h in enumerate(headers)}
        return serialized_data, headers_dict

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
        if not self.field_line_ids:
            raise exceptions.UserError(
                _("At least one field must be selected for export.")
            )

        from ..generators.field_export_gs import ReportFieldExportGS

        renderer = GoogleSheetRenderer(*self.get_spreadsheet_settings())
        generator = ReportFieldExportGS(renderer, self)
        generator.generate_data()
        result = renderer.send_data()
        if not result:
            return GS_NOTIFICATION_NO_DATA
        self.write({"last_export_date": fields.Datetime.now()})

        return GS_NOTIFICATION_SUCCESS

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
                            "model_id": self.env["ir.model"]._get(self._name).id,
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

    def write(self, vals):
        result = super().write(vals)
        if "cron_enabled" in vals or "cron_interval" in vals or "name" in vals:
            for record in self:
                record._create_or_update_cron()
        return result

    def unlink(self):
        crons = self.mapped("cron_id").exists()
        result = super().unlink()
        if crons:
            crons.sudo().unlink()
        return result
