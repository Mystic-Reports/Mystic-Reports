# flake8: noqa: E501
{
    "name": "Mystic Reports GS Integration",
    "summary": "Mystic Reports GS Integration",
    "category": "Mystic Reports",
    "version": "18.0.0.0.3",
    # any module necessary for this one to work correctly
    "depends": [
        "base",
        "web",
    ],
    # always loaded
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "views/res_config_settings.xml",
        "views/gs_document.xml",
        "views/gs_document_page.xml",
    ],
    "demo": [],
    "assets": {},
    "images": [],
    "installable": True,
    "application": True,
    "license": "OPL-1",
}
