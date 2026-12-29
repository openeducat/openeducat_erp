###############################################################################
#
#    OpenEduCat Inc
#    Copyright (C) 2009-TODAY OpenEduCat Inc(<https://www.openeducat.org>).
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU Lesser General Public License as
#    published by the Free Software Foundation, either version 3 of the
#    License, or (at your option) any later version.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU Lesser General Public License for more details.
#
#    You should have received a copy of the GNU Lesser General Public License
#    along with this program.  If not, see <http://www.gnu.org/licenses/>.
#
###############################################################################

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestStudentLogin(TransactionCase):
    """A student login is the student's own portal user. Internal users and
    logins of other students are linked by an administrator only."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        # A user that may edit students without being an administrator.
        editors = cls.env['res.groups'].create({'name': 'Student login editors'})
        cls._grant_student_edit(editors)
        cls.editor = new_test_user(
            cls.env, login='stu_login_editor',
            groups='base.group_user,base.group_partner_manager')
        cls.editor.groups_id = [(4, editors.id)]
        cls.staff = new_test_user(cls.env, login='stu_login_staff',
                                  groups='base.group_user')
        cls.portal = new_test_user(cls.env, login='stu_login_portal',
                                   groups='base.group_portal')
        cls.other_portal = new_test_user(cls.env, login='stu_login_portal2',
                                         groups='base.group_portal')
        cls.admin = cls.env.ref('base.user_admin')
        cls.student = cls._make_student('Alpha')
        cls.other_student = cls._make_student('Beta', cls.other_portal)

    @classmethod
    def _grant_student_edit(cls, group):
        cls.env['ir.model.access'].create({
            'name': 'student login editors',
            'model_id': cls.env.ref('openeducat_core.model_op_student').id,
            'group_id': group.id,
            'perm_read': True, 'perm_write': True, 'perm_create': True,
        })

    @classmethod
    def _make_student(cls, first_name, user=None):
        return cls.env['op.student'].create({
            'first_name': first_name, 'last_name': 'Login', 'name': '%s Login' % first_name, 'gender': 'm',
            'birth_date': '2010-01-01',
            'user_id': user.id if user else False,
        })

    def test_editor_cannot_link_internal_user(self):
        for user in (self.staff, self.admin):
            with self.assertRaises(ValidationError):
                self.student.with_user(self.editor).write({'user_id': user.id})

    def test_editor_cannot_link_other_student_login(self):
        with self.assertRaises(ValidationError):
            self.student.with_user(self.editor).write(
                {'user_id': self.other_portal.id})

    def test_editor_cannot_create_student_with_internal_user(self):
        with self.assertRaises(ValidationError):
            self.env['op.student'].with_user(self.editor).create({
                'first_name': 'Gamma', 'last_name': 'Login', 'name': 'Gamma Login', 'gender': 'm',
                'user_id': self.staff.id,
            })

    def test_editor_links_free_portal_user(self):
        self.student.with_user(self.editor).write({'user_id': self.portal.id})
        self.assertEqual(self.student.user_id, self.portal)
        # writing other fields keeps working
        self.student.with_user(self.editor).write({'middle_name': 'M'})
        self.other_student.with_user(self.editor).write({'middle_name': 'N'})

    def test_admin_can_link_internal_user(self):
        self.student.with_user(self.admin).write({'user_id': self.staff.id})
        self.assertEqual(self.student.user_id, self.staff)

    def test_create_student_user_makes_portal_login(self):
        student = self._make_student('Delta')
        student.email = 'stu.login.delta@example.com'
        student.with_user(self.admin).create_student_user()
        self.assertTrue(student.user_id)
        self.assertTrue(student.user_id.share)
