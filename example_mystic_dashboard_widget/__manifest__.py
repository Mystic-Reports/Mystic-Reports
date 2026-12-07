{
    "name": "Example: a Mystic dashboard widget",
    "summary": "A counter widget, as an example of a kind of widget added "
    "to Mystic dashboards by another addon",
    "category": "Mystic Reports",
    "version": "18.0.1.0.1",
    "author": "Mystic Reports",
    "depends": ["mystic_reports_dashboard"],
    "data": [
        "security/ir.model.access.csv",
        "views/counter_widget_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "example_mystic_dashboard_widget/static/src/**/*",
        ],
        "web.assets_tests": [
            "example_mystic_dashboard_widget/static/tests/tours/**/*.esm.js",
        ],
    },
    "license": "OPL-1",
}
