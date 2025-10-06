import logging
import socket

import google_auth_httplib2
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build, build_http
from googleapiclient.errors import HttpError

from odoo import _, exceptions
from odoo.tools import config


def build_http_with_timout(timeout=None):
    default_timout = socket.getdefaulttimeout()
    socket.setdefaulttimeout(timeout)
    http = build_http()
    socket.setdefaulttimeout(default_timout)
    return http


class GoogleAPI:
    SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

    # TODO: add support for service account passed as an argument
    # get as self.env["ir.config_parameter"].get_param("mystic_gs.service_account_json")
    def __init__(self, spreadsheet_id, service_account=None, timeout=60):
        if service_account is None:
            service_account = config.get("google_account_json_file")

        if not service_account:
            raise exceptions.UserError(
                _(
                    "`google_account_json_file` config or `mystic_gs.service_account_json` "
                    "parameter is not specified."
                )
            )
        creds = Credentials.from_service_account_file(
            service_account, scopes=self.SCOPES
        )

        http = google_auth_httplib2.AuthorizedHttp(
            creds, http=build_http_with_timout(timeout)
        )

        self.workbook = build(
            "sheets",
            "v4",
            http=http,
        )
        self.sheet = self.workbook.spreadsheets()
        self.spreadsheet_id = spreadsheet_id

    def _execute_get(self, method):
        try:
            return method()
        except HttpError as error:
            if error.status_code == 403:
                raise exceptions.UserError(
                    _(
                        "Please provide an access to the Google Sheet Document "
                        "for service user\n\n"
                    )
                ) from None
            elif error.status_code == 404:
                raise exceptions.UserError(
                    _("Was not able to locate Google Sheet Document:\n\n%s")
                    % self.spreadsheet_id
                ) from None
            raise error

    def get_sheet_data(self, data_range=None):
        return self._execute_get(
            self.sheet.values()
            .get(spreadsheetId=self.spreadsheet_id, range=data_range)
            .execute
        )

    def get_sheet_info(self):
        return self._execute_get(
            self.sheet.get(spreadsheetId=self.spreadsheet_id).execute
        )

    def values_batch_update(
        self, body=None, page_name=None, column="A", row=1, values=None
    ):
        if body is None:
            page_range = f"{page_name}!{column}{row}"
            body = {
                "valueInputOption": "USER_ENTERED",
                "data": [{"range": page_range, "values": values}],
            }
        return (
            self.sheet.values()
            .batchUpdate(spreadsheetId=self.spreadsheet_id, body=body)
            .execute()
        )

    def set_color(
        self, page_id, color, start_col, start_row=0, end_col=None, end_row=None
    ):
        end_col = end_col or start_col + 1
        requests = [
            {
                "repeatCell": {
                    "range": {
                        "sheetId": page_id,
                        "startColumnIndex": start_col,
                        "endColumnIndex": end_col,
                        "startRowIndex": start_row,
                        "endRowIndex": end_row,
                    },
                    "cell": {
                        "userEnteredFormat": {"textFormat": {"foregroundColor": color}}
                    },
                    "fields": "userEnteredFormat.textFormat.foregroundColor",
                }
            }
        ]

        self.batch_update(requests=requests)

    def batch_update(self, body=None, requests=None):
        if body is None:
            body = {"requests": requests}
        return self.sheet.batchUpdate(
            spreadsheetId=self.spreadsheet_id, body=body
        ).execute()

    @staticmethod
    def alternating_colors(page_id):
        return [
            {
                "addBanding": {
                    "bandedRange": {
                        "range": {
                            "sheetId": page_id,
                        },
                        "rowProperties": {
                            "headerColor": {
                                "red": 0.357,
                                "green": 0.584,
                                "blue": 0.976,
                            },
                            "firstBandColor": {"red": 1.0, "green": 1.0, "blue": 1.0},
                            "secondBandColor": {
                                "red": 0.91,
                                "green": 0.941,
                                "blue": 0.996,
                            },
                        },
                    }
                },
            },
            # First row BOLD
            {
                "repeatCell": {
                    "range": {"sheetId": page_id, "startRowIndex": 0, "endRowIndex": 1},
                    "cell": {"userEnteredFormat": {"textFormat": {"bold": True}}},
                    "fields": "userEnteredFormat.textFormat.bold",
                }
            },
            # All lines should have height 21px
            {
                "updateDimensionProperties": {
                    "range": {
                        "sheetId": page_id,
                        "dimension": "ROWS",
                    },
                    "properties": {"pixelSize": 21},
                    "fields": "pixelSize",
                }
            },
        ]

    def reset_page(self, sheet_id):

        banded_range = []

        for sheet in self.get_sheet_info()["sheets"]:
            if str(sheet["properties"]["sheetId"]) == str(sheet_id):
                for banding_range in sheet.get("bandedRanges", []):
                    banded_range.append(banding_range["bandedRangeId"])

        batch_update_request = {
            "requests": [
                {
                    "updateCells": {
                        "range": {"sheetId": sheet_id},
                        "fields": "userEnteredValue,userEnteredFormat",
                    }
                },
                {"unmergeCells": {"range": {"sheetId": sheet_id}}},
                *[{"deleteBanding": {"bandedRangeId": i}} for i in banded_range],
            ]
        }

        self.sheet.batchUpdate(
            spreadsheetId=self.spreadsheet_id, body=batch_update_request
        ).execute()


def send_to_google(
    google_sheet_param_name, alternating_colors=True, last_uuid_gray=True
):
    def decorator(f):
        def handler(self, *a, **kw):
            def get_safe_int(name, default):
                try:
                    value = int(
                        self.env["ir.config_parameter"].get_param(name, default)
                    )
                except (ValueError, TypeError):
                    value = default
                return value

            spreadsheet_page_id = self.env["ir.config_parameter"].get_param(
                google_sheet_param_name
            )

            if not spreadsheet_page_id:
                logging.warning("No spreadsheet specified for %s", f)
                return

            data = f(self, *a, **kw)

            page = self.env["mystic.gs.document.page"].browse(int(spreadsheet_page_id))
            batch_size = get_safe_int("mystic_gs.gs_batch_size", 10000)
            timeout = get_safe_int("mystic_gs.gs_timeout", 60)

            google_api = GoogleAPI(page.document_id.spreadsheet_id, timeout)
            google_api.reset_page(page.page_id)
            for i in range(0, len(data), batch_size):
                google_api.values_batch_update(
                    page_name=page.page_name, values=data[i : i + batch_size], row=i + 1
                )
            if alternating_colors:
                google_api.batch_update(
                    requests=google_api.alternating_colors(page.page_id)
                )

            if last_uuid_gray:
                google_api.set_color(
                    page.page_id,
                    {"red": 0.6, "green": 0.6, "blue": 0.6},
                    len(data[0]) - 1,
                )

        return handler

    return decorator
