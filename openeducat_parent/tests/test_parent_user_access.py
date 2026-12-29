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

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestParentUserAccess(TransactionCase):
    """Parent managers only read user accounts; the parent record keeps the
    parent's login in step, and an archived parent's login is archived."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.manager = new_test_user(
            cls.env, login='puser_mgr',
            groups='base.group_user,openeducat_core.group_op_faculty,'
                   'openeducat_parent.group_op_parent_manager')
        cls.portal = new_test_user(cls.env, login='puser_portal',
                                   groups='base.group_portal')
        cls.staff = new_test_user(cls.env, login='puser_staff',
                                  groups='base.group_user')
        cls.student_user = new_test_user(cls.env, login='puser_student',
                                         groups='base.group_portal')
        cls.student_user2 = new_test_user(cls.env, login='puser_student2',
                                          groups='base.group_portal')
        cls.student = cls.env['op.student'].create({
            'first_name': 'User', 'last_name': 'Student',
            'name': 'User Student', 'gender': 'm',
            'birth_date': '2010-01-01', 'user_id': cls.student_user.id,
        })
        cls.student2 = cls.env['op.student'].create({
            'first_name': 'User', 'last_name': 'Student Two',
            'name': 'User Student Two', 'gender': 'f',
            'birth_date': '2011-01-01', 'user_id': cls.student_user2.id,
        })
        cls.relation = cls.env['op.parent.relationship'].create(
            {'name': 'User access test'})

    def _make_parent(self, name, user=None):
        partner = self.env['res.partner'].create({
            'name': name, 'email': '%s@example.com' % name.replace(' ', '.')})
        parent = self.env['op.parent'].create({
            'name': partner.id,
            'relationship_id': self.relation.id,
            'student_ids': [(6, 0, self.student.ids)],
        })
        if user:
            # linked the way create_parent_user links a login
            parent.user_id = user
            partner.user_id = user
            user.child_ids = [(6, 0, self.student_user.ids)]
        return parent

    def test_manager_reads_users_only(self):
        users = self.env['res.users'].with_user(self.manager)
        self.assertTrue(users.browse(self.portal.id).name)
        with self.assertRaises(AccessError):
            users.browse(self.portal.id).write({'name': 'Changed'})
        with self.assertRaises(AccessError):
            users.create({'name': 'New User', 'login': 'puser_new'})
        with self.assertRaises(AccessError):
            users.browse(self.portal.id).unlink()

    def test_manager_cannot_give_himself_groups(self):
        system = self.env.ref('base.group_system')
        with self.assertRaises(AccessError):
            self.manager.with_user(self.manager).write(
                {'groups_id': [(4, system.id)]})
        self.assertNotIn(system, self.manager.groups_id)

    def test_manager_creates_parent_login(self):
        parent = self._make_parent('Puser Login Parent')
        parent.with_user(self.manager).create_parent_user()
        self.assertTrue(parent.user_id)
        self.assertTrue(parent.user_id.share)
        self.assertEqual(parent.user_id.child_ids, self.student_user)

    def test_manager_changes_children(self):
        parent = self._make_parent('Puser Children Parent', self.portal)
        parent.with_user(self.manager).write(
            {'student_ids': [(6, 0, (self.student | self.student2).ids)]})
        self.assertEqual(self.portal.child_ids,
                         self.student_user | self.student_user2)

    def test_archived_parent_archives_login(self):
        parent = self._make_parent('Puser Archive Parent', self.portal)
        parent.with_user(self.manager).write({'active': False})
        self.assertFalse(self.portal.active)
        self.assertFalse(self.portal.child_ids)
        parent.with_user(self.manager).write({'active': True})
        self.assertTrue(self.portal.active)
        self.assertEqual(self.portal.child_ids, self.student_user)

    def test_archived_parent_keeps_staff_login(self):
        # an administrator may link a staff user; archiving the parent does
        # not archive that user
        parent = self._make_parent('Puser Staff Parent', self.staff)
        parent.with_user(self.manager).write({'active': False})
        self.assertTrue(self.staff.active)
