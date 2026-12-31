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

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged, TransactionCase, new_test_user


@tagged('post_install', '-at_install')
class TestAssignmentAccess(TransactionCase):
    """Who can read and change assignments and submissions."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Assignment = cls.env['op.assignment']
        cls.Submission = cls.env['op.assignment.sub.line']

        cls.course = cls.env['op.course'].create(
            {'name': 'Access Course', 'code': 'ACC-C'})
        cls.batch = cls.env['op.batch'].create({
            'name': 'Access Batch',
            'code': 'ACC-B',
            'course_id': cls.course.id,
            'start_date': fields.Date.today(),
            'end_date': fields.Date.today() + datetime.timedelta(days=30),
        })
        cls.asg_type = cls.env['grading.assignment.type'].create({
            'name': 'Access Homework',
            'code': 'ACC-HW',
            'assign_type': 'sub',
        })

        cls.staff_user = new_test_user(
            cls.env, login='asg_access_staff',
            groups='openeducat_assignment.group_op_assignment_user')
        cls.faculty = cls.env['op.faculty'].create({
            'first_name': 'Access',
            'last_name': 'Faculty',
            'user_id': cls.staff_user.id,
            'gender': 'male',
            'birth_date': '1990-01-01',
        })

        cls.user_a = new_test_user(
            cls.env, login='asg_access_student_a', groups='base.group_portal')
        cls.user_b = new_test_user(
            cls.env, login='asg_access_student_b', groups='base.group_portal')
        cls.student_a = cls.env['op.student'].create({
            'first_name': 'Student',
            'last_name': 'A',
            'user_id': cls.user_a.id,
            'gender': 'f',
            'birth_date': '2010-01-01',
        })
        cls.student_b = cls.env['op.student'].create({
            'first_name': 'Student',
            'last_name': 'B',
            'user_id': cls.user_b.id,
            'gender': 'm',
            'birth_date': '2010-01-01',
        })
        cls.parent_user = new_test_user(
            cls.env, login='asg_access_parent', groups='base.group_portal',
            child_ids=[(6, 0, [cls.user_a.id])])

        cls.assignment = cls._create_assignment('Access Assignment')
        cls.other_assignment = cls._create_assignment('Other Assignment')
        cls.line_a = cls.Submission.create({
            'assignment_id': cls.assignment.id,
            'student_id': cls.student_a.id,
            'description': 'Work of A',
        })
        cls.line_b = cls.Submission.create({
            'assignment_id': cls.assignment.id,
            'student_id': cls.student_b.id,
            'description': 'Work of B',
        })

    @classmethod
    def _create_assignment(cls, name):
        return cls.Assignment.create({
            'name': name,
            'course_id': cls.course.id,
            'batch_id': cls.batch.id,
            'faculty_id': cls.faculty.id,
            'assignment_type': cls.asg_type.id,
            'issued_date': fields.Datetime.now(),
            'submission_date':
                fields.Datetime.now() + datetime.timedelta(days=7),
            'marks': 100,
            'description': 'Assignment description',
            'state': 'publish',
            'allocation_ids': [(6, 0, (cls.student_a | cls.student_b).ids)],
        })

    def _reload(self, record):
        """Return the record as stored, read without any user restriction."""
        record.invalidate_recordset()
        return record.sudo()

    # ------------------------------------------------------------------
    # Students and their own submissions
    # ------------------------------------------------------------------

    def test_student_sees_only_own_submissions(self):
        """A student finds their own submissions and not those of others."""
        found = self.Submission.with_user(self.user_a).search([])
        self.assertEqual(found, self.line_a)
        with self.assertRaises(AccessError):
            self.line_b.with_user(self.user_a).read(['description'])

    def test_student_cannot_edit_other_student_submission(self):
        """A student cannot change the submission of another student."""
        with self.assertRaises(AccessError):
            self.line_b.with_user(self.user_a).write({'description': 'Mine'})
        self.assertEqual(self._reload(self.line_b).description, 'Work of B')

    def test_student_can_edit_and_submit_own_draft(self):
        """A student can edit the text of an own draft and submit it."""
        line = self.line_a.with_user(self.user_a)
        line.write({'description': 'Updated work of A'})
        line.act_submit()
        stored = self._reload(self.line_a)
        self.assertEqual(stored.description, 'Updated work of A')
        self.assertEqual(stored.state, 'submit')

    def test_student_can_create_own_draft(self):
        """A student can start a draft submission for themselves."""
        line = self.Submission.with_user(self.user_a).create({
            'assignment_id': self.other_assignment.id,
            'student_id': self.student_a.id,
            'description': 'New work of A',
        })
        self.assertEqual(line.sudo().state, 'draft')
        self.assertEqual(line.sudo().marks, 0)

    def test_student_cannot_create_for_other_student(self):
        """A student cannot create a submission for another student."""
        with self.assertRaises(AccessError):
            self.Submission.with_user(self.user_a).create({
                'assignment_id': self.other_assignment.id,
                'student_id': self.student_b.id,
            })

    # ------------------------------------------------------------------
    # Marks and review states
    # ------------------------------------------------------------------

    def test_student_cannot_set_marks(self):
        """A student cannot set marks on an own submission."""
        with self.assertRaises(AccessError):
            self.line_a.with_user(self.user_a).write({'marks': 100})
        self.assertEqual(self._reload(self.line_a).marks, 0)

    def test_student_cannot_set_review_state(self):
        """A student cannot accept, reject or request changes."""
        line = self.line_a.with_user(self.user_a)
        for state in ('accept', 'reject', 'change'):
            with self.assertRaises(AccessError):
                line.write({'state': state})
        # An installed enterprise module (rubrics) may refuse act_accept()
        # with its own check before the access check: either way it is
        # refused (AccessError is a UserError) and the state is unchanged.
        for method in ('act_accept', 'act_reject', 'act_change_req'):
            with self.assertRaises(UserError):
                getattr(line, method)()
        self.assertEqual(self._reload(self.line_a).state, 'draft')

    def test_student_cannot_create_with_marks(self):
        """A student cannot create a submission that already has marks."""
        with self.assertRaises(AccessError):
            self.Submission.with_user(self.user_a).create({
                'assignment_id': self.other_assignment.id,
                'student_id': self.student_a.id,
                'marks': 90,
            })

    def test_student_cannot_create_in_review_state(self):
        """A student cannot create a submission that is already accepted."""
        with self.assertRaises(AccessError):
            self.Submission.with_user(self.user_a).create({
                'assignment_id': self.other_assignment.id,
                'student_id': self.student_a.id,
                'state': 'accept',
            })

    def test_student_cannot_create_with_default_marks(self):
        """Default values do not let a student create a marked submission."""
        submission = self.Submission.with_user(self.user_a).with_context(
            default_marks=90, default_state='accept')
        with self.assertRaises(AccessError):
            submission.create({
                'assignment_id': self.other_assignment.id,
                'student_id': self.student_a.id,
            })

    def test_student_cannot_change_reviewed_submission(self):
        """An accepted or rejected submission is final for the student."""
        line = self.line_a.with_user(self.user_a)
        for state in ('accept', 'reject'):
            self.line_a.write({'state': state, 'marks': 70})
            with self.assertRaises(AccessError):
                line.write({'description': 'Changed after review'})
            with self.assertRaises(AccessError):
                line.write({'state': 'draft'})
            with self.assertRaises(AccessError):
                line.act_draft()
            with self.assertRaises(AccessError):
                line.act_submit()
            stored = self._reload(self.line_a)
            self.assertEqual(stored.state, state)
            self.assertEqual(stored.marks, 70)
            self.assertEqual(stored.description, 'Work of A')

    def test_student_can_resubmit_after_change_request(self):
        """After a change request the student can edit and submit again."""
        self.line_a.write({'state': 'change'})
        line = self.line_a.with_user(self.user_a)
        line.write({'description': 'Reworked by A'})
        line.act_submit()
        stored = self._reload(self.line_a)
        self.assertEqual(stored.description, 'Reworked by A')
        self.assertEqual(stored.state, 'submit')

    def test_student_cannot_move_submission(self):
        """A student cannot change the student or assignment of a line."""
        line = self.line_a.with_user(self.user_a)
        with self.assertRaises(AccessError):
            line.write({'student_id': self.student_b.id})
        with self.assertRaises(AccessError):
            line.write({'assignment_id': self.other_assignment.id})
        stored = self._reload(self.line_a)
        self.assertEqual(stored.student_id, self.student_a)
        self.assertEqual(stored.assignment_id, self.assignment)

    # ------------------------------------------------------------------
    # Faculty and parents
    # ------------------------------------------------------------------

    def test_staff_can_grade(self):
        """The faculty of the assignment can give marks and accept."""
        self.line_a.write({'state': 'submit'})
        line = self.line_a.with_user(self.staff_user)
        line.write({'marks': 80})
        # write() rather than act_accept(): enterprise modules (rubrics)
        # add their own steps to act_accept().
        line.write({'state': 'accept'})
        stored = self._reload(self.line_a)
        self.assertEqual(stored.marks, 80)
        self.assertEqual(stored.state, 'accept')

    def test_staff_can_request_change_and_reject(self):
        """The faculty of the assignment can request changes and reject."""
        self.line_a.write({'state': 'submit'})
        line = self.line_a.with_user(self.staff_user)
        line.act_change_req()
        self.assertEqual(self._reload(self.line_a).state, 'change')
        line.act_reject()
        self.assertEqual(self._reload(self.line_a).state, 'reject')

    def test_parent_can_read_child_submission(self):
        """A parent sees the submissions of their child and no others."""
        found = self.Submission.with_user(self.parent_user).search([])
        self.assertEqual(found, self.line_a)
        self.assertEqual(found.description, 'Work of A')

    def test_parent_cannot_edit_child_submission(self):
        """A parent cannot change or create submissions for their child."""
        with self.assertRaises(UserError):
            self.line_a.with_user(self.parent_user).write(
                {'description': 'Edited by parent'})
        with self.assertRaises(UserError):
            self.Submission.with_user(self.parent_user).create({
                'assignment_id': self.other_assignment.id,
                'student_id': self.student_a.id,
            })
        self.assertEqual(self._reload(self.line_a).description, 'Work of A')

    # ------------------------------------------------------------------
    # Assignments
    # ------------------------------------------------------------------

    def test_student_can_read_assignment(self):
        """A student can read an assignment."""
        assignment = self.assignment.with_user(self.user_a)
        self.assertEqual(assignment.name, 'Access Assignment')

    def test_student_cannot_change_assignment(self):
        """A student cannot edit, create or delete assignments."""
        assignment = self.assignment.with_user(self.user_a)
        with self.assertRaises(AccessError):
            assignment.write({'description': 'Edited by student'})
        with self.assertRaises(AccessError):
            assignment.write({'marks': 1})
        # An installed enterprise module may refuse the delete with its own
        # check before the access check runs: either way it is refused.
        with self.assertRaises(UserError):  # AccessError is a UserError
            assignment.unlink()
        with self.assertRaises(AccessError):
            self.Assignment.with_user(self.user_a).create({
                'name': 'Student Assignment',
                'course_id': self.course.id,
                'batch_id': self.batch.id,
                'faculty_id': self.faculty.id,
                'assignment_type': self.asg_type.id,
                'issued_date': fields.Datetime.now(),
                'submission_date':
                    fields.Datetime.now() + datetime.timedelta(days=7),
                'description': 'Created by student',
            })
        grading = self.assignment.grading_assignment_id.with_user(self.user_a)
        with self.assertRaises(AccessError):
            grading.write({'name': 'Renamed by student'})
        stored = self._reload(self.assignment)
        self.assertEqual(stored.description, 'Assignment description')
        self.assertEqual(stored.name, 'Access Assignment')

    # ------------------------------------------------------------------
    # Submission date and which assignments a student can submit to
    # ------------------------------------------------------------------

    def test_student_cannot_choose_submission_date(self):
        """The server sets the submission date; a date sent by the student
        is not kept and cannot be changed later."""
        old = fields.Datetime.now() - datetime.timedelta(days=30)
        line = self.Submission.with_user(self.user_a).create({
            'assignment_id': self.other_assignment.id,
            'student_id': self.student_a.id,
            'state': 'submit',
            'submission_date': old,
        })
        stored = self._reload(line)
        self.assertGreater(stored.submission_date, old)
        with self.assertRaises(AccessError):
            line.with_user(self.user_a).write({'submission_date': old})

    def test_submit_sets_submission_date(self):
        """Submitting a draft records the time of the submit."""
        old = fields.Datetime.now() - datetime.timedelta(days=30)
        self.line_a.sudo().submission_date = old
        self.line_a.with_user(self.user_a).write({'state': 'submit'})
        self.assertGreater(self._reload(self.line_a).submission_date, old)

    def test_student_cannot_submit_to_draft_assignment(self):
        """A student cannot submit work for an assignment not yet published."""
        draft = self._create_assignment('Draft Assignment')
        draft.state = 'draft'
        with self.assertRaises(AccessError):
            self.Submission.with_user(self.user_a).create({
                'assignment_id': draft.id,
                'student_id': self.student_a.id,
            })

    def test_student_cannot_submit_to_unallocated_assignment(self):
        """A student cannot submit work for an assignment not given to them."""
        other = self._create_assignment('Not Allocated')
        other.allocation_ids = [(6, 0, self.student_b.ids)]
        with self.assertRaises(AccessError):
            self.Submission.with_user(self.user_a).create({
                'assignment_id': other.id,
                'student_id': self.student_a.id,
            })

    def test_staff_can_set_submission_date(self):
        """Faculty can still record a submission date."""
        old = fields.Datetime.now() - datetime.timedelta(days=3)
        self.line_a.with_user(self.staff_user).write({'submission_date': old})
        self.assertEqual(self._reload(self.line_a).submission_date, old)
