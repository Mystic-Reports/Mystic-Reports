{
    "name": "Mystic Reports Dashboard",
    "summary": "Data visualization dashboards for Mystic Reports",
    "category": "Mystic Reports",
    "version": "18.0.2.1.1",
    "depends": [
        "web",
        "mystic_reports_utils",
        "mystic_reports_design_system",
        "mystic_reports_dataviz",
    ],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "views/mystic_dashboard_views.xml",
        "views/mystic_dashboard_widget_views.xml",
        "views/mystic_dashboard_menus.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "mystic_reports_dashboard/static/src/fullscreen_wrapper/**/*.js",
            "mystic_reports_dashboard/static/src/fullscreen_wrapper/**/*.xml",
            "mystic_reports_dashboard/static/src/fullscreen_wrapper/**/*.scss",
            "mystic_reports_dashboard/static/src/widgets/**/*.js",
            "mystic_reports_dashboard/static/src/widgets/**/*.xml",
            "mystic_reports_dashboard/static/src/dashboard/**/*.js",
            "mystic_reports_dashboard/static/src/dashboard/**/*.xml",
            "mystic_reports_dashboard/static/src/dashboard/**/*.scss",
        ],
    },
    "installable": True,
    "application": False,
    "license": "OPL-1",
}
