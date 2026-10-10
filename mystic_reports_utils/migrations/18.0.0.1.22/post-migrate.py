"""Stored domains are evaluated without the user record, which let an
expression call any method as superuser: ``user.id`` becomes ``uid``. A
domain still naming ``user`` selects nothing until rewritten; it is logged."""

import logging

from psycopg2 import sql

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    # Every model built on the mixin, at any depth
    cr.execute("""
        WITH RECURSIVE heirs(id) AS (
            SELECT id FROM ir_model WHERE model = 'mystic.domain.builder.mixin'
            UNION
            SELECT i.model_id FROM ir_model_inherit i JOIN heirs ON i.parent_id = heirs.id
        )
        SELECT m.model FROM ir_model m JOIN heirs ON heirs.id = m.id
    """)
    for (model,) in cr.fetchall():
        table = model.replace(".", "_")
        cr.execute(
            """
            SELECT 1 FROM information_schema.columns
            WHERE table_name = %s AND column_name = 'domain'
            """,
            (table,),
        )
        if not cr.fetchone():
            continue  # abstract
        cr.execute(
            sql.SQL(
                r"""
                UPDATE {table}
                SET domain = regexp_replace(domain, '\muser\.id\M', 'uid', 'g')
                WHERE domain ~ '\muser\.id\M'
                """
            ).format(table=sql.Identifier(table))
        )
        cr.execute(
            sql.SQL(r"SELECT id FROM {table} WHERE domain ~ '\muser\M'").format(
                table=sql.Identifier(table)
            )
        )
        left = [row[0] for row in cr.fetchall()]
        if left:
            _logger.warning(
                "%s %s: the domain names user, which is not available any "
                "more; it selects nothing until rewritten with uid",
                model,
                left,
            )
