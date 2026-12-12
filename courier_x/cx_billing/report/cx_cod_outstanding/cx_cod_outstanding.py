# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from courier_x.utils.reports import col


def execute(filters=None):
	"""COD collected but not yet paid to merchants: still with riders, or handed in and ready to remit."""
	filters = frappe._dict(filters or {})
	params = {"merchant": filters.get("merchant") or ""}
	cond = " and s.merchant = %(merchant)s" if filters.get("merchant") else ""
	rows = frappe.db.sql(
		f"""select s.merchant, count(*) as parcels, sum(s.cod_collected) as collected,
			sum(case when coalesce(r.cash_handed_in, 0) = 0 then s.cod_collected else 0 end) as with_riders,
			sum(case when r.cash_handed_in = 1 then s.cod_collected else 0 end) as ready,
			min(date(s.delivered_at)) as oldest
		from `tabCX Shipment` s left join `tabCX Delivery Run` r on r.name = s.delivery_run
		where s.status = 'Delivered' and s.cod_collected > 0 and coalesce(s.cod_remittance, '') = ''{cond}
		group by s.merchant order by collected desc""",
		params,
		as_dict=True,
	)
	for r in rows:
		r.cycle_days = frappe.db.get_value("CX Merchant", r.merchant, "cod_cycle_days")
		r.age_days = frappe.utils.date_diff(frappe.utils.nowdate(), r.oldest) if r.oldest else 0
	columns = [
		col("Merchant", "merchant", "Link", 180, "CX Merchant"),
		col("Parcels", "parcels", "Int", 75),
		col("Collected", "collected", "Currency", 120),
		col("With Riders", "with_riders", "Currency", 120),
		col("Ready to Remit", "ready", "Currency", 120),
		col("Oldest Delivery", "oldest", "Date", 115),
		col("Age (days)", "age_days", "Int", 85),
		col("Cycle (days)", "cycle_days", "Int", 90),
	]
	summary = [
		{
			"label": _("Owed to merchants"),
			"value": sum(r.collected or 0 for r in rows),
			"datatype": "Currency",
			"indicator": "blue",
		},
		{
			"label": _("Still with riders"),
			"value": sum(r.with_riders or 0 for r in rows),
			"datatype": "Currency",
			"indicator": "orange",
		},
	]
	return columns, rows, None, None, summary
