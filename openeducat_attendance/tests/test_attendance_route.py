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

import datetime
import json

from odoo import fields
from odoo.tests import tagged, HttpCase, new_test_user

ROUTE = '/openeducat-attendance/take-attendance'
PASSWORD = 'attendance-route-pw-1'


@tagged('post_install', '-at_install')
class TestTakeAttendanceRoute(HttpCase):
    """Who can fill an attendance sheet through the take-attendance route."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.course = cls.env['op.course'].create(
            {'name': 'Route Course', 'code': 'RT-C'})
        cls.batch = cls.env['op.batch'].create({
            'name': 'Route Batch',
            'code': 'RT-B',
            'course_id': cls.course.id,
            'start_date': fields.Date.today(),
            'end_date': fields.Date.today() + datetime.timedelta(days=30),
        })

        cls.staff_user = new_test_user(
            cls.env, login='att_route_staff', password=PASSWORD,
            groups='openeducat_attendance.group_op_attendance_user')
        cls.faculty = cls.env['op.faculty'].create({
            'first_name': 'Route',
            'last_name': 'Faculty',
            'name': 'Route Faculty',
            'gender': 'male',
            'birth_date': '1990-01-01',
            'user_id': cls.staff_user.id,
        })
        cls.portal_user = new_test_user(
            cls.env, login='att_route_portal', password=PASSWORD,
            groups='base.group_portal')

        enrollment = [(0, 0, {
            'course_id': cls.course.id,
            'batch_id': cls.batch.id,
        })]
        cls.student_1 = cls.env['op.student'].create({
            'first_name': 'Route',
            'last_name': 'One',
            'name': 'Route One',
            'gender': 'm',
            'birth_date': '2010-01-01',
            'user_id': cls.portal_user.id,
            'course_detail_ids': enrollment,
        })
        cls.student_2 = cls.env['op.student'].create({
            'first_name': 'Route',
            'last_name': 'Two',
            'name': 'Route Two',
            'gender': 'f',
            'birth_date': '2010-01-01',
            'course_detail_ids': enrollment,
        })

        cls.register = cls.env['op.attendance.register'].create({
            'name': 'Route Register',
            'code': 'RT-REG',
            'course_id': cls.course.id,
            'batch_id': cls.batch.id,
        })
        cls.sheet = cls.env['op.attendance.sheet'].create({
            'register_id': cls.register.id,
            'attendance_date': fields.Date.today(),
            'faculty_id': cls.faculty.id,
        })

    def _take_attendance(self, sheet_id):
        """Call the route and return the decoded reply, or None."""
        response = self.url_open(ROUTE, data=json.dumps({
            'jsonrpc': '2.0',
            'method': 'call',
            'id': 1,
            'params': {'attendance_sheet_id': sheet_id},
        }), headers={'Content-Type': 'application/json'})
        try:
            return response.json()
        except ValueError:
            return None

    def _lines(self):
        return self.env['op.attendance.line'].search(
            [('attendance_id', '=', self.sheet.id)])

    def assertDenied(self, reply):
        """The call did not succeed; a JSON reply carries an error."""
        if reply is not None:
            self.assertIn('error', reply)
            self.assertNotIn('result', reply)

    def test_not_logged_in_cannot_take_attendance(self):
        """A caller without a session creates no attendance lines."""
        reply = self._take_attendance(self.sheet.id)
        self.assertDenied(reply)
        self.assertFalse(self._lines())

    def test_portal_user_cannot_take_attendance(self):
        """A student login creates no attendance lines."""
        self.authenticate(self.portal_user.login, PASSWORD)
        reply = self._take_attendance(self.sheet.id)
        self.assertDenied(reply)
        self.assertFalse(self._lines())

    def test_staff_can_take_attendance(self):
        """An attendance user marks every student of the batch present."""
        self.authenticate(self.staff_user.login, PASSWORD)
        reply = self._take_attendance(self.sheet.id)
        self.assertIsNotNone(reply)
        self.assertNotIn('error', reply)
        self.assertTrue(reply.get('result'))
        lines = self._lines()
        self.assertEqual(
            lines.mapped('student_id'), self.student_1 | self.student_2)
        self.assertTrue(all(lines.mapped('present')))

    def test_staff_second_call_adds_no_duplicates(self):
        """Calling the route twice keeps one line per student."""
        self.authenticate(self.staff_user.login, PASSWORD)
        self._take_attendance(self.sheet.id)
        reply = self._take_attendance(self.sheet.id)
        self.assertIsNotNone(reply)
        self.assertNotIn('error', reply)
        self.assertEqual(len(self._lines()), 2)

    def test_staff_unknown_sheet_is_rejected(self):
        """An id that matches no sheet gives an error and no lines."""
        self.authenticate(self.staff_user.login, PASSWORD)
        before = self.env['op.attendance.line'].search_count([])
        unknown_id = self.env['op.attendance.sheet'].search(
            [], order='id desc', limit=1).id + 1000
        reply = self._take_attendance(unknown_id)
        self.assertDenied(reply)
        self.assertIsNotNone(reply)
        self.assertEqual(
            self.env['op.attendance.line'].search_count([]), before)

    def test_staff_invalid_sheet_value_is_rejected(self):
        """A value that is not a number gives an error and no lines."""
        self.authenticate(self.staff_user.login, PASSWORD)
        before = self.env['op.attendance.line'].search_count([])
        for value in ('abc', [self.sheet.id], {'id': self.sheet.id}):
            reply = self._take_attendance(value)
            self.assertDenied(reply)
            self.assertIsNotNone(reply)
        self.assertEqual(
            self.env['op.attendance.line'].search_count([]), before)
