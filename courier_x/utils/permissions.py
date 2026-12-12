"""Riders see only their own runs, pickups and the shipments on them."""

import frappe

from courier_x.utils.roles import FINANCE, HUB, MANAGER, OPS, RIDER

STAFF = {"System Manager", MANAGER, OPS, HUB, FINANCE}


def rider_only(user: str | None = None) -> str | None:
	"""The rider record of a user who is a rider and nothing more, else None."""
	user = user or frappe.session.user
	if user == "Administrator":
		return None
	roles = set(frappe.get_roles(user))
	if RIDER not in roles or roles & STAFF:
		return None
	return frappe.db.get_value("CX Rider", {"user": user}, "name") or "-"


def run_query(user=None):
	rider = rider_only(user)
	return f"`tabCX Delivery Run`.rider = {frappe.db.escape(rider)}" if rider else ""


def pickup_query(user=None):
	rider = rider_only(user)
	return f"`tabCX Pickup Request`.rider = {frappe.db.escape(rider)}" if rider else ""


def shipment_query(user=None):
	rider = rider_only(user)
	if not rider:
		return ""
	return (
		"`tabCX Shipment`.delivery_run in (select name from `tabCX Delivery Run` where rider = {0})".format(
			frappe.db.escape(rider)
		)
	)


def has_run_permission(doc, ptype=None, user=None):
	rider = rider_only(user)
	return True if not rider else doc.rider == rider


def has_pickup_permission(doc, ptype=None, user=None):
	rider = rider_only(user)
	return True if not rider else doc.rider == rider


def has_shipment_permission(doc, ptype=None, user=None):
	rider = rider_only(user)
	if not rider:
		return True
	return (
		bool(doc.delivery_run) and frappe.db.get_value("CX Delivery Run", doc.delivery_run, "rider") == rider
	)
