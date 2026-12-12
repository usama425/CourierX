# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from courier_x.utils.reports import col, date_range


def execute(filters=None):
	"""Charges per merchant for shipments booked in the period, and how much is billed or settled."""
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	params = {"start": start, "end": end, "merchant": filters.get("merchant") or ""}
	cond = " and merchant = %(merchant)s" if filters.get("merchant") else ""
	rows = frappe.db.sql(
		f"""select merchant, count(*) as shipments, sum(chargeable_weight) as weight, sum(freight) as freight,
			sum(surcharges) as surcharges, sum(tax) as tax, sum(total_charges) as total,
			sum(case when coalesce(billing_statement, '') != '' then total_charges else 0 end) as billed,
			sum(case when charges_deducted = 1 then total_charges else 0 end) as deducted
		from `tabCX Shipment`
		where status != 'Cancelled' and booked_at >= %(start)s and booked_at < %(end)s{cond}
		group by merchant order by total desc""",
		params,
		as_dict=True,
	)
	for r in rows:
		r.unbilled = round((r.total or 0) - (r.billed or 0) - (r.deducted or 0), 2)
		r.per_kg = round((r.freight or 0) / r.weight, 2) if r.weight else None
	columns = [
		col("Merchant", "merchant", "Link", 180, "CX Merchant"),
		col("Shipments", "shipments", "Int", 85),
		col("Kg", "weight", "Float", 80),
		col("Freight", "freight", "Currency", 105),
		col("Surcharges", "surcharges", "Currency", 105),
		col("Tax", "tax", "Currency", 90),
		col("Total", "total", "Currency", 110),
		col("Freight per Kg", "per_kg", "Currency", 105),
		col("Billed", "billed", "Currency", 105),
		col("Deducted from COD", "deducted", "Currency", 135),
		col("Not Billed Yet", "unbilled", "Currency", 115),
	]
	chart = {
		"data": {
			"labels": [r.merchant for r in rows[:12]],
			"datasets": [{"name": _("Total"), "values": [r.total or 0 for r in rows[:12]]}],
		},
		"type": "bar",
		"colors": ["#4f46e5"],
	}
	return columns, rows, None, chart if rows else None
