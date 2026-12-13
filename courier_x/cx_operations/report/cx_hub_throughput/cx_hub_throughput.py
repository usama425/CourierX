# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from courier_x.utils.reports import col, date_range


def execute(filters=None):
	"""Parcels each hub handled per day, from the tracking events."""
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	params = {"start": start, "end": end, "hub": filters.get("hub") or ""}
	cond = " and hub = %(hub)s" if filters.get("hub") else ""
	rows = frappe.db.sql(
		f"""select date(event_time) as day, hub,
			count(distinct case when status = 'At Hub' then shipment end) as inbound,
			count(distinct case when status = 'In Transit' then shipment end) as dispatched,
			count(distinct case when status = 'Out for Delivery' then shipment end) as out_for_delivery,
			count(distinct case when status = 'Return to Origin' then shipment end) as returns
		from `tabCX Tracking Event`
		where hub is not null and event_time >= %(start)s and event_time < %(end)s{cond}
		group by date(event_time), hub order by day desc, hub""",
		params,
		as_dict=True,
	)
	columns = [
		col("Day", "day", "Date", 100),
		col("Hub", "hub", "Link", 140, "CX Hub"),
		col("Inbound", "inbound", "Int", 85),
		col("Dispatched", "dispatched", "Int", 90),
		col("Out for Delivery", "out_for_delivery", "Int", 120),
		col("Returns", "returns", "Int", 80),
	]
	days = sorted({str(r.day) for r in rows})
	chart = None
	if days:
		inbound = dict.fromkeys(days, 0)
		for r in rows:
			inbound[str(r.day)] += r.inbound
		chart = {
			"data": {
				"labels": days,
				"datasets": [{"name": _("Inbound"), "values": [inbound[d] for d in days]}],
			},
			"type": "line",
			"colors": ["#4f46e5"],
		}
	return columns, rows, None, chart
