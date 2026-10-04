"""Every manager joins the new administrator group, which holds the rights a
manager had: nothing changes until an administrator demotes someone."""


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
