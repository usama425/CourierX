"""COD remittances to merchants and billing statements for shipping charges."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate

from courier_x.utils import reconcile
from courier_x.utils.settings import default_currency, today


def refresh_merchant_balance(merchant: str) -> None:
	owed = frappe.db.sql(
		"""select coalesce(sum(cod_collected), 0) from `tabCX Shipment`
		where merchant = %s and status = 'Delivered' and cod_collected > 0 and coalesce(cod_remittance, '') = ''""",
		merchant,
	)[0][0]
	frappe.db.set_value("CX Merchant", merchant, "cod_payable", flt(owed), update_modified=False)


def remittance_lines(merchant: str, up_to) -> list[dict]:
	"""Delivered COD parcels not yet remitted whose cash the rider has handed in."""
	deduct = cint(frappe.db.get_value("CX Merchant", merchant, "deduct_charges"))
	rows = frappe.db.sql(
		"""select s.name as shipment, s.awb, date(s.delivered_at) as delivered_on, s.cod_collected,
			s.total_charges, s.billing_statement
		from `tabCX Shipment` s join `tabCX Delivery Run` r on r.name = s.delivery_run
		where s.merchant = %(m)s and s.status = 'Delivered' and s.cod_collected > 0
			and coalesce(s.cod_remittance, '') = '' and r.cash_handed_in = 1 and date(s.delivered_at) <= %(up_to)s
		order by s.delivered_at""",
		{"m": merchant, "up_to": getdate(up_to)},
		as_dict=True,
	)
	for r in rows:
		r.charges = flt(r.total_charges) if deduct and not r.billing_statement else 0
	return rows


def fill_remittance(doc) -> None:
	if doc.docstatus == 0 and not doc.lines:
		for r in remittance_lines(doc.merchant, doc.up_to):
			doc.append(
				"lines", {k: r[k] for k in ("shipment", "awb", "delivered_on", "cod_collected", "charges")}
			)
	if not doc.lines:
		frappe.throw(
			_("{0} has no handed-in COD to remit up to {1}.").format(
				doc.merchant, frappe.format_value(doc.up_to, {"fieldtype": "Date"})
			)
		)
	total = reconcile.remittance(
		[{"cod_collected": r.cod_collected, "charges": r.charges} for r in doc.lines]
	)
	doc.collected, doc.charges, doc.payable = total["collected"], total["charges"], total["payable"]
	doc.currency = doc.currency or default_currency()


def submit_remittance(doc) -> None:
	for r in doc.lines:
		taken = frappe.db.get_value("CX Shipment", r.shipment, "cod_remittance")
		if taken and taken != doc.name:
			frappe.throw(_("{0} is already on remittance {1}.").format(r.shipment, taken))
		frappe.db.set_value(
			"CX Shipment",
			r.shipment,
			{"cod_remittance": doc.name, "charges_deducted": 1 if flt(r.charges) else 0},
			update_modified=False,
		)
	refresh_merchant_balance(doc.merchant)


def cancel_remittance(doc) -> None:
	for r in doc.lines:
		frappe.db.set_value(
			"CX Shipment", r.shipment, {"cod_remittance": None, "charges_deducted": 0}, update_modified=False
		)
	refresh_merchant_balance(doc.merchant)


def statement_lines(merchant: str, from_date, to_date) -> list[dict]:
	return frappe.db.sql(
		"""select name as shipment, awb, date(booked_at) as booked_on, chargeable_weight, total_charges as amount, tax
		from `tabCX Shipment`
		where merchant = %(m)s and status != 'Cancelled' and coalesce(billing_statement, '') = '' and charges_deducted = 0
			and date(booked_at) between %(f)s and %(t)s
		order by booked_at""",
		{"m": merchant, "f": getdate(from_date), "t": getdate(to_date)},
		as_dict=True,
	)


def fill_statement(doc) -> None:
	if getdate(doc.from_date) > getdate(doc.to_date):
		frappe.throw(_("The start date is after the end date."))
	if doc.docstatus == 0 and not doc.lines:
		for r in statement_lines(doc.merchant, doc.from_date, doc.to_date):
			doc.append(
				"lines", {k: r[k] for k in ("shipment", "awb", "booked_on", "chargeable_weight", "amount")}
			)
	if not doc.lines:
		frappe.throw(_("{0} has no unbilled shipments in this period.").format(doc.merchant))
	names = [r.shipment for r in doc.lines]
	doc.tax = round(
		sum(flt(t) for t in frappe.get_all("CX Shipment", filters={"name": ["in", names]}, pluck="tax")), 2
	)
	doc.total = round(sum(flt(r.amount) for r in doc.lines), 2)
	doc.shipment_count = len(doc.lines)
	doc.currency = doc.currency or default_currency()


def submit_statement(doc) -> None:
	for r in doc.lines:
		taken, deducted = frappe.db.get_value(
			"CX Shipment", r.shipment, ["billing_statement", "charges_deducted"]
		)
		if (taken and taken != doc.name) or cint(deducted):
			frappe.throw(_("{0} has already been billed or settled.").format(r.shipment))
		frappe.db.set_value("CX Shipment", r.shipment, "billing_statement", doc.name, update_modified=False)
	from courier_x.utils import erpnext

	erpnext.statement_invoice(doc)


def cancel_statement(doc) -> None:
	for r in doc.lines:
		frappe.db.set_value("CX Shipment", r.shipment, "billing_statement", None, update_modified=False)


def due_remittances() -> list[str]:
	"""Daily: draft a remittance for each merchant whose cycle has come round and who has COD to remit."""
	made = []
	day = today()
	for m in frappe.get_all(
		"CX Merchant", filters={"is_active": 1, "cod_payable": [">", 0]}, fields=["name", "cod_cycle_days"]
	):
		last = frappe.db.sql(
			"select max(remittance_date) from `tabCX COD Remittance` where merchant = %s and docstatus < 2",
			m.name,
		)[0][0]
		if last and getdate(add_days(last, cint(m.cod_cycle_days) or 7)) > day:
			continue
		if frappe.db.exists("CX COD Remittance", {"merchant": m.name, "docstatus": 0}):
			continue
		if not remittance_lines(m.name, day):
			continue
		doc = frappe.get_doc(
			{"doctype": "CX COD Remittance", "merchant": m.name, "remittance_date": day, "up_to": day}
		)
		doc.insert(ignore_permissions=True)
		made.append(doc.name)
	return made
