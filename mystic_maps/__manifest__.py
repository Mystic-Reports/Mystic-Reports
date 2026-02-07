{
    "name": "Mystic Maps",
    "summary": "Map configuration sandbox with layer picker, clustering, and heatmaps",
    "version": "18.0.1.0.0",
    "category": "GeoBI",
    "author": "Mystic Reports",
    "license": "LGPL-3",
    "depends": [
        "base_geoengine",
    ],
    "external_dependencies": {
        "python": [],
    },
    "data": [
        "security/ir.model.access.csv",
        "data/mystic.map.sidc.catalog.csv",
        "wizard/populate_icon_mappings.xml",
        "views/map_sandbox_actions.xml",
        "views/map_config_views.xml",
        "views/sidc_catalog_views.xml",
        "views/map_sandbox_menus.xml",
        "data/default_layers.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "mystic_maps/static/lib/milsymbol/milsymbol.js",
            "mystic_maps/static/src/css/*.scss",
            "mystic_maps/static/src/js/**/*.esm.js",
            "mystic_maps/static/src/js/**/*.xml",
        ],
    },
    "installable": True,
    "application": False,
}
