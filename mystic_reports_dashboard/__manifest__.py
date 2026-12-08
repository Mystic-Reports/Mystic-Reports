{
    "name": "Mystic Reports Dashboard",
    "summary": "Data visualization dashboards for Mystic Reports",
    "category": "Mystic Reports",
    "version": "18.0.3.15.0",
    "depends": [
        "web",
        "mail",
        "mystic_reports_utils",
        "mystic_chrome_headless",
    ],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/mystic_dashboard_palette_data.xml",
        "views/mystic_dashboard_views.xml",
        "views/mystic_dashboard_widget_views.xml",
        "views/mystic_dashboard_multi_widget_views.xml",
        "views/mystic_dashboard_static_widget_views.xml",
        "views/mystic_period_views.xml",
        "views/mystic_filter_views.xml",
        "views/dataviz_group_set_views.xml",
        "views/mystic_dashboard_palette_views.xml",
        "views/res_config_settings_views.xml",
        "views/mystic_dashboard_menus.xml",
        "views/print_templates.xml",
    ],
    "assets": {
        "web.assets_backend": [
            # First: the styles after them use their variables (_variables.scss)
            "mystic_reports_dashboard/static/src/design_system/_variables.scss",
            "mystic_reports_dashboard/static/src/design_system/_tables.scss",
            "mystic_reports_dashboard/static/src/design_system/_components.scss",
            "mystic_reports_dashboard/static/src/add_to_dashboard/**/*.js",
            "mystic_reports_dashboard/static/src/add_to_dashboard/**/*.xml",
            "mystic_reports_dashboard/static/src/composables/**/*.js",
            "mystic_reports_dashboard/static/src/components/**/*.js",
            "mystic_reports_dashboard/static/src/components/**/*.xml",
            "mystic_reports_dashboard/static/src/components/**/*.scss",
            "mystic_reports_dashboard/static/src/utils/**/*.js",
            "mystic_reports_dashboard/static/src/widgets/**/*.js",
            "mystic_reports_dashboard/static/src/widgets/**/*.xml",
            "mystic_reports_dashboard/static/src/widgets/**/*.scss",
            "mystic_reports_dashboard/static/src/dashboard/**/*.js",
            "mystic_reports_dashboard/static/src/dashboard/**/*.xml",
            "mystic_reports_dashboard/static/src/dashboard/**/*.scss",
        ],
        # Dark color-scheme tokens. `web.assets_web_dark` is a core Community
        # bundle (web/__manifest__.py), served when the color_scheme=dark cookie
        # is set. Extending it here is a *soft* integration: no dependency on
        # web_dark_mode/Enterprise is required, and when neither is installed the
        # bundle is never served, leaving light mode untouched.
        "web.assets_web_dark": [
            "mystic_reports_dashboard/static/src/design_system/theme.dark.scss",
        ],
        # The print page mounts the dashboard without the web client
        "mystic_reports_dashboard.print_assets": [
            ("include", "web.assets_backend"),
            "mystic_reports_dashboard/static/src/print/**/*.js",
            "mystic_reports_dashboard/static/src/print/**/*.xml",
            "mystic_reports_dashboard/static/src/print/**/*.scss",
        ],
        "web.assets_tests": [
            "mystic_reports_dashboard/static/tests/tours/**/*.esm.js",
        ],
        # Hoot specs, run by tests/test_js.py
        "web.assets_unit_tests": [
            "mystic_reports_dashboard/static/tests/**/*.test.js",
        ],
    },
    "license": "OPL-1",
}
