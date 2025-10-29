{
    'name': "Mystic Layout Dashboard",
    'version': '18.0.0.0.1',
    'category': 'Hidden',
    'summary': 'Mystic Layout Dashboard',
    'description': 'Mystic Layout Dashboard',
    'author': 'Mystic Reports',
    'depends': ['mystic_layout'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',

        'views/mystic_dashboard_views.xml',
        'views/mystic_dashboard_menus.xml',
    ],
    "assets": {
        "web.assets_backend": [
            "mystic_layout_dashboard/static/src/dashboard/*.*",
        ]
    },
    "demo": [],
    "installable": True,
    "auto_install": False,
    "license": "LGPL-3",
}
