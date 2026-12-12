# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import date_diff, getdate

from courier_x.utils.reports import col, date_range


def execute(filters=None):
	"""Delivered shipments booked in the period: how many came on time and how long they took."""
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	query = {
		"booked_at": ["between", [start, f"{frappe.utils.add_days(end, -1)} 23:59:59"]],
		"status": "Delivered",
	}
	for k in ("merchant", "service"):
		if filters.get(k):
			query[k] = filters[k]
	by = filters.get("group_by") or "Service and Zone"
	groups: dict = {}
	for s in frappe.get_all(
		"CX Shipment",
		filters=query,
		fields=[
			"service",
			"destination_zone",
			"merchant",
			"destination_hub",
			"booked_at",
			"delivered_at",
			"promised_date",
			"attempts",
		],
	):
		if by == "Merchant":
			key = (s.merchant, "")
		elif by == "Delivering Hub":
			key = (s.destination_hub or _("Not set"), "")
		else:
			key = (s.service, s.destination_zone or _("No zone"))
		g = groups.setdefault(
			key,
			{"group": key[0], "zone": key[1], "delivered": 0, "on_time": 0, "first_attempt": 0, "days": 0},
		)
		g["delivered"] += 1
		g["on_time"] += 1 if s.promised_date and getdate(s.delivered_at) <= getdate(s.promised_date) else 0
		g["first_attempt"] += 1 if not s.attempts else 0
		g["days"] += date_diff(getdate(s.delivered_at), getdate(s.booked_at))
	rows = []
	for g in groups.values():
		g["late"] = g["delivered"] - g["on_time"]
		g["on_time_pct"] = round(100 * g["on_time"] / g["delivered"], 1)
		g["first_attempt_pct"] = round(100 * g["first_attempt"] / g["delivered"], 1)
		g["avg_days"] = round(g.pop("days") / g["delivered"], 1)
		rows.append(g)
	rows.sort(key=lambda r: r["on_time_pct"])
	label = {"Merchant": "Merchant", "Delivering Hub": "Delivering Hub"}.get(by, "Service")
	columns = [col(label, "group", "Data", 160)]
	if by == "Service and Zone":
		columns.append(col("Zone", "zone", "Data", 120))
	columns += [
		col("Delivered", "delivered", "Int", 85),
		col("On Time", "on_time", "Int", 80),
		col("Late", "late", "Int", 70),
		col("On Time %", "on_time_pct", "Percent", 95),
		col("First Attempt %", "first_attempt_pct", "Percent", 115),
		col("Average Days", "avg_days", "Float", 100),
	]
	total = sum(r["delivered"] for r in rows)
	summary = [
		{"label": _("Delivered"), "value": total, "indicator": "blue"},
		{
			"label": _("On time"),
			"value": f"{round(100 * sum(r['on_time'] for r in rows) / total, 1)}%" if total else "-",
			"indicator": "green",
		},
	]
	return columns, rows, None, None, summary
