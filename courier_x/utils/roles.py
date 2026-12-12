"""CourierX roles and the checks every endpoint makes."""

import frappe
from frappe import _

MANAGER = "CX Manager"
OPS = "CX Operations"
HUB = "CX Hub Staff"
RIDER = "CX Rider"
FINANCE = "CX Finance"
STAFF = (MANAGER, OPS, HUB, FINANCE)

# (role, desk access)
ROLES = [(MANAGER, 1), (OPS, 1), (HUB, 1), (RIDER, 1), (FINANCE, 1)]


def roles(user: str | None = None) -> set[str]:
	return set(frappe.get_roles(user or frappe.session.user))


def has_any(*wanted, user: str | None = None) -> bool:
	mine = roles(user)
	return "System Manager" in mine or bool(mine & set(wanted))


def require(*wanted) -> None:
	if not has_any(*wanted):
		frappe.throw(
			_("You need one of these roles: {0}.").format(", ".join(_(r) for r in wanted)),
			frappe.PermissionError,
		)


def require_ops() -> None:
	require(MANAGER, OPS)


def require_hub() -> None:
	require(MANAGER, OPS, HUB)


def require_finance() -> None:
	require(MANAGER, FINANCE)


def require_manager() -> None:
	require(MANAGER)


def has_app_permission() -> bool:
	return has_any(*STAFF, RIDER)
