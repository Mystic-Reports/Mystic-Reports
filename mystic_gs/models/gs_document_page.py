from odoo import api, fields, models


class GSDocumentPage(models.Model):
    _name = "mystic.gs.document.page"
    _rec_names_search = ["page_name", "document_id.spreadsheet_name"]

    document_id = fields.Many2one(
        comodel_name="mystic.gs.document", required=True, index=True, ondelete="cascade"
    )
    page_id = fields.Integer(
        string="Spreadsheet Page ID",
    )
    page_name = fields.Char(
        string="Spreadsheet Page Name",
    )
    document_name = fields.Char(
        string="Spreadsheet Name", related="document_id.spreadsheet_name", readonly=True
    )

    active = fields.Boolean(default=True, index=True)

    _sql_constraints = [
        (
            "document_page_id_uniq",
            "UNIQUE (document_id, page_id)",
            "Spreadsheet Page ID must be unique.",
        ),
    ]

    @api.depends("document_id.spreadsheet_name", "page_name")
    def _compute_display_name(self):
        for record in self:
            record.display_name = (
                f"{record.document_id.spreadsheet_name} :: {record.page_name}"
            )
