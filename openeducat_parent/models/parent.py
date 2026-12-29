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


class OpParent(models.Model):
    _name = "op.parent"
    _description = "Parent"

    name = fields.Many2one('res.partner', 'Name', required=True, domain="[('is_parent', '=', True)]")
    user_id = fields.Many2one('res.users', string='User', store=True)
    student_ids = fields.Many2many('op.student', string='Student(s)', required=True,)
    mobile = fields.Char(string='Mobile')
    email = fields.Char(string='Email')
    active = fields.Boolean(default=True)
    relationship_id = fields.Many2one('op.parent.relationship',
                                      'Relation with Student', required=True)

    _sql_constraints = [(
        'unique_parent',
        'unique(name)',
        'Can not create parent multiple times.!'
    )]

    @api.onchange('name')
    def _onchange_name(self):
        if self.name:
            self.user_id = self.name.user_id.id if self.name.user_id else False
            self.mobile = self.name.mobile
            self.email = self.name.email

    def _check_parent_logins(self):
        """A parent login must be a portal user who is not a student.

        Staff (internal) users and student logins can only be linked by an
        administrator with Access Rights: the parent record changes the
        login (children), and other roles must not reach those accounts
        through it.
        """
        if self.env.su or self.env.user.has_group('base.group_erp_manager'):
            return
        users = self.mapped('user_id')
        if not users:
            return
        student_logins = self.env['op.student'].sudo().with_context(
            active_test=False).search([('user_id', 'in', users.ids)]).user_id
        for user in users.sudo():
            if not user.share or user in student_logins:
                raise ValidationError(_(
                    "%(user)s cannot be the login of a parent. Choose the "
                    "parent's own portal user or create one.", user=user.name))

    def _child_logins(self):
        """Logins copied to the parent login's children: the portal logins
        of the parent's students. Internal users are never added."""
        return self.sudo().student_ids.user_id.filtered('share')

    def _check_parent_contacts(self):
        """The contact that gets a parent login must be the parent's own.

        Contacts of companies, students, faculty, employees and internal
        users are refused: a portal login on such a contact would sign in as
        that person. Only an administrator with Access Rights can do it.
        """
        if self.env.su or self.env.user.has_group('base.group_erp_manager'):
            return
        partners = self.mapped('name').sudo()
        if not partners:
            return
        ids = partners.ids
        no_archived = {'active_test': False}
        taken = (
            self.env['op.student'].sudo().with_context(**no_archived).search(
                [('partner_id', 'in', ids)]).partner_id
            | self.env['op.faculty'].sudo().with_context(**no_archived).search(
                [('partner_id', 'in', ids)]).partner_id
            | self.env['hr.employee'].sudo().with_context(**no_archived).search(
                [('work_contact_id', 'in', ids)]).work_contact_id
            | self.env['res.users'].sudo().with_context(**no_archived).search(
                [('partner_id', 'in', ids), ('share', '=', False)]).partner_id
            | self.env['res.company'].sudo().with_context(**no_archived).search(
                [('partner_id', 'in', ids)]).partner_id
        )
        for partner in partners:
            if partner.is_company or partner in taken:
                raise ValidationError(_(
                    "%(contact)s cannot get a parent login: this contact "
                    "belongs to a company, student, faculty, employee or "
                    "internal user. Choose or create the parent's own "
                    "contact.", contact=partner.display_name))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            partner_id = vals.get('name')
            parent_email = vals.get('email')
            parent_mobile = vals.get('mobile')

            if isinstance(partner_id, int):
                partner = self.env['res.partner'].browse(partner_id)
                if partner.exists():
                    update_vals = {'is_parent': True}
                    if parent_email and not partner.email:
                        update_vals['email'] = parent_email
                    if parent_mobile and not partner.mobile:
                        update_vals['mobile'] = parent_mobile
                    partner.write(update_vals)
                    continue

            parent_name = vals.get('name')
            partner = self.env['res.partner'].search([
                '|', '|',
                ('name', '=', parent_name),
                ('email', '=', parent_email),
                ('mobile', '=', parent_mobile),
            ], limit=1)

            if partner:
                update_vals = {'is_parent': True}
                if parent_email and not partner.email:
                    update_vals['email'] = parent_email
                if parent_mobile and not partner.mobile:
                    update_vals['mobile'] = parent_mobile
                partner.write(update_vals)

                vals['name'] = partner.id
            else:
                new_partner = self.env['res.partner'].create({
                    'name': parent_name,
                    'email': parent_email,
                    'mobile': parent_mobile,
                    'is_parent': True,
                })
                vals['name'] = new_partner.id
                vals['email'] = parent_email
                vals['mobile'] = parent_mobile

        res = super(OpParent, self).create(vals_list)
        res._check_parent_logins()

        for record in res:
            if record.student_ids and record.name.user_id:
                user_ids = record._child_logins().ids
                record.user_id.sudo().child_ids = [(6, 0, user_ids)]

            if record.name and not record.name.is_parent:
                record.name.is_parent = True

        return res

    def write(self, vals):
        res = super(OpParent, self).write(vals)
        if 'user_id' in vals:
            self._check_parent_logins()
        for rec in self:
            if vals.get('student_ids', False) and rec.name.user_id \
                    and rec.active:
                usr_ids = rec._child_logins().ids
                rec.user_id.sudo().child_ids = [(6, 0, usr_ids)]
        if 'active' in vals:
            self._sync_login_active(vals['active'])
        self.env.registry.clear_cache()
        return res

    def _sync_login_active(self, active):
        """Archive or restore the parent's login with the parent.

        An archived parent has no login that still signs in and sees the
        children. Only portal logins follow the parent: a staff user linked
        by an administrator is never archived from here.
        """
        for rec in self:
            user = rec.sudo().with_context(active_test=False).user_id
            if not user or not user.share:
                continue
            if active:
                user.write({
                    'active': True,
                    'child_ids': [(6, 0, rec._child_logins().ids)],
                })
            else:
                user.write({'active': False, 'child_ids': [(6, 0, [])]})

    def unlink(self):
        for record in self:
            if record.name.user_id:
                record.user_id.sudo().child_ids = [(6, 0, [])]
        return super(OpParent, self).unlink()

    def create_parent_user(self):
        # The login is created as superuser: parent managers only read
        # user accounts. Its contact, groups and children come from the
        # checked parent record and the parent user template.
        template = self.env.ref('openeducat_parent.parent_template_user').sudo()
        users_res = self.env['res.users'].sudo()
        for record in self:
            record._check_parent_contacts()
            if not record.name.email:
                raise ValidationError(_('Update parent email id first.'))
            if not record.name.user_id:
                groups_id = template and template.groups_id or False
                user_ids = record._child_logins().ids
                user_id = users_res.create({
                    'name': record.name.name,
                    'partner_id': record.name.id,
                    'login': record.name.email,
                    'is_parent': True,
                    'tz': self._context.get('tz'),
                    'groups_id': groups_id,
                    'child_ids': [(6, 0, user_ids)]
                })
                record.user_id = user_id
                record.name.user_id = user_id

    @api.model
    def get_import_templates(self):
        return [{
            'label': _('Import Template for Parent'),
            'template': '/openeducat_parent/static/xls/op_parent.xls'
        }]


class OpStudent(models.Model):
    _inherit = "op.student"

    parent_ids = fields.Many2many('op.parent', string='Parent')

    def _get_login_owners(self, users):
        """A parent's login is never also a student login."""
        parents = self.env['op.parent'].sudo().with_context(
            active_test=False).search([('user_id', 'in', users.ids)])
        return super()._get_login_owners(users) | parents.user_id

    @api.model_create_multi
    def create(self, vals):
        res = super(OpStudent, self).create(vals)
        for values in vals:
            if values.get('parent_ids', False):
                for parent_id in res.parent_ids:
                    if parent_id.user_id:
                        user_ids = parent_id._child_logins().ids
                        parent_id.user_id.sudo().child_ids = [(6, 0, user_ids)]
        return res

    def write(self, vals):
        res = super(OpStudent, self).write(vals)
        if vals.get('parent_ids', False):
            user_ids = []
            if self.parent_ids:
                for parent in self.parent_ids:
                    if parent.user_id:
                        user_ids = parent._child_logins().ids
                        parent.user_id.sudo().child_ids = [(6, 0, user_ids)]
            else:
                user_ids = self.env['res.users'].sudo().search([
                    ('child_ids', 'in', self.user_id.id)])
                for user_id in user_ids:
                    child_ids = user_id.child_ids.ids
                    child_ids.remove(self.user_id.id)
                    user_id.child_ids = [(6, 0, child_ids)]
        if vals.get('user_id', False):
            # A login change alone re-syncs the student's parents with sudo:
            # a user who may edit students does not always have access to
            # parent records. Only portal student logins become children.
            for parent_id in self.sudo().parent_ids:
                if parent_id.user_id:
                    parent_id.user_id.child_ids = [
                        (6, 0, parent_id._child_logins().ids)]
        self.env.registry.clear_cache()
        return res

    def unlink(self):
        for record in self:
            if record.parent_ids:
                for parent_id in record.parent_ids:
                    if parent_id.user_id and record.user_id:
                        parent_id.user_id.sudo().child_ids = [
                            (3, record.user_id.id)]
        return super(OpStudent, self).unlink()

    def get_parent(self):
        self.ensure_one()
        action = self.env.ref('openeducat_parent.act_open_op_parent_view').sudo().read()[0]
        action['domain'] = [('student_ids', 'in', self.ids)]
        action['context'] = {'default_student_ids': [(6, 0, self.ids)]}
        return action


class OpSubjectRegistration(models.Model):
    _inherit = "op.subject.registration"

    @api.model_create_multi
    def create(self, vals):
        if self.env.user.child_ids:
            raise ValidationError(_('Invalid Action!\n Parent can not \
            create Subject Registration!'))
        return super(OpSubjectRegistration, self).create(vals)

    def write(self, vals):
        _read_only_fields = {'is_read_by_parent', 'is_read'}
        if self.env.user.child_ids and not set(vals.keys()) <= _read_only_fields:
            raise ValidationError(_('Invalid Action!\n Parent can not edit '
                                    'Subject Registration!'))
        return super(OpSubjectRegistration, self).write(vals)
