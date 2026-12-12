# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from courier_x.utils.reports import col, date_range


def execute(filters=None):
	"""Why deliveries failed, and how many of those parcels went back to the sender."""
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	params = {"start": start, "end": end, "hub": filters.get("hub") or ""}
	cond = " and r.hub = %(hub)s" if filters.get("hub") else ""
	rows = frappe.db.sql(
		f"""select s.failure_reason as reason, count(*) as failures, count(distinct s.shipment) as shipments,
			sum(sh.is_return) as returned
		from `tabCX Run Stop` s join `tabCX Delivery Run` r on r.name = s.parent and s.parenttype = 'CX Delivery Run'
		left join `tabCX Shipment` sh on sh.name = s.shipment
		where s.result = 'Failed' and r.run_date >= %(start)s and r.run_date < %(end)s{cond}
		group by s.failure_reason order by failures desc""",
		params,
		as_dict=True,
	)
	total = sum(r.failures for r in rows)
	for r in rows:
		r.share = round(100 * r.failures / total, 1) if total else 0
		r.forces_return = (
			frappe.db.get_value("CX Failure Reason", r.reason, "forces_return") if r.reason else 0
		)
	columns = [
		col("Reason", "reason", "Link", 220, "CX Failure Reason"),
		col("Failures", "failures", "Int", 85),
		col("Share %", "share", "Percent", 85),
		col("Parcels", "shipments", "Int", 75),
		col("Now Returning", "returned", "Int", 110),
		col("Returns at Once", "forces_return", "Check", 115),
	]
	chart = {
		"data": {
			"labels": [r.reason or _("Not given") for r in rows],
			"datasets": [{"name": _("Failures"), "values": [r.failures for r in rows]}],
		},
		"type": "donut",
	}
	return columns, rows, None, chart if rows else None
