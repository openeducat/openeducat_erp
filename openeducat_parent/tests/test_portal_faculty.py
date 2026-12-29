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
class TestPortalFaculty(TransactionCase):
    """Portal users do not open faculty records directly. Portal pages
    show faculty names through records loaded by the server."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.faculty = cls.env['op.faculty'].create({
            'first_name': 'Pfac',
            'last_name': 'Teacher',
            'name': 'Pfac Teacher',
            'gender': 'male',
            'birth_date': '1985-01-01',
        })
        cls.student_user = new_test_user(
            cls.env, login='pfac_student', groups='base.group_portal')
        cls.student = cls.env['op.student'].create({
            'partner_id': cls.student_user.partner_id.id,
            'user_id': cls.student_user.id,
            'first_name': 'Pfac',
            'last_name': 'Student',
            'name': 'Pfac Student',
            'gender': 'm',
            'birth_date': '2010-01-01',
        })
        cls.parent_user = new_test_user(
            cls.env, login='pfac_parent', groups='base.group_portal')
        cls.parent_user.child_ids = [(6, 0, [cls.student_user.id])]
        cls.office_user = new_test_user(
            cls.env, login='pfac_office',
            groups='base.group_user,openeducat_core.group_op_back_office_admin')

    def test_student_cannot_open_faculty(self):
        with self.assertRaises(AccessError):
            self.faculty.with_user(self.student_user).read(['name'])
        with self.assertRaises(AccessError):
            self.env['op.faculty'].with_user(self.student_user).search([])

    def test_parent_cannot_open_faculty(self):
        with self.assertRaises(AccessError):
            self.faculty.with_user(self.parent_user).read(['birth_date'])

    def test_student_still_reads_own_record(self):
        self.assertTrue(self.student.with_user(self.student_user).read(['name']))

    def test_office_user_reads_faculty(self):
        self.assertEqual(
            self.faculty.with_user(self.office_user).read(['name'])[0]['name'],
            'Pfac Teacher')
