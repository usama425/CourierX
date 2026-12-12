"""Emails and bell notifications sent by CourierX."""

import secrets

import frappe
from frappe import _
from frappe.utils import cint, flt, get_url

from courier_x.utils.roles import FINANCE, MANAGER, OPS
from courier_x.utils.settings import brand_name, hash_token, setting, today


def users_with(*roles) -> list[str]:
	users = frappe.get_all(
		"Has Role", filters={"role": ["in", roles], "parenttype": "User"}, pluck="parent", distinct=True
	)
	return [
		u for u in users if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")
	]


def alert(users, subject: str, doctype: str, name: str) -> None:
	for user in dict.fromkeys(u for u in users if u):
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"subject": subject,
				"for_user": user,
				"type": "Alert",
				"document_type": doctype,
				"document_name": name,
			}
		).insert(ignore_permissions=True)


def already_alerted(doctype: str, name: str, subject: str) -> bool:
	return bool(
		frappe.db.exists(
			"Notification Log",
			{
				"document_type": doctype,
				"document_name": name,
				"subject": subject,
				"creation": [">=", today()],
			},
		)
	)


def send(recipients, subject: str, template: str, args: dict, reference=None) -> bool:
	recipients = [r for r in dict.fromkeys(recipients or []) if r]
	if not recipients:
		return False
	frappe.sendmail(
		recipients=recipients,
		subject=subject,
		template=template,
		args=dict(args, brand=brand_name()),
		reference_doctype=reference[0] if reference else None,
		reference_name=reference[1] if reference else None,
	)
	return True


def tracking_link(awb: str) -> str:
	return get_url(f"/track?awb={awb}")


def out_for_delivery(doc) -> None:
	"""Tell the receiver, with a one-time delivery code for COD parcels when settings ask for it."""
	otp = None
	if cint(setting("require_otp_for_cod")) and flt(doc.cod_amount) and doc.receiver_email:
		otp = f"{secrets.randbelow(10**6):06d}"
		doc.db_set("otp_hash", hash_token(otp), update_modified=False)
	if not (cint(setting("notify_receivers", 1)) and doc.receiver_email):
		return
	cod = (
		frappe.format_value(doc.cod_amount, {"fieldtype": "Currency", "options": doc.currency})
		if flt(doc.cod_amount)
		else None
	)
	send(
		[doc.receiver_email],
		_("Parcel {0} is out for delivery").format(doc.awb),
		"courier_x_out_for_delivery",
		{"doc": doc, "otp": otp, "cod": cod, "link": tracking_link(doc.awb)},
		reference=(doc.doctype, doc.name),
	)


def manifest_short(manifest, missing: list[str]) -> None:
	alert(
		users_with(MANAGER, OPS),
		_("Manifest {0} arrived {1} short: {2}").format(manifest.name, len(missing), ", ".join(missing[:5])),
		manifest.doctype,
		manifest.name,
	)


def remittance_sent(doc) -> None:
	email = frappe.db.get_value("CX Merchant", doc.merchant, "email")
	send(
		[email],
		_("COD remittance {0}").format(doc.name),
		"courier_x_remittance",
		{"doc": doc},
		reference=(doc.doctype, doc.name),
	)


def daily_alerts() -> dict:
	"""Late shipments, shipments not scanned for a while and riders holding cash."""
	from courier_x.utils.shipments import stuck

	ops = users_with(MANAGER, OPS)
	late = frappe.db.count(
		"CX Shipment", {"sla_status": "Late", "status": ["not in", ["Delivered", "Returned", "Cancelled"]]}
	)
	stuck_rows = stuck()
	if late or stuck_rows:
		subject = _("{0} late shipments and {1} not scanned recently").format(late, len(stuck_rows))
		if not frappe.db.exists("Notification Log", {"subject": subject, "creation": [">=", today()]}):
			for user in ops:
				frappe.get_doc(
					{
						"doctype": "Notification Log",
						"subject": subject,
						"for_user": user,
						"type": "Alert",
						"document_type": "CX Shipment",
					}
				).insert(ignore_permissions=True)
	riders = 0
	for r in frappe.get_all(
		"CX Rider",
		filters={"cod_in_hand": [">", 0]},
		fields=["name", "rider_name", "cod_in_hand", "currency"],
	):
		subject = _("{0} still holds {1} of COD").format(
			r.rider_name, frappe.format_value(r.cod_in_hand, {"fieldtype": "Currency", "options": r.currency})
		)
		if not already_alerted("CX Rider", r.name, subject):
			alert(users_with(MANAGER, FINANCE), subject, "CX Rider", r.name)
			riders += 1
	return {"late": late, "stuck": len(stuck_rows), "riders": riders}
