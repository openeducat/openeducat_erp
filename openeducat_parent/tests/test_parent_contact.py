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
class TestParentContact(TransactionCase):
    """Parent logins are made only for the parent's own contact, a parent
    login is never a student login, and a parent login's children are
    portal student logins only."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.manager = new_test_user(
            cls.env, login='pcontact_mgr',
            groups='base.group_user,openeducat_core.group_op_faculty,'
                   'openeducat_parent.group_op_parent_manager')
        editors = cls.env['res.groups'].create({'name': 'Parent contact editors'})
        cls._grant_student_edit(editors)
        cls.editor = new_test_user(
            cls.env, login='pcontact_editor',
            groups='base.group_user,base.group_partner_manager')
        cls.editor.group_ids = [(4, editors.id)]
        cls.admin = cls.env.ref('base.user_admin')
        cls.staff = new_test_user(cls.env, login='pcontact_staff',
                                  groups='base.group_user')
        cls.student_user = new_test_user(cls.env, login='pcontact_student',
                                         groups='base.group_portal')
        cls.student = cls.env['op.student'].create({
            'first_name': 'Contact', 'last_name': 'Student', 'gender': 'm',
            'birth_date': '2010-01-01', 'user_id': cls.student_user.id,
        })
        cls.relation = cls.env['op.parent.relationship'].create(
            {'name': 'Contact test'})

    @classmethod
    def _grant_student_edit(cls, group):
        cls.env['ir.access'].create({
            'name': 'parent contact editors',
            'model_id': cls.env.ref('openeducat_core.model_op_student').id,
            'group_id': group.id,
            'operation': 'cru',
        })

    def _make_parent(self, partner, students=None):
        if not partner.email:
            partner.email = 'pcontact.%s@example.com' % partner.id
        return self.env['op.parent'].create({
            'name': partner.id,
            'relationship_id': self.relation.id,
            'student_ids': [(6, 0, (students or self.student).ids)],
        })

    def test_manager_creates_login_for_own_contact(self):
        partner = self.env['res.partner'].create({
            'name': 'Own Parent', 'email': 'pcontact.own@example.com'})
        parent = self._make_parent(partner)
        parent.with_user(self.manager).create_parent_user()
        self.assertTrue(parent.user_id)
        self.assertTrue(parent.user_id.share)
        self.assertEqual(parent.user_id.partner_id, partner)
        self.assertEqual(parent.user_id.child_ids, self.student_user)

    def test_manager_cannot_create_login_for_other_contacts(self):
        faculty = self.env['op.faculty'].create({
            'first_name': 'Contact', 'last_name': 'Teacher',
            'gender': 'male', 'birth_date': '1985-01-01'})
        employee = self.env['hr.employee'].create({'name': 'Contact Employee'})
        other_student = self.env['op.student'].create({
            'first_name': 'Other', 'last_name': 'Student', 'gender': 'f',
            'birth_date': '2011-01-01'})
        # a contact with its own VAT number is a company
        company = self.env['res.partner'].create({
            'name': 'Contact Company', 'vat': 'BE0477472701'})
        contacts = {
            'student': other_student.partner_id,
            'faculty': faculty.partner_id,
            'employee': employee.work_contact_id,
            'internal user': self.staff.partner_id,
            'company': company,
        }
        for kind, partner in contacts.items():
            with self.subTest(kind=kind):
                self.assertTrue(partner)
                parent = self._make_parent(partner)
                with self.assertRaises(ValidationError):
                    parent.with_user(self.manager).create_parent_user()
                self.assertFalse(
                    partner.with_context(active_test=False).user_ids.filtered(
                        lambda u: u.share))

    def test_admin_can_create_login_for_faculty_contact(self):
        faculty = self.env['op.faculty'].create({
            'first_name': 'Admin', 'last_name': 'Teacher',
            'gender': 'male', 'birth_date': '1985-01-01'})
        parent = self._make_parent(faculty.partner_id)
        parent.with_user(self.admin).create_parent_user()
        self.assertTrue(parent.user_id)

    def test_editor_cannot_use_parent_login_as_student_login(self):
        parent_user = new_test_user(self.env, login='pcontact_parent',
                                    groups='base.group_portal')
        partner = self.env['res.partner'].create({'name': 'Login Parent'})
        parent = self._make_parent(partner)
        parent.user_id = parent_user
        other = self.env['op.student'].create({
            'first_name': 'Third', 'last_name': 'Student', 'gender': 'm',
            'birth_date': '2012-01-01'})
        with self.assertRaises(ValidationError):
            other.with_user(self.editor).write({'user_id': parent_user.id})

    def test_children_are_portal_logins_only(self):
        parent_user = new_test_user(self.env, login='pcontact_parent2',
                                    groups='base.group_portal')
        staff_student = self.env['op.student'].create({
            'first_name': 'Staff', 'last_name': 'Student', 'gender': 'm',
            'birth_date': '2012-01-01'})
        partner = self.env['res.partner'].create({'name': 'Two Children'})
        parent = self._make_parent(partner, self.student | staff_student)
        parent.user_id = parent_user
        # an administrator may link an internal user to a student; it still
        # never becomes a child of the parent login
        staff_student.user_id = self.staff
        self.assertEqual(parent_user.child_ids, self.student_user)
        parent.write({'active': False})
        parent.write({'active': True})
        self.assertEqual(parent_user.child_ids, self.student_user)
