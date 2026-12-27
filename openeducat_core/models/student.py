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

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class OpStudentCourse(models.Model):
    _name = "op.student.course"
    _description = "Student Course Details"
    _inherit = "mail.thread"
    _rec_name = 'student_id'

    student_id = fields.Many2one('op.student', 'Student',
                                 ondelete="cascade", tracking=True)
    course_id = fields.Many2one('op.course', 'Course', required=True, tracking=True)
    batch_id = fields.Many2one('op.batch', 'Batch', tracking=True)
    roll_number = fields.Char('Roll Number', tracking=True)
    subject_ids = fields.Many2many('op.subject', string='Subjects')
    academic_years_id = fields.Many2one('op.academic.year', 'Academic Year')
    academic_term_id = fields.Many2one('op.academic.term', 'Terms')
    state = fields.Selection([('running', 'Running'),
                              ('finished', 'Finished')],
                             string="Status", default="running")

    _unique_name_roll_number_id = models.Constraint(
        'unique(roll_number,course_id,batch_id,student_id)',
        'Roll Number & Student must be unique per Batch!')
    _unique_name_roll_number_course_id = models.Constraint(
        'unique(roll_number,course_id,batch_id)',
        'Roll Number must be unique per Batch!')
    _unique_name_roll_number_student_id = models.Constraint(
        'unique(student_id,course_id,batch_id)',
        'Student must be unique per Batch!')

    @api.model
    def get_import_templates(self):
        return [{
            'label': _('Import Template for Student Course Details'),
            'template': '/openeducat_core/static/xls/op_student_course.xls'
        }]


class OpStudent(models.Model):
    _name = "op.student"
    _description = "Student"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _inherits = {"res.partner": "partner_id"}

    first_name = fields.Char('First Name',  translate=True)
    middle_name = fields.Char('Middle Name', translate=True)
    last_name = fields.Char('Last Name', translate=True)
    birth_date = fields.Date('Birth Date')
    blood_group = fields.Selection([
        ('A+', 'A+ve'),
        ('B+', 'B+ve'),
        ('O+', 'O+ve'),
        ('AB+', 'AB+ve'),
        ('A-', 'A-ve'),
        ('B-', 'B-ve'),
        ('O-', 'O-ve'),
        ('AB-', 'AB-ve')
    ], string='Blood Group')
    gender = fields.Selection([
        ('m', 'Male'),
        ('f', 'Female'),
        ('o', 'Other')
    ], 'Gender', required=True, default='m')
    nationality = fields.Many2one('res.country', 'Nationality')
    emergency_contact = fields.Many2one('res.partner', 'Emergency Contact')
    visa_info = fields.Char('Visa Info', size=64)
    id_number = fields.Char('ID Card Number', size=64)
    partner_id = fields.Many2one('res.partner', 'Partner',
                                 required=True, ondelete="cascade")
    user_id = fields.Many2one('res.users', 'User', ondelete="cascade")
    gr_no = fields.Char("Registration Number", size=20)
    category_id = fields.Many2one('op.category', 'Category')
    course_detail_ids = fields.One2many('op.student.course', 'student_id',
                                        'Course Details',
                                        tracking=True)
    active = fields.Boolean(default=True)
    certificate_number = fields.Char(
        string='Certificate No.',
        readonly=True,
        copy=False,)
    name = fields.Char(related='partner_id.name', inherited=True, readonly=False)
    email = fields.Char(related='partner_id.email', readonly=False)

    _unique_gr_no = models.Constraint('unique(gr_no)',
                                      'Registration Number must be unique per student!')

    @api.onchange('first_name', 'middle_name', 'last_name')
    def _onchange_name(self):
        fname = self.first_name or ""
        mname = self.middle_name or ""
        lname = self.last_name or ""

        if fname or mname or lname:
            self.name = " ".join(filter(None, [fname, mname, lname]))
        else:
            self.name = "New"

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals.get('name') == 'New':
                fname = vals.get('first_name') or ""
                mname = vals.get('middle_name') or ""
                lname = vals.get('last_name') or ""
                if fname or mname or lname:
                    vals['name'] = " ".join(filter(None, [fname, mname, lname]))
                else:
                    vals['name'] = "New"
        res = super(OpStudent, self).create(vals_list)
        res._check_student_logins()
        return res

    def write(self, vals):
        res = super(OpStudent, self).write(vals)
        if 'user_id' in vals:
            self._check_student_logins()
        return res

    def _get_login_owners(self, users):
        """Users among `users` that are already the login of another record:
        another student here, other records in modules that extend this."""
        return self.env['op.student'].sudo().with_context(
            active_test=False).search([
                ('user_id', 'in', users.ids),
                ('id', 'not in', self.ids),
            ]).user_id

    def _check_student_logins(self):
        """A student login must be a portal user who belongs to this student
        only.

        Internal users and logins of other people can only be linked by an
        administrator with Access Rights: parents and portal pages give
        access through the student's login, so other roles must not point it
        at another account.
        """
        if self.env.su or self.env.user.has_group('base.group_erp_manager'):
            return
        users = self.mapped('user_id')
        if not users:
            return
        owners = self._get_login_owners(users)
        for user in users.sudo():
            shared = len(self.filtered(lambda s: s.user_id == user)) > 1
            if not user.share or user in owners or shared:
                raise ValidationError(_(
                    "%(user)s cannot be the login of this student. Choose the "
                    "student's own portal user or create one.", user=user.name))

    def copy(self, default=None):
        raise ValidationError(_('You cannot duplicate a student record.'))

    @api.constrains('birth_date')
    def _check_birthdate(self):
        for record in self:
            if record.birth_date and record.birth_date > fields.Date.today():
                raise ValidationError(_(
                    "Birth Date can't be greater than current date!"))

    @api.constrains('email')
    def _check_email_unique(self):
        for record in self:
            if record.email:
                duplicate = self.env['res.partner'].search([
                    ('email', '=', record.email),
                    ('id', '!=', record.partner_id.id)
                ], limit=1)
                if duplicate:
                    raise ValidationError(_('Email must be unique per partner!'))

    @api.model
    def get_import_templates(self):
        return [{
            'label': _('Import Template for Students'),
            'template': '/openeducat_core/static/xls/op_student.xls'
        }]

    def create_student_user(self):
        user_group = self.env.ref("base.group_portal") or False
        users_res = self.env['res.users']
        for record in self:
            if not record.user_id:
                user_id = users_res.create({
                    'name': record.name,
                    'partner_id': record.partner_id.id,
                    'login': record.email,
                    'group_ids': user_group,
                    'is_student': True,
                    'tz': self.env.context.get('tz'),
                })
                record.user_id = user_id
