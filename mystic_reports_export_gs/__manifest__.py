# flake8: noqa: E501
{
    "name": "Mystic Reports - Google Sheets Field Export",
    "summary": "Configurable field export to Google Sheets with scheduling",
    "category": "Mystic Reports",
    "version": "18.0.0.1.22",
    "depends": [
        "mystic_gs",
        "mystic_reports_utils",
        "mystic_reports_utils_gs",
    ],
    "data": [
        "security/ir.model.access.csv",
        "views/report_field_export_gs.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "mystic_reports_export_gs/static/src/scss/report_field_export_gs.scss",
        ],
    },
    "license": "OPL-1",
}
