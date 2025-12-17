{
    "name": "Mystic Reports - Locale Fixes",
    "version": "2.0.0",
    "category": "Reporting",
    "summary": "Ukrainian grammatical case fix for read_group month formatting",
    "description": """
        Fixes Ukrainian/Slavic grammatical case in read_group date:month grouping.

        Replaces genitive (MMMM) with nominative (LLLL) for standalone months.
        Only affects read_group() with date:month granularity.
    """,
    "author": "Mystic Reports",
    "depends": [],
    "installable": True,
    "auto_install": False,
    "license": "LGPL-3",
}
