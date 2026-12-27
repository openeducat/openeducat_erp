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

    name = fields.Many2one('res.partner', 'Name', required=True,
                           domain="[('is_parent', '=', True)]")
    user_id = fields.Many2one('res.users', string='User', store=True)
    student_ids = fields.Many2many('op.student', string='Student(s)', required=True,)
    mobile = fields.Char(string='Mobile')
    email = fields.Char(string='Email')
    active = fields.Boolean(default=True)
    relationship_id = fields.Many2one('op.parent.relationship',
                                      'Relation with Student', required=True)
    company_id = fields.Many2one(
        'res.company', string='Company',
        default=lambda self: self.env.company,
        index=True)

    _unique_parent = models.Constraint('unique(name)',
                                       'Can not create parent multiple times.!')

    @api.onchange('name')
    def _onchange_name(self):
        if self.name:
            # The parent's login is the user linked to the contact
            # (partner.user_ids), NOT the contact's salesperson (partner.user_id).
            self.user_id = self.name.user_ids[:1]
            self.mobile = self.name.phone
            self.email = self.name.email

    def _check_parent_logins(self):
        """A parent login must be a portal user who is not a student.

        Staff (internal) users and student logins can only be linked by an
        administrator with Access Rights: the parent record changes the
        login (archive, children), and other roles must not reach those
        accounts through it.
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

    def _cascade_logins(self):
        """Logins the parent record may archive or restore: portal users
        that are not student logins."""
        users = self.mapped('user_id').sudo().with_context(active_test=False)
        students = self.env['op.student'].sudo().with_context(
            active_test=False).search([('user_id', 'in', users.ids)]).user_id
        return users.filtered(lambda u: u.share and u not in students)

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

    def _sync_children(self):
        """Make the parent login's child_ids match the logins of its students."""
        # Skip entirely when none of the parents have a login: there is
        # nothing to write on res.users, so the record-rule cache that reads
        # user.child_ids is still valid.
        if not self.mapped('user_id'):
            return
        for rec in self:
            if rec.user_id:
                rec.user_id.sudo().child_ids = [
                    (6, 0, rec._child_logins().ids)]
        self.env.registry.clear_cache()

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
                    if parent_mobile and not partner.phone:
                        update_vals['phone'] = parent_mobile
                    partner.write(update_vals)
                    continue

            parent_name = vals.get('name')
            partner = self.env['res.partner'].search([
                '|', '|',
                ('name', '=', parent_name),
                ('email', '=', parent_email),
                ('phone', '=', parent_mobile),
            ], limit=1)

            if partner:
                update_vals = {'is_parent': True}
                if parent_email and not partner.email:
                    update_vals['email'] = parent_email
                if parent_mobile and not partner.phone:
                    update_vals['phone'] = parent_mobile
                partner.write(update_vals)

                vals['name'] = partner.id
            else:
                new_partner = self.env['res.partner'].create({
                    'name': parent_name,
                    'email': parent_email,
                    'phone': parent_mobile,
                    'is_parent': True,
                })
                vals['name'] = new_partner.id
                vals['email'] = parent_email
                vals['phone'] = parent_mobile

        res = super(OpParent, self).create(vals_list)

        for record in res:
            # Use the contact's own login when none was given.
            if not record.user_id and record.name.user_ids:
                record.user_id = record.name.user_ids[:1]

            if record.name and not record.name.is_parent:
                record.name.is_parent = True

        res._check_parent_logins()
        res._sync_children()
        return res

    def write(self, vals):
        old_logins = {rec.id: rec.user_id for rec in self} \
            if 'user_id' in vals else {}
        res = super(OpParent, self).write(vals)
        if 'user_id' in vals:
            self._check_parent_logins()
            # The previous login no longer belongs to this parent.
            for rec in self:
                old = old_logins.get(rec.id)
                if old and old != rec.user_id:
                    old.sudo().child_ids = [(6, 0, [])]
        if 'student_ids' in vals or 'user_id' in vals:
            self._sync_children()
        if 'active' in vals:
            # Cascade archive/unarchive to the parent's login, so an archived
            # parent cannot keep signing in and seeing the (former) children.
            # Only portal parent logins: staff and student accounts are never
            # archived or restored through a parent record.
            touched_users = False
            for rec in self:
                if not rec.user_id or rec.user_id not in rec._cascade_logins():
                    continue
                touched_users = True
                if vals['active']:
                    rec.user_id.sudo().write({
                        'active': True,
                        'child_ids': [(6, 0, rec._child_logins().ids)],
                    })
                else:
                    rec.user_id.sudo().write({
                        'active': False,
                        'child_ids': [(6, 0, [])],
                    })
            if touched_users:
                # child_ids changed on the parent login, so the portal
                # record-rule cache (which reads user.child_ids) is stale.
                self.env.registry.clear_cache()
        return res

    def unlink(self):
        for record in self:
            if record.user_id:
                record.user_id.sudo().child_ids = [(6, 0, [])]
        return super(OpParent, self).unlink()

    def create_parent_user(self):
        # Read the template with sudo: it is a system record, and a parent
        # manager of another company would otherwise be blocked by the
        # res.users multi-company rule.
        template = self.env.ref(
            'openeducat_parent.parent_template_user').sudo()
        users_res = self.env['res.users'].sudo()
        for record in self:
            record._check_parent_contacts()
            partner = record.name
            if not (partner.email or record.email):
                raise ValidationError(_('Update parent email id first.'))
            if not partner.email:
                partner.email = record.email
            if not partner.phone and record.mobile:
                partner.phone = record.mobile

            if record.user_id:
                continue
            if partner.user_ids:
                # The contact already has a login: link it, don't make a second one.
                record.user_id = partner.user_ids[:1]
                record.user_id.sudo().is_parent = True
                continue
            groups_id = template and template.group_ids or False
            user_id = users_res.create({
                'name': partner.name,
                'partner_id': partner.id,
                'login': partner.email or record.email,
                'is_parent': True,
                'tz': self.env.context.get('tz'),
                'group_ids': groups_id,
                'child_ids': [(6, 0, record._child_logins().ids)],
            })
            # Do NOT write partner.user_id: that field is the salesperson.
            record.user_id = user_id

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
        res.parent_ids._sync_children()
        return res

    def write(self, vals):
        track = 'parent_ids' in vals or 'user_id' in vals
        # A login change alone re-syncs the student's parents with sudo: a
        # user who may edit students does not always have access to parent
        # records. Changing the parents themselves keeps the normal access.
        students = self if 'parent_ids' in vals else self.sudo()
        old_parents = students.parent_ids if track else self.env['op.parent']
        res = super(OpStudent, self).write(vals)
        if track:
            # Re-sync parents the student left and parents it now has, so a
            # new / changed / removed student login reaches the parent LOGIN.
            (old_parents | students.parent_ids)._sync_children()
        return res

    def unlink(self):
        parents = self.parent_ids
        res = super(OpStudent, self).unlink()
        parents.exists()._sync_children()
        return res

    def get_parent(self):
        self.ensure_one()
        action = self.env.ref(
            'openeducat_parent.act_open_op_parent_view').sudo().read()[0]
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
