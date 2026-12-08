"""The dashboard defines what `mystic_reports_dataviz` did: the widget's
configuration and computation, the group sets. The records that addon owned
become the dashboard's, and the addon goes without being uninstalled: its
uninstall would drop the group sets' tables and the widget's columns."""

from odoo.tools import SQL

MERGED = "mystic_reports_dataviz"
INTO = "mystic_reports_dashboard"


def migrate(cr, version):
    cr.execute("SELECT id FROM ir_module_module WHERE name = %s", [MERGED])
    row = cr.fetchone()
    if not row:
        return
    merged_id = row[0]
    cr.execute("SELECT id FROM ir_module_module WHERE name = %s", [INTO])
    into_id = cr.fetchone()[0]

    # A field defined in one and extended in the other has an external id in
    # each, by the same name: the dashboard's is kept
    cr.execute(
        """
        DELETE FROM ir_model_data merged
        USING ir_model_data kept
        WHERE merged.module = %s AND kept.module = %s AND kept.name = merged.name
        """,
        [MERGED, INTO],
    )
    cr.execute("UPDATE ir_model_data SET module = %s WHERE module = %s", [INTO, MERGED])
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

    cr.execute(
        "DELETE FROM ir_model_data WHERE model = 'ir.module.module' AND res_id = %s",
        [merged_id],
    )
    cr.execute("DELETE FROM ir_module_module WHERE id = %s", [merged_id])
