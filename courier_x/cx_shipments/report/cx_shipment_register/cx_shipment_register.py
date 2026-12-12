# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from courier_x.utils.reports import col, date_range


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	query = {"booked_at": ["between", [start, f"{frappe.utils.add_days(end, -1)} 23:59:59"]]}
	for k in ("merchant", "service", "status", "sla_status"):
		if filters.get(k):
			query[k] = filters[k]
	rows = frappe.get_all(
		"CX Shipment",
		filters=query,
		fields=[
			"name",
			"merchant",
			"reference",
			"service",
			"status",
			"sla_status",
			"booked_at",
			"promised_date",
			"delivered_at",
			"receiver_city",
			"destination_hub",
			"current_hub",
			"piece_count",
			"chargeable_weight",
			"cod_amount",
			"cod_collected",
			"total_charges",
			"attempts",
			"is_return",
			"currency",
		],
		order_by="booked_at desc",
	)
	columns = [
		col("AWB", "name", "Link", 130, "CX Shipment"),
		col("Merchant", "merchant", "Link", 140, "CX Merchant"),
		col("Reference", "reference", "Data", 100),
		col("Service", "service", "Link", 90, "CX Service"),
		col("Status", "status", "Data", 115),
		col("SLA", "sla_status", "Data", 75),
		col("Booked", "booked_at", "Datetime", 145),
		col("Promised", "promised_date", "Date", 95),
		col("Delivered", "delivered_at", "Datetime", 145),
		col("To", "receiver_city", "Data", 100),
		col("Delivering Hub", "destination_hub", "Link", 110, "CX Hub"),
		col("Now At", "current_hub", "Link", 110, "CX Hub"),
		col("Pieces", "piece_count", "Int", 60),
		col("Kg", "chargeable_weight", "Float", 70),
		col("COD", "cod_amount", "Currency", 95, "currency"),
		col("Collected", "cod_collected", "Currency", 95, "currency"),
		col("Charges", "total_charges", "Currency", 95, "currency"),
		col("Attempts", "attempts", "Int", 70),
		col("Returning", "is_return", "Check", 80),
		col("Currency", "currency", "Link", 70, "Currency"),
	]
	delivered = [r for r in rows if r.status == "Delivered"]
	summary = [
		{"label": _("Shipments"), "value": len(rows), "indicator": "blue"},
		{"label": _("Delivered"), "value": len(delivered), "indicator": "green"},
		{"label": _("Late"), "value": sum(1 for r in rows if r.sla_status == "Late"), "indicator": "red"},
		{
			"label": _("Returning or returned"),
			"value": sum(1 for r in rows if r.is_return),
			"indicator": "orange",
		},
	]
	return columns, rows, None, None, summary
