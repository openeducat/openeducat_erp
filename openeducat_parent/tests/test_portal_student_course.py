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
class TestPortalStudentCourse(TransactionCase):
    """Portal users see the course lines of their own student record or
    of their children."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.course = cls.env['op.course'].create({
            'name': 'Portal Course', 'code': 'PCRS-TEST-01'})
        cls.batch = cls.env['op.batch'].create({
            'name': 'Portal Batch', 'code': 'PBAT-TEST-01',
            'course_id': cls.course.id,
            'start_date': '2025-01-01', 'end_date': '2025-12-31'})
        cls.user_a, cls.student_a = cls._make_student('pcrs_student_a', 'Alpha')
        cls.user_b, cls.student_b = cls._make_student('pcrs_student_b', 'Beta')
        cls.line_a = cls._make_line(cls.student_a, 'PCRS-R1')
        cls.line_b = cls._make_line(cls.student_b, 'PCRS-R2')
        cls.lines = cls.line_a | cls.line_b

        cls.parent_user = new_test_user(
            cls.env, login='pcrs_parent', groups='base.group_portal')
        cls.parent_user.child_ids = [(6, 0, [cls.user_a.id])]
        cls.other_user = new_test_user(
            cls.env, login='pcrs_other', groups='base.group_portal')
        cls.office_user = new_test_user(
            cls.env, login='pcrs_office',
            groups='base.group_user,openeducat_core.group_op_back_office_admin')

    @classmethod
    def _make_student(cls, login, first_name):
        user = new_test_user(cls.env, login=login, groups='base.group_portal')
        student = cls.env['op.student'].create({
            'partner_id': user.partner_id.id,
            'user_id': user.id,
            'first_name': first_name,
            'last_name': 'Student',
            'gender': 'm',
            'birth_date': '2010-01-01',
        })
        return user, student

    @classmethod
    def _make_line(cls, student, roll_number):
        return cls.env['op.student.course'].create({
            'student_id': student.id,
            'course_id': cls.course.id,
            'batch_id': cls.batch.id,
            'roll_number': roll_number,
        })

    def _visible(self, user):
        return self.env['op.student.course'].with_user(user).search(
            [('id', 'in', self.lines.ids)])

    def test_student_sees_own_course_line(self):
        self.assertEqual(self._visible(self.user_a), self.line_a)
        self.assertTrue(self.line_a.with_user(self.user_a).read(['roll_number']))
        with self.assertRaises(AccessError):
            self.line_b.with_user(self.user_a).read(['roll_number'])

    def test_parent_sees_child_course_line(self):
        self.assertEqual(self._visible(self.parent_user), self.line_a)
        with self.assertRaises(AccessError):
            self.line_b.with_user(self.parent_user).read(['roll_number'])

    def test_portal_user_without_student(self):
        self.assertFalse(self._visible(self.other_user))
        with self.assertRaises(AccessError):
            self.line_a.with_user(self.other_user).read(['roll_number'])

    def test_office_user_sees_all(self):
        self.assertEqual(self._visible(self.office_user), self.lines)
