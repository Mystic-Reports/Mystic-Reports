"""Managers become administrators.

Until now a manager edited every dashboard. The new administrator group is
what that was, so every manager joins it: nothing changes until an
administrator demotes someone to a manager, who then edits only their own
dashboards and those they are named an editor of.
"""


def migrate(cr, version):
    cr.execute("""
        INSERT INTO res_groups_users_rel (gid, uid)
        SELECT admin.res_id, rel.uid
        FROM res_groups_users_rel rel
        JOIN ir_model_data manager
          ON manager.module = 'mystic_reports_dashboard'
         AND manager.name = 'group_mystic_dashboard_manager'
         AND manager.res_id = rel.gid
        JOIN ir_model_data admin
          ON admin.module = 'mystic_reports_dashboard'
         AND admin.name = 'group_mystic_dashboard_admin'
        ON CONFLICT DO NOTHING
        """)
