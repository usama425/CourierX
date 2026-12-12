"""Install CourierX: roles, failure reasons, a standard service and ERPNext fields when ERPNext is there."""

import frappe
from frappe import _

from courier_x.utils import erpnext
from courier_x.utils.roles import ROLES
from courier_x.utils.settings import clear_cache

REASONS = [
	("Receiver not available", 0, 1),
	("Wrong or incomplete address", 0, 1),
	("Receiver asked to deliver later", 0, 1),
	("Cash not ready", 0, 1),
	("Refused by the receiver", 1, 1),
	("Area not reachable today", 0, 0),
]


def after_install():
	create_roles()
	create_reasons()
	create_service()
	erpnext.sync_custom_fields()
	frappe.db.commit()
	print(_("CourierX installed."))


def after_migrate():
	create_roles()
	erpnext.sync_custom_fields()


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


def create_reasons():
	for reason, forces_return, counts in REASONS:
		if not frappe.db.exists("CX Failure Reason", reason):
			frappe.get_doc(
				{
					"doctype": "CX Failure Reason",
					"reason": reason,
					"forces_return": forces_return,
					"counts_as_attempt": counts,
				}
			).insert(ignore_permissions=True)


def create_service():
	if not frappe.db.exists("CX Service", "Standard"):
		frappe.get_doc(
			{
				"doctype": "CX Service",
				"service_name": "Standard",
				"code": "STD",
				"days_same_zone": 1,
				"days_other_zone": 3,
			}
		).insert(ignore_permissions=True)
	if not frappe.db.get_single_value("CourierX Settings", "default_service"):
		frappe.db.set_single_value("CourierX Settings", "default_service", "Standard")
	clear_cache()
