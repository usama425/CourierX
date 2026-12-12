frappe.query_reports["CX Merchant Revenue"] = {
	filters: [
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1 },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "merchant", label: __("Merchant"), fieldtype: "Link", options: "CX Merchant" },
	],
};
