{
    "name": "Mystic Reports",
    "version": "19.0.0.1.1",
    "category": "Hidden",
    "summary": "Mystic Reports",
    "author": "Mystic Reports",
    "depends": ["web", "base"],
    "data": [
        "security/ir.model.access.csv",
        "views/report_type_layout.xml",
        "views/report_action.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "mystic_reports/static/src/components/**/*.*",
            "mystic_reports/static/src/js/*.js",
            "mystic_reports/static/src/scss/*.scss",
            "mystic_reports/static/src/xml/*.xml",
        ]
    },
    "license": "LGPL-3",
}
