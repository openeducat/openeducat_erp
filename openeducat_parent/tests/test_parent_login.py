"""A parent record can only take and archive the parent's own portal login."""

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestParentLogin(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(
            cls.env, login='parent_login_mgr',
            groups='base.group_user,openeducat_core.group_op_faculty,'
                   'openeducat_parent.group_op_parent_manager')
        cls.staff = new_test_user(cls.env, login='parent_login_staff',
                                  groups='base.group_user')
        cls.portal = new_test_user(cls.env, login='parent_login_portal',
                                   groups='base.group_portal')
        cls.student_user = new_test_user(cls.env, login='parent_login_student',
                                         groups='base.group_portal')
        cls.student = cls.env['op.student'].create({
            'first_name': 'Login', 'last_name': 'Student', 'gender': 'm',
            'birth_date': '2010-01-01', 'user_id': cls.student_user.id,
        })
        relation = cls.env['op.parent.relationship'].create({'name': 'Login test'})
        cls.parent = cls.env['op.parent'].create({
            'name': cls.env['res.partner'].create({'name': 'Login Parent'}).id,
            'relationship_id': relation.id,
            'student_ids': [(6, 0, cls.student.ids)],
        })
        cls.admin = cls.env.ref('base.user_admin')

    def _as_manager(self):
        return self.parent.with_user(self.manager)

    def test_manager_cannot_link_staff_or_admin(self):
        for user in (self.staff, self.admin):
            with self.assertRaises(ValidationError):
                self._as_manager().write({'user_id': user.id})

    def test_manager_cannot_link_student_login(self):
        with self.assertRaises(ValidationError):
            self._as_manager().write({'user_id': self.student_user.id})

    def test_manager_links_portal_login_and_archive_cascades(self):
        self._as_manager().write({'user_id': self.portal.id})
        self._as_manager().write({'active': False})
        self.assertFalse(self.portal.with_context(active_test=False).active)
        self._as_manager().write({'active': True})
        self.assertTrue(self.portal.active)

    def test_archive_never_touches_staff_login(self):
        # an administrator may link a staff login; archiving the parent
        # must still leave that account alone
        self.parent.write({'user_id': self.staff.id})
        self.parent.with_user(self.manager).write({'active': False})
        self.assertTrue(self.staff.active)
        self.assertTrue(self.admin.active)
