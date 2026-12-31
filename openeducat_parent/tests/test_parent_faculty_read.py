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
class TestParentFacultyRead(TransactionCase):
    """Faculty read parents and parent relationships; parent managers
    create and change them."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.faculty = new_test_user(
            cls.env, login='pfac_read',
            groups='base.group_user,openeducat_core.group_op_faculty')
        cls.relation = cls.env['op.parent.relationship'].create(
            {'name': 'Faculty read test'})
        cls.other_relation = cls.env['op.parent.relationship'].create(
            {'name': 'Other relation'})
        partner = cls.env['res.partner'].create({'name': 'Faculty Read Parent'})
        cls.parent = cls.env['op.parent'].create({
            'name': partner.id, 'relationship_id': cls.relation.id})

    def test_faculty_reads_parents(self):
        parent = self.parent.with_user(self.faculty)
        self.assertEqual(parent.name.name, 'Faculty Read Parent')
        self.assertEqual(parent.relationship_id.name, 'Faculty read test')

    def test_faculty_does_not_change_parents(self):
        with self.assertRaises(AccessError):
            self.parent.with_user(self.faculty).write(
                {'relationship_id': self.other_relation.id})
        with self.assertRaises(AccessError):
            self.env['op.parent.relationship'].with_user(self.faculty).create(
                {'name': 'Faculty new relation'})
