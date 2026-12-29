def migrate(cr, version):
    # Parent managers only read user accounts.
    cr.execute("""
        UPDATE ir_model_access
        SET perm_write = FALSE,
            perm_create = FALSE,
            perm_unlink = FALSE
        WHERE name = 'name_res_users_back_office_admin'
    """)
    # Archived parents: archive their portal login and clear its children.
    cr.execute("""
        SELECT p.user_id FROM op_parent p
        JOIN res_users u ON u.id = p.user_id
        WHERE p.active = FALSE AND u.share = TRUE
    """)
    user_ids = tuple(row[0] for row in cr.fetchall())
    if user_ids:
        cr.execute(
            "UPDATE res_users SET active = FALSE WHERE id IN %s", (user_ids,))
        cr.execute(
            "DELETE FROM res_user_first_rel1 WHERE user_id IN %s", (user_ids,))
