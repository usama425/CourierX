# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from courier_x.utils.lifecycle import first_attempt_rate
from courier_x.utils.reports import col, date_range


def execute(filters=None):
	"""Riders' runs in the period: stops, deliveries, failures, first-attempt success and cash."""
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	cond, params = "", {"start": start, "end": end}
	for k in ("hub", "rider"):
		if filters.get(k):
			cond += f" and r.{k} = %({k})s"
			params[k] = filters[k]
	rows = frappe.db.sql(
		f"""select r.rider, rd.rider_name, r.hub, count(distinct r.name) as runs, count(s.name) as stops,
			sum(s.result = 'Delivered') as delivered, sum(s.result = 'Failed') as failed,
			sum(case when s.result = 'Delivered' and coalesce(sh.attempts, 0) = 0 then 1 else 0 end) as first_time,
			coalesce(sum(case when s.result = 'Delivered' then s.cod_collected end), 0) as cod_collected
		from `tabCX Delivery Run` r
		join `tabCX Run Stop` s on s.parent = r.name and s.parenttype = 'CX Delivery Run'
		left join `tabCX Shipment` sh on sh.name = s.shipment
		left join `tabCX Rider` rd on rd.name = r.rider
		where r.run_date >= %(start)s and r.run_date < %(end)s{cond}
		group by r.rider, rd.rider_name, r.hub order by delivered desc""",
		params,
		as_dict=True,
	)
	for r in rows:
		done = (r.delivered or 0) + (r.failed or 0)
		r.success_pct = round(100 * (r.delivered or 0) / done, 1) if done else None
		r.first_attempt_pct = first_attempt_rate(r.first_time or 0, r.delivered or 0)
	columns = [
		col("Rider", "rider", "Link", 160, "CX Rider"),
		col("Name", "rider_name", "Data", 140),
		col("Hub", "hub", "Link", 110, "CX Hub"),
		col("Runs", "runs", "Int", 60),
		col("Stops", "stops", "Int", 65),
		col("Delivered", "delivered", "Int", 85),
		col("Failed", "failed", "Int", 70),
		col("Success %", "success_pct", "Percent", 90),
		col("First Attempt %", "first_attempt_pct", "Percent", 115),
		col("COD Collected", "cod_collected", "Currency", 120),
	]
	chart = {
		"data": {
			"labels": [r.rider_name or r.rider for r in rows[:15]],
			"datasets": [
				{"name": _("Delivered"), "values": [r.delivered or 0 for r in rows[:15]]},
				{"name": _("Failed"), "values": [r.failed or 0 for r in rows[:15]]},
			],
		},
		"type": "bar",
		"barOptions": {"stacked": 1},
		"colors": ["#4f46e5", "#ef4444"],
	}
	return columns, rows, None, chart if rows else None
