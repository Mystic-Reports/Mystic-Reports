# flake8: noqa: E501
{
    "name": "Mystic Reports - Google Sheets Field Export",
    "summary": "Configurable field export to Google Sheets with scheduling",
    "category": "Mystic Reports",
    "version": "18.0.0.1.0",
    "depends": [
        "base_field_m2m_view",
        "mystic_gs",
        "mystic_reports_utils",
        "mystic_reports_utils_gs",
    ],
    "data": [
        "security/ir.model.access.csv",
        "views/report_field_export_gs.xml",
    ],
    "demo": [],
    "assets": {},
    "images": [],
    "installable": True,
    "application": False,
    "license": "OPL-1",
}
