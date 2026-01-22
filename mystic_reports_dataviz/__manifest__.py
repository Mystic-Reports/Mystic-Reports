{
    "name": "Mystic Reports Data Visualization",
    "summary": "Reusable data visualization components (charts, tables, widgets)",
    "category": "Mystic Reports/Utils",
    "version": "18.0.1.0.22",
    "author": "Mystic Reports",
    "depends": [
        "web",
        "mystic_reports_utils",
        "mystic_reports_design_system",
    ],
    "data": [
        "security/ir.model.access.csv",
    ],
    "assets": {
        "web.assets_backend": [
            "mystic_reports_dataviz/static/lib/tabulator/tabulator.min.js",
            "mystic_reports_dataviz/static/lib/tabulator/tabulator_bootstrap5.min.css",
            "mystic_reports_dataviz/static/src/components/**/*.js",
            "mystic_reports_dataviz/static/src/components/**/*.xml",
            "mystic_reports_dataviz/static/src/components/**/*.scss",
        ],
    },
    "installable": True,
    "application": False,
    "license": "OPL-1",
}
