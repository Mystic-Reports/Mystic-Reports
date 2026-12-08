"""The dashboard takes in two addons it depended on, which go without being
uninstalled.

`mystic_reports_dataviz` defined the widget's configuration and computation,
and the group sets: the records it owned become the dashboard's. Its
uninstall would drop the group sets' tables and the widget's columns.

`mystic_reports_design_system` had styles only: nothing but its module's
record to remove."""

from odoo.tools import SQL

DATAVIZ = "mystic_reports_dataviz"
DESIGN_SYSTEM = "mystic_reports_design_system"
INTO = "mystic_reports_dashboard"


def migrate(cr, version):
    dataviz_id = _module_id(cr, DATAVIZ)
    if dataviz_id:
        _take_records(cr, DATAVIZ, dataviz_id, _module_id(cr, INTO))
        _drop_module(cr, dataviz_id)
    design_system_id = _module_id(cr, DESIGN_SYSTEM)
    if design_system_id:
        _drop_module(cr, design_system_id)


def _module_id(cr, name):
    cr.execute("SELECT id FROM ir_module_module WHERE name = %s", [name])
    row = cr.fetchone()
    return row and row[0]


def _take_records(cr, merged, merged_id, into_id):
    # A field defined in one and extended in the other has an external id in
    # each, by the same name: the dashboard's is kept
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


def _drop_module(cr, module_id):
    cr.execute(
        "DELETE FROM ir_model_data WHERE model = 'ir.module.module' AND res_id = %s",
        [module_id],
    )
    cr.execute("DELETE FROM ir_module_module WHERE id = %s", [module_id])
