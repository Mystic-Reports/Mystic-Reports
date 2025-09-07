{
    'name': "Mystic Reports",
    'version': '18.0.0.1',
    'category': 'Hidden',
    'summary': 'Mystic Reports',
    'description': 'Mystic Reports',
    'author': 'Mystic Reports',
    'depends': ['web', 'base'],
    'data': [
        'security/ir.model.access.csv',
        'views/report_type_layout.xml',
        'views/report_action.xml',

    ],
    'assets': {
        'web.assets_backend': [
            'mystic_reports/static/src/components/**/*.*',
            'mystic_reports/static/src/js/*.js',
            'mystic_reports/static/src/scss/*.scss',
            'mystic_reports/static/src/xml/*.xml',
        ]
    },
    'demo': [],
    'installable': True,
    'auto_install': False,
    'license': 'LGPL-3',
}
