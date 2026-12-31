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

from odoo import api, fields, models


class OpAttendanceType(models.Model):
    _name = "op.attendance.type"
    _inherit = ["mail.thread"]
    _description = "Attendance Type"

    name = fields.Char(
        'Name', size=50, required=True, tracking=True)
    active = fields.Boolean(default=True)
    present = fields.Boolean(
        'Present', tracking=True)
    excused = fields.Boolean(
        'Excused', tracking=True)
    absent = fields.Boolean('Absent', tracking=True)
    late = fields.Boolean('Late', tracking=True)
    company_id = fields.Many2one(
        "res.company", string="Company", default=lambda self: self.env.company
    )

    @api.onchange('present')
    def _onchange_present(self):
        if self.present:
            self.absent = False
            self.excused = False
            self.late = False

    @api.onchange('absent')
    def _onchange_absent(self):
        if self.absent:
            self.present = False
            self.excused = False
            self.late = False

    @api.onchange('excused')
    def _onchange_excused(self):
        if self.excused:
            self.present = False
            self.absent = False
            self.late = False

    @api.onchange('late')
    def _onchange_late(self):
        if self.late:
            self.present = False
            self.absent = False
            self.excused = False
