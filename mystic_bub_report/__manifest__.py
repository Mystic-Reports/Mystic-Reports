{
    "name": "Mystic BUB Report",
    "version": "18.0.1.0.0",
    "category": "Reporting",
    "summary": "BUB report dashboard generator with L2 unit filtering",
    "depends": [
        "mystic_reports_dashboard",
        "flights_analysis",
        "flights_analysis_report",
    ],
    "data": [
        "security/ir.model.access.csv",
        "views/bub_report_wizard.xml",
        "views/menu.xml",
    ],
    "license": "LGPL-3",
    "installable": True,
    "application": False,
}
