from odoo import fields, models

from ..tools.gs_api import GoogleAPI


class GSDocument(models.Model):
    _name = "mystic.gs.document"
    _rec_name = "spreadsheet_name"

    spreadsheet_id = fields.Char(
        string="Spreadsheet ID",
        required=True,
    )
    spreadsheet_name = fields.Char(string="Spreadsheet Name", readonly=True, index=True)
    spreadsheet_url = fields.Char(
        string="Spreadsheet URL",
        readonly=True,
    )

    page_ids = fields.One2many(
        comodel_name="mystic.gs.document.page",
        inverse_name="document_id",
        readonly=True,
    )

    _sql_constraints = [
        (
            "spreadsheet_id_uniq",
            "UNIQUE (spreadsheet_id)",
            "Spreadsheet ID must be unique.",
        ),
    ]

    # TODO: Make it as button, possibly run it on via cron every X hours/days
    # TODO: Call automatically on create/save
    def action_fetch_pages(self):
        for record in self:
            google_api = GoogleAPI(record.spreadsheet_id)
            sheet_info = google_api.get_sheet_info()
            record.spreadsheet_name = sheet_info["properties"]["title"]
            record.spreadsheet_url = sheet_info["spreadsheetUrl"]

            # TODO: search like `.with_context(active_test=False)` to search
            # also inactive pages
            existing_pages = record.page_ids
            pages_by_id = {p.page_id: p for p in existing_pages}

            gs_page_data = {
                page["properties"]["sheetId"]: {
                    "page_id": page["properties"]["sheetId"],
                    "page_name": page["properties"]["title"],
                }
                for page in sheet_info["sheets"]
            }

            # Deactivate pages that are not exists
            to_remove = existing_pages.filtered(
                # False positive for gs_page_data
                lambda r: r["page_id"]
                not in gs_page_data  # noqa: B023
            )
            to_remove.write({"active": False})

            for page_id, page_info in gs_page_data.items():
                if page := pages_by_id.get(page_id):
                    page.write(
                        {
                            "page_name": page_info["page_name"],
                        }
                    )
                else:
                    self.env["mystic.gs.document.page"].create(
                        {
                            "document_id": record.id,
                            "page_id": page_info["page_id"],
                            "page_name": page_info["page_name"],
                        }
                    )
