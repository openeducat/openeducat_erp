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

from odoo import _, fields, http
from odoo.http import request
from odoo.exceptions import AccessError, MissingError, ValidationError


class OpAttendanceController(http.Controller):

    # Only attendance staff can take attendance.
    @http.route(['/openeducat-attendance/take-attendance'], type='jsonrpc',
                auth='user', methods=['POST'], csrf=False)
    def create_attendance_lines(self, **post):
        if not request.env.user.has_group(
                'openeducat_attendance.group_op_attendance_user'):
            raise AccessError("Only attendance staff can take attendance.")
        sheet_id = post.get('attendance_sheet_id', False)
        if sheet_id:
            # The sheet must exist and the current user must be allowed to
            # edit it and to add attendance lines.
            if isinstance(sheet_id, bool):
                raise ValidationError(_("Invalid attendance sheet."))
            try:
                sheet_id = int(sheet_id)
            except (TypeError, ValueError):
                raise ValidationError(_("Invalid attendance sheet."))
            user_sheet = request.env['op.attendance.sheet'].browse(
                sheet_id).exists()
            if not user_sheet:
                raise MissingError(_("Attendance sheet not found."))
            user_sheet.check_access('write')
            request.env['op.attendance.line'].check_access('create')
            attend_lines = request.env['op.attendance.line'].sudo()
            sheet = user_sheet.sudo()
            all_student_search = request.env['op.student'].sudo().search(
                [('course_detail_ids.course_id', '=',
                  sheet.register_id.course_id.id),
                 ('course_detail_ids.batch_id', '=',
                  sheet.register_id.batch_id.id)])
            attendance_lines = attend_lines.search(
                [('attendance_id', '=', sheet.id)])
            a = [x.id for x in all_student_search]
            b = [x.student_id.id for x in attendance_lines]
            remaining_students = set(a).difference(b)
            for student in remaining_students:
                attend_lines.create({
                    'attendance_id': sheet.id,
                    'student_id': student,
                    'attendance_date': fields.Date.today(),
                    'present': True
                })
        return True
