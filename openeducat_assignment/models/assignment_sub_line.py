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
from odoo.exceptions import AccessError, ValidationError

# States a student can put a submission in.
STUDENT_STATES = ('draft', 'submit')
# States in which a student can still edit a submission.
STUDENT_EDITABLE_STATES = ('draft', 'submit', 'change')
# Fields a student can not change once the submission exists.
STUDENT_FIXED_FIELDS = ('student_id', 'assignment_id')


class OpAssignmentSubLine(models.Model):
    _name = "op.assignment.sub.line"
    _inherit = "mail.thread"
    _rec_name = "assignment_id"
    _description = "Assignment Submission"
    _order = "submission_date DESC"

    def _compute_get_user_group(self):
        for user in self:
            if self.env.user.has_group(
                    'openeducat_assignment.group_op_assignment_manager') or \
                    self.env.user.has_group(
                        'openeducat_assignment.group_op_assignment_user'):
                user.user_boolean = True
            else:
                user.user_boolean = False

    assignment_id = fields.Many2one(
        'op.assignment', 'Assignment', required=True)
    student_id = fields.Many2one(
        'op.student', 'Student', required=True)
    description = fields.Text('Description', tracking=True)
    state = fields.Selection([
        ('draft', 'Draft'), ('submit', 'Submitted'), ('reject', 'Rejected'),
        ('change', 'Change Req.'), ('accept', 'Accepted')], string='Status',
        default='draft', tracking=True)
    submission_date = fields.Datetime(
        'Submission Date', readonly=True,
        default=lambda self: fields.Datetime.now(), required=True)
    marks = fields.Float('Marks', tracking=True)
    note = fields.Text('Note')
    user_id = fields.Many2one(
        'res.users', related='student_id.user_id', string='User')
    faculty_user_id = fields.Many2one(
        'res.users', related='assignment_id.faculty_id.user_id',
        string='Faculty User')
    user_boolean = fields.Boolean(string='Check user',
                                  compute='_compute_get_user_group')
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        'res.company', string='Company',
        default=lambda self: self.env.user.company_id)

    def act_draft(self):
        result = self.state = 'draft'
        return result and result or False

    def act_submit(self):
        result = self.state = 'submit'
        return result and result or False

    def act_accept(self):
        result = self.state = 'accept'
        return result and result or False

    def act_change_req(self):
        result = self.state = 'change'
        return result and result or False

    def act_reject(self):
        result = self.state = 'reject'
        return result and result or False

    @api.constrains('marks', 'assignment_id')
    def _check_marks(self):
        for record in self:
            if record.assignment_id.marks < record.marks:
                raise ValidationError(
                    _("Obtain Marks should not be greater than Actual Marks!"))

    def unlink(self):
        for record in self:
            if not record.state == 'draft' and not self.env.user.has_group(
                    'openeducat_assignment.group_op_assignment_user'):
                raise ValidationError(
                    _("You can't delete none draft submissions!"))
        res = super(OpAssignmentSubLine, self).unlink()
        return res

    def _is_assignment_staff(self):
        """Return True for assignment users/managers and system flows."""
        return self.env.su or self.env.user.has_group(
            'openeducat_assignment.group_op_assignment_user')

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.user.child_ids:
            raise ValidationError(_(
                "Invalid Action!\n"
                "Parent can not create Assignment Submissions!"))
        staff = self._is_assignment_staff()
        if not staff:
            # the time is the server's, not a date sent by the student
            now = fields.Datetime.now()
            for vals in vals_list:
                vals['submission_date'] = now
        records = super(OpAssignmentSubLine, self).create(vals_list)
        # Students start a submission as draft or submitted and without
        # marks. Checked on the created records so that default values and
        # duplicated records are covered as well.
        if not staff:
            for record in records.sudo():
                assignment = record.assignment_id
                if assignment.state != 'publish' or \
                        record.student_id not in assignment.allocation_ids:
                    raise AccessError(_(
                        "You can only submit work for a published assignment "
                        "given to you."))
                if record.marks:
                    raise AccessError(_(
                        "Only faculty can set marks on an assignment "
                        "submission."))
                if record.state not in STUDENT_STATES:
                    raise AccessError(_(
                        "Only faculty can accept, reject or request changes "
                        "on an assignment submission."))
        return records

    def write(self, vals):
        if self.env.user.child_ids:
            raise ValidationError(_(
                "Invalid Action!\n"
                "Parent can not edit Assignment Submissions!"))
        # Students may edit and submit their own work. Marks and the review
        # states (accept, reject, change request) are set by assignment
        # users and managers only; system flows are not restricted.
        if not self._is_assignment_staff():
            if 'marks' in vals:
                raise AccessError(_(
                    "Only faculty can set marks on an assignment submission."))
            if 'submission_date' in vals:
                raise AccessError(_(
                    "The submission date is set when the work is submitted."))
            if vals.get('state') == 'submit':
                vals = dict(vals, submission_date=fields.Datetime.now())
            if 'state' in vals and vals['state'] not in STUDENT_STATES:
                raise AccessError(_(
                    "Only faculty can accept, reject or request changes on "
                    "an assignment submission."))
            for record in self.sudo():
                # A reviewed submission is final for the student. When a
                # change is requested the student can edit and resubmit.
                if record.state not in STUDENT_EDITABLE_STATES:
                    raise AccessError(_(
                        "This assignment submission has been reviewed and "
                        "can no longer be changed."))
                for fname in STUDENT_FIXED_FIELDS:
                    if fname in vals and vals[fname] != record[fname].id:
                        raise AccessError(_(
                            "The student and the assignment of a submission "
                            "can not be changed."))
        return super(OpAssignmentSubLine, self).write(vals)
