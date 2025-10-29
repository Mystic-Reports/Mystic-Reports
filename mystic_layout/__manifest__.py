{
    'name': "Mystic Layout",
    'version': '18.0.0.0.1',
    'category': 'Hidden',
    'summary': 'Mystic Layout',
    'description': 'Mystic Layout',
    'author': 'Mystic Reports',
    'depends': [
        'web',
        'mystic_reports_utils',
        'mystic_mixins'
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/mystic_layout_widget_views.xml',
        'views/mystic_layout.xml'

    ],
    "assets": {
        "web.assets_backend": [
            "mystic_layout/static/src/components/**/*.*",
            "mystic_layout/static/src/js/*.js",
            "mystic_layout/static/src/scss/*.scss",
            "mystic_layout/static/src/xml/*.xml",
        ]
    },
    "demo": [],
    "installable": True,
    "auto_install": False,
    "license": "LGPL-3",
}
