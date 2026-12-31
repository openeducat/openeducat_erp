###############################################################################
#
#    OpenEduCat Inc
#    Copyright (C) 2009-TODAY OpenEduCat Inc(<https://www.openeducat.org>).
#
###############################################################################
"""Faculty read parents and parent relationships, and do not change them."""

from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged

from .test_parent_common import TestParentCommon


@tagged('post_install', '-at_install')
class TestParentFacultyRead(TestParentCommon):

    def setUp(self):
        super().setUp()
        self.teacher = new_test_user(
            self.env, login='parent_faculty_read',
            groups='base.group_user,openeducat_core.group_op_faculty')
        self.parent = self.op_parent.create({
            'name': self.parent_partner.id,
            'relationship_id': self.rel_father.id,
            'student_ids': [(6, 0, self.student.ids)],
        })

    def test_faculty_read_parents(self):
        parent = self.parent.with_user(self.teacher)
        self.assertEqual(parent.name, self.parent_partner)
        self.assertEqual(parent.relationship_id.name, 'Test Father')

    def test_faculty_do_not_change_parents(self):
        with self.assertRaises(AccessError):
            self.parent.with_user(self.teacher).write({'student_ids': [(5, 0, 0)]})
        with self.assertRaises(AccessError):
            self.op_parent.with_user(self.teacher).create({
                'name': self.parent_partner.id,
                'relationship_id': self.rel_mother.id})
