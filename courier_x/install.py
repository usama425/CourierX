"""Install CourierX: roles."""

import frappe
from frappe import _

from courier_x.utils.roles import ROLES
from courier_x.utils.settings import clear_cache


def after_install():
	create_roles()
	frappe.db.commit()
	print(_("CourierX installed."))


def after_migrate():
	pass


def before_uninstall():
	pass


def before_tests():
	frappe.clear_cache()
	after_install()


def create_roles():
	for role, desk_access in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": desk_access}).insert(
				ignore_permissions=True
			)
	clear_cache()
