{
    "name": "Mystic Reports Dashboard",
    "summary": "Data visualization dashboards for Mystic Reports",
    "category": "Mystic Reports",
    "version": "18.0.1.0.8",
    "depends": [
        "mystic_layout",
    ],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "views/mystic_dashboard_views.xml",
        "views/mystic_dashboard_menus.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "mystic_reports_dashboard/static/src/dashboard/**/*.js",
            "mystic_reports_dashboard/static/src/dashboard/**/*.xml",
        ],
    },
    "installable": True,
    "application": False,
    "license": "OPL-1",
}
