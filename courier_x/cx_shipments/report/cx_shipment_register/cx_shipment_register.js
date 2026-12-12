frappe.query_reports["CX Shipment Register"] = {
	filters: [
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1 },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "merchant", label: __("Merchant"), fieldtype: "Link", options: "CX Merchant" },
		{ fieldname: "service", label: __("Service"), fieldtype: "Link", options: "CX Service" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nBooked\nPicked Up\nAt Hub\nIn Transit\nOut for Delivery\nDelivered\nFailed Attempt\nReturn to Origin\nReturned\nCancelled\nLost" },
		{ fieldname: "sla_status", label: __("SLA"), fieldtype: "Select", options: "\nOn Time\nAt Risk\nLate" },
	],
};
