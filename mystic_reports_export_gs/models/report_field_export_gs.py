import logging

from odoo import api, exceptions, fields, models
from odoo.fields import Command

from odoo.addons.base.models.res_partner import _lang_get, _tz_get
from odoo.addons.mystic_reports_utils_gs import GoogleSheetRenderer
from odoo.addons.mystic_reports_utils_gs.renderer.google_sheet_renderer import (
    GS_NOTIFICATION_NO_DATA,
    GS_NOTIFICATION_SUCCESS,
)

_logger = logging.getLogger(__name__)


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
        required=True,
        ondelete="cascade",
        delegate=True,
    )
    sub_field_ids = fields.Many2many(
        comodel_name="ir.model.fields",
        relation="mystic_report_field_export_gs_sub_field_rel",
        column1="line_id",
        column2="sub_field_id",
        string="Related Model Fields",
        help="Many2one only: export these fields from the related record, one "
        "column each. Empty exports the related record's display name.",
    )
    alias = fields.Char(
        help="Custom column header, replacing the field's label. To set "
        "it, keep at most one Related Model Field selected: one alias "
        "can't label every column of a multi-field expansion.",
    )
    # Read-only mirrors of the picked field's metadata; drive the view without
    # exposing the delegated (writable) ir.model.fields columns, which the web
    # client would try to write back onto base fields.
    field_ttype = fields.Selection(
        related="field_id.ttype", string="Field Type", readonly=True
    )
    field_relation = fields.Char(
        related="field_id.relation", string="Related Model", readonly=True
    )
    sub_field_count = fields.Integer(compute="_compute_sub_field_count", readonly=True)
    sequence = fields.Integer(default=10, index=True)
    export_tz = fields.Selection(
        selection=_tz_get,
        string="Timezone",
        help="Timezone for exported Datetime values. Empty means UTC.",
    )
    datetime_format = fields.Char(
        help="strftime format for exported Datetime values.",
    )

    @api.depends("sub_field_ids")
    def _compute_sub_field_count(self):
        for line in self:
            line.sub_field_count = len(line.sub_field_ids)

    @api.onchange("field_id")
    def _onchange_field_id(self):
        """Drop related-model fields when the line is no longer a Many2one."""
        for line in self:
            if line.field_id.ttype != "many2one":
                line.sub_field_ids = [Command.clear()]

    @api.onchange("sub_field_ids")
    def _onchange_sub_field_ids(self):
        """Clear a stale alias: the view makes it readonly once there's more
        than one sub-field, but that leaves any value set earlier in place."""
        for line in self:
            if len(line.sub_field_ids) > 1:
                line.alias = False


class ReportFieldExportGS(models.Model):
    _name = "mystic.report.field.export.gs"
    _inherit = ["mystic.domain.builder.mixin", "mystic.field.helper.mixin"]
    _description = "Field Export to Google Sheets Configuration"
    _order = "name"

    name = fields.Char(required=True, index=True)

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
        default=False,
        help="Reverse order to show oldest records first",
    )
    use_localized_values = fields.Boolean(
        help="Export translated values (e.g. selection labels, record names) "
        "in the selected language.",
    )
    export_lang = fields.Selection(
        selection=_lang_get,
        string="Language",
        default=lambda self: self.env.lang,
    )

    is_export_ready = fields.Boolean(compute="_compute_is_export_ready", store=False)
    report_period = fields.Char(compute="_compute_report_period", store=False)
    matching_record_count = fields.Integer(
        string="Matching Records",
        compute="_compute_matching_record_count",
        help="Number of records matching the selected model, period, date field, "
        "and domain.",
    )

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

    @api.depends(
        "period_type", "fixed_start_date", "custom_start_date", "custom_end_date"
    )
    def _compute_report_period(self):
        for record in self:
            if record.period_type == "fixed_start" and record.fixed_start_date:
                record.report_period = (
                    f"from {record.fixed_start_date.strftime('%d.%m.%y')}"
                )
            elif record.period_type == "custom" and record.custom_start_date:
                start_str = record.custom_start_date.strftime("%d.%m.%y")
                if record.custom_end_date:
                    end_str = record.custom_end_date.strftime("%d.%m.%y")
                    record.report_period = f"{start_str} - {end_str}"
                else:
                    record.report_period = f"from {start_str}"
            else:
                period_type_label = dict(self._fields["period_type"].selection).get(
                    record.period_type, "This Month"
                )
                record.report_period = period_type_label

    @api.depends(
        "model_id",
        "date_field_id",
        "period_type",
        "fixed_start_date",
        "custom_start_date",
        "custom_end_date",
        "domain",
    )
    def _compute_matching_record_count(self):
        for record in self:
            record.matching_record_count = record._get_matching_record_count()

    def _get_matching_record_count(self):
        self.ensure_one()
        model_name = self.model_id.model
        if not model_name or model_name not in self.env or not self.date_field_id:
            return 0

        try:
            return self.env[model_name].sudo().search_count(self._build_domain())
        except Exception:
            _logger.warning(
                "Unable to count matching records for export config %s",
                self.display_name,
                exc_info=True,
            )
            return 0

    def action_open_matching_records(self):
        self.ensure_one()
        model_name = self.model_id.model
        if not model_name or model_name not in self.env or not self.date_field_id:
            return {"type": "ir.actions.act_window_close"}

        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Matching Records: %s", self.model_id.name),
            "res_model": model_name,
            "view_mode": "list,form",
            "views": [(False, "list"), (False, "form")],
            "domain": self._build_domain(),
            "target": "current",
            "context": {"create": False},
        }

    @api.onchange("model_id")
    def _onchange_model_id(self):
        self._clear_domain_filter()
        for record in self:
            record.date_field_id = False
            record.field_line_ids = [Command.clear()]

    def _get_default_field_ids(self):
        """Get readable fields from selected model, excluding technical fields."""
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
                ("name", "not in", list(excluded_fields)),
            ]
        )
        return fields_to_select.ids

    @api.constrains("cron_interval")
    def _check_cron_interval(self):
        for record in self:
            if record.cron_enabled and record.cron_interval <= 0:
                raise exceptions.ValidationError(
                    self.env._(
                        "Export interval must be > 0 when scheduled export is enabled."
                    )
                )

    @api.constrains("date_field_id", "model_id")
    def _check_date_field(self):
        for record in self:
            if record.model_id and not record.date_field_id:
                raise exceptions.ValidationError(
                    self.env._(
                        "Please select a Date Field for filtering and ordering records."
                    )
                )

    def _get_record_data(self):
        """Fetch record data with selected fields."""
        self.ensure_one()
        domain = self._build_domain()

        ordered_fields = self.field_line_ids.sorted("sequence").mapped("field_id")
        field_names = [f.name for f in ordered_fields]
        if not field_names:
            return {}

        date_field = self.date_field_name or "create_date"
        order = f"{date_field} ASC" if self.show_oldest_first else f"{date_field} DESC"
        records = self.env[self.model_name].sudo().search(domain, order=order)
        return {r["id"]: r for r in records}

    def _get_export_columns(self):
        """Flatten field lines into export column specs.

        Each spec is ``{"header", "field", "path"}`` where ``path`` is the
        Many2one field name to hop through before reading ``field`` (``None``
        for a direct column). A Many2one line with several related-model
        fields selected expands to one column per sub-field. A line
        producing a single column (no sub-field, or exactly one) uses its
        ``alias`` as the header when set. A direct Datetime column also
        carries timezone/format ``options`` for ``_serialize_value``.
        """
        columns = []
        for line in self.field_line_ids.sorted("sequence"):
            field = line.field_id
            if field.ttype == "many2one" and len(line.sub_field_ids) > 1:
                for sub in line.sub_field_ids:
                    columns.append(
                        {
                            "header": f"{field.field_description} / "
                            f"{sub.field_description}",
                            "field": sub,
                            "path": field.name,
                        }
                    )
            elif field.ttype == "many2one" and line.sub_field_ids:
                sub = line.sub_field_ids
                columns.append(
                    {
                        "header": line.alias
                        or f"{field.field_description} / {sub.field_description}",
                        "field": sub,
                        "path": field.name,
                    }
                )
            else:
                column = {
                    "header": line.alias or field.field_description,
                    "field": field,
                    "path": None,
                }
                if field.ttype == "datetime" and (
                    line.export_tz or line.datetime_format
                ):
                    column["options"] = {
                        "tz": line.export_tz,
                        "datetime_format": line.datetime_format,
                    }
                columns.append(column)
        return columns

    def _prepare_export_data(self):
        """Prepare data for export to Google Sheets."""
        self.ensure_one()
        localized = self.use_localized_values and self.export_lang
        export = self.with_context(lang=self.export_lang) if localized else self
        records = export._get_record_data()
        if not records:
            return {}, {}

        columns = export._get_export_columns()
        if localized:
            for col in columns:
                if col["field"].ttype == "selection":
                    col["selection"] = export._get_selection_labels(col["field"])

        serialized_data = {}
        for record_id, record in records.items():
            row = []
            for col in columns:
                source = record[col["path"]] if col["path"] else record
                value = source[col["field"].name]
                if selection := col.get("selection"):
                    value = selection.get(value, value)
                row.append(
                    self._serialize_value(
                        value,
                        with_escape=True,
                        field_type=col["field"].ttype,
                        options=col.get("options"),
                    )
                )
            serialized_data[record_id] = row

        headers_dict = {col["header"]: i for i, col in enumerate(columns)}
        return serialized_data, headers_dict

    def _get_selection_labels(self, field):
        """Map selection keys of ``field`` (ir.model.fields) to labels in
        the context language."""
        model_field = self.env[field.model]._fields[field.name]
        return dict(model_field._description_selection(self.env))

    def get_spreadsheet_settings(self):
        """Get Google Sheets configuration."""
        self.ensure_one()
        if not self.document_id or not self.page_id:
            raise exceptions.ValidationError(
                self.env._("Google Sheets document and page must be configured.")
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
                self.env._("At least one field must be selected for export.")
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
        """Called by cron - retry/rate-limit handling is in GoogleAPI layer."""
        for record in self:
            if not record.cron_enabled:
                continue

            _logger.info("Starting export: %s", record.name)
            try:
                record.action_export_to_gs()
                _logger.info("Export completed: %s", record.name)
            except exceptions.UserError as e:
                # Non-retryable config errors (403, 404, timeout) - already logged in GoogleAPI
                _logger.error("Export failed (non-retryable): %s - %s", record.name, e)
                # Don't raise - cron retry won't help with config issues
            except Exception as e:
                # Unexpected errors or exhausted retries - let Odoo cron retry
                _logger.error(
                    "Export failed: %s - %s: %s", record.name, type(e).__name__, str(e)
                )
                raise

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
                            "name": self.env._("Field Export: %s", self.name),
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
                        "name": self.env._("Field Export: %s", self.name),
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
