"""The dashboard takes in two addons it depended on: `mystic_reports_dataviz`
(the widget's configuration and computation, the group sets) and
`mystic_reports_design_system` (styles). The records they owned become the
dashboard's, and they go without being uninstalled: dataviz's uninstall
would drop the group sets' tables and the widget's columns. Their module rows
are deleted: left installed without code, a module is skipped with a warning
at every start, and still listed in Apps."""

from odoo.tools import SQL

MERGED = ("mystic_reports_dataviz", "mystic_reports_design_system")
INTO = "mystic_reports_dashboard"


def migrate(cr, version):
    into_id = _module_id(cr, INTO)
    for merged in MERGED:
        merged_id = _module_id(cr, merged)
        if not merged_id:
            continue
        _take_records(cr, merged, merged_id, into_id)
        cr.execute(
            "DELETE FROM ir_model_data WHERE model = 'ir.module.module' AND res_id = %s",
            [merged_id],
        )
        cr.execute("DELETE FROM ir_module_module WHERE id = %s", [merged_id])


def _module_id(cr, name):
    cr.execute("SELECT id FROM ir_module_module WHERE name = %s", [name])
    row = cr.fetchone()
    return row and row[0]


def _take_records(cr, merged, merged_id, into_id):
    # A record both addons reflect (a model one inherits in the other, a field
    # one extends) has an external id in each, by the same name and pointing
    # to that one record: the dashboard's is kept
    cr.execute(
        """
        DELETE FROM ir_model_data merged
        USING ir_model_data kept
        WHERE merged.module = %s AND kept.module = %s AND kept.name = merged.name
        """,
        [merged, INTO],
    )
    cr.execute("UPDATE ir_model_data SET module = %s WHERE module = %s", [INTO, merged])
    # Deleting the addon's module would delete these with it (a foreign key's
    # constraint, a many2many's table), and with them what an uninstall of
    # the dashboard drops
    for table in ("ir_model_constraint", "ir_model_relation"):
        cr.execute(
            SQL(
                """
                DELETE FROM %(table)s merged
                USING %(table)s kept
                WHERE merged.module = %(merged)s AND kept.module = %(into)s
                  AND kept.name = merged.name
                """,
                table=SQL.identifier(table),
                merged=merged_id,
                into=into_id,
            )
        )
        cr.execute(
            SQL(
                "UPDATE %(table)s SET module = %(into)s WHERE module = %(merged)s",
                table=SQL.identifier(table),
                merged=merged_id,
                into=into_id,
            )
        )
