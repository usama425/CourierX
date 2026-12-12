frappe.query_reports["CX Delivery Performance"] = {
	filters: [
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1 },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "hub", label: __("Hub"), fieldtype: "Link", options: "CX Hub" },
		{ fieldname: "rider", label: __("Rider"), fieldtype: "Link", options: "CX Rider" },
	],
};
