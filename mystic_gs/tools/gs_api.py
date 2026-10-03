import logging
import random
import socket
import time

import google_auth_httplib2
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build, build_http
from googleapiclient.errors import HttpError

from odoo import _lt, exceptions
from odoo.tools import config

from .gs_logger import get_gs_logger

_logger = get_gs_logger()


def build_http_with_timout(timeout=None):
    default_timout = socket.getdefaulttimeout()
    socket.setdefaulttimeout(timeout)
    http = build_http()
    socket.setdefaulttimeout(default_timout)
    return http


class GoogleAPI:
    SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

    def __init__(self, spreadsheet_id, timeout=60):
        if not (service_account := config.get("google_account_json_file")):
            raise exceptions.UserError(
                _lt(  # pylint: disable=prefer-env-translation
                    "`google_account_json_file` setting is not specified in the configuration."
                )
            )
        creds = Credentials.from_service_account_file(
            service_account, scopes=self.SCOPES
        )

        if delegated_user := config.get("google_account_delegated_user"):
            creds = creds.with_subject(delegated_user)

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
        _logger.info("Created GoogleAPI for: %s", spreadsheet_id)

    def _handle_http_error(self, error, operation="operation"):
        """Categorize HTTP errors: raise UserError for non-retryable, re-raise retryable."""
        code = error.status_code
        if code == 403:
            raise exceptions.UserError(
                _lt(  # pylint: disable=prefer-env-translation
                    "Access denied to Google Sheet %s - check service account permissions"
                )
                % self.spreadsheet_id
            )
        elif code == 404:
            raise exceptions.UserError(
                # pylint: disable=prefer-env-translation
                _lt("Google Sheet not found: %s")
                % self.spreadsheet_id
            )
        elif code in (500, 503):
            _logger.warning("Google API server error %s during %s", code, operation)
            raise  # Retryable
        elif code == 429:
            _logger.warning("Rate limit exceeded during %s", operation)
            raise  # Retryable
        else:
            _logger.error("HTTP %s during %s: %s", code, operation, error)
            raise

    def _execute_request(self, method, operation="write"):
        """Execute write with retry logic for rate limits and transient errors."""
        _logger.info(method)
        max_retries = 3
        for attempt in range(max_retries):
            try:
                return method()
            except HttpError as error:
                code = error.status_code

                # Rate limit: wait and retry once
                if code == 429 and attempt < max_retries - 1:
                    wait = 65 + random.randint(0, 5000) / 1000.0  # 60s quota window
                    _logger.warning(
                        "Rate limit hit (60 req/min quota), waiting %.1fs before retry %d/%d",
                        wait,
                        attempt + 2,
                        max_retries,
                    )
                    time.sleep(wait)
                    continue

                # Server errors: exponential backoff
                if code in (500, 503) and attempt < max_retries - 1:
                    wait = 2**attempt + random.random()
                    _logger.warning(
                        "Server error %s, retrying in %.1fs (attempt %d/%d)",
                        code,
                        wait,
                        attempt + 2,
                        max_retries,
                    )
                    time.sleep(wait)
                    continue

                # Non-retryable or exhausted retries
                self._handle_http_error(error, operation)

            except TimeoutError:
                if attempt < max_retries - 1:
                    _logger.warning(
                        "Timeout during %s, retrying (attempt %d/%d)",
                        operation,
                        attempt + 2,
                        max_retries,
                    )
                    continue
                _logger.error(
                    "Timeout during %s after %d attempts", operation, max_retries
                )

    def get_sheet_data(self, data_range=None, sheet_name=None):
        if sheet_name:
            range_param = f"{sheet_name}!{data_range}" if data_range else sheet_name
        else:
            range_param = data_range
        return self._execute_request(
            self.sheet.values()
            .get(spreadsheetId=self.spreadsheet_id, range=range_param)
            .execute,
            operation="read",
        )

    def get_sheet_grid_data(self, data_range=None, sheet_name=None):
        if sheet_name:
            range_param = f"{sheet_name}!{data_range}" if data_range else sheet_name
        else:
            range_param = data_range
        return self._execute_request(
            self.sheet.get(
                spreadsheetId=self.spreadsheet_id,
                ranges=[range_param] if range_param else None,
                includeGridData=True,
            ).execute,
            operation="read_grid_data",
        )

    def get_sheet_info(self):
        return self._execute_request(
            self.sheet.get(spreadsheetId=self.spreadsheet_id).execute, operation="read"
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
        self._execute_request(
            lambda: self.sheet.values()
            .batchUpdate(spreadsheetId=self.spreadsheet_id, body=body)
            .execute(),
            operation="values_batch_update",
        )
        return True

    def values_batch_update_with_chunking(self, page_name, values, batch_size=10000):
        """Update values with automatic chunking for large datasets.

        Splits into chunks, sends separately with correct row offsets.
        API limit ~100k cells; 10k rows * 10 cols typical safe batch.

        Fail-fast: First chunk failure stops processing (prevents partial inconsistent data).
        Transient errors (rate limits, server errors) auto-retry via _execute_request().
        """
        if not values:
            return True

        if len(values) <= batch_size:
            return self.values_batch_update(page_name=page_name, values=values)

        _logger.info("Chunking %d rows into batches of %d", len(values), batch_size)
        for i in range(0, len(values), batch_size):
            chunk = values[i : i + batch_size]
            self.values_batch_update(page_name=page_name, values=chunk, row=i + 1)
        return True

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
        return self._execute_request(
            lambda: self.sheet.batchUpdate(
                spreadsheetId=self.spreadsheet_id, body=body
            ).execute(),
            operation="batch_update",
        )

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

        return self._execute_request(
            lambda: self.sheet.batchUpdate(
                spreadsheetId=self.spreadsheet_id, body=batch_update_request
            ).execute(),
            operation="reset_page",
        )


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
            google_api.values_batch_update_with_chunking(
                page_name=page.page_name, values=data, batch_size=batch_size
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
