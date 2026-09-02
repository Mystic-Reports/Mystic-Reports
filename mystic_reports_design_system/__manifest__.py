{
    "name": "Mystic Reports Design System",
    "summary": "Document-focused design system with reusable styles, variables, and components",
    "category": "Mystic Reports/Utils",
    "version": "19.0.1.1.0",
    "author": "Mystic Reports",
    "depends": [
        "web",
    ],
    "assets": {
        "web.assets_backend": [
            "mystic_reports_design_system/static/src/scss/_variables.scss",
            "mystic_reports_design_system/static/src/scss/_tables.scss",
            "mystic_reports_design_system/static/src/scss/_components.scss",
            "mystic_reports_design_system/static/src/scss/bootstrap.scss",
        ],
        # Dark color-scheme tokens. `web.assets_web_dark` is a core Community
        # bundle (web/__manifest__.py), served when the color_scheme=dark cookie
        # is set. Extending it here is a *soft* integration: no dependency on
        # web_dark_mode/Enterprise is required, and when neither is installed the
        # bundle is never served, leaving light mode untouched.
        "web.assets_web_dark": [
            "mystic_reports_design_system/static/src/scss/theme.dark.scss",
        ],
    },
    "license": "OPL-1",
}
