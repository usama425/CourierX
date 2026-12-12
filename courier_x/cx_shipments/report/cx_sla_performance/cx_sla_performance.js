frappe.query_reports["CX SLA Performance"] = {
	filters: [
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1 },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "merchant", label: __("Merchant"), fieldtype: "Link", options: "CX Merchant" },
		{ fieldname: "service", label: __("Service"), fieldtype: "Link", options: "CX Service" },
		{ fieldname: "group_by", label: __("Group By"), fieldtype: "Select", options: "Service and Zone\nMerchant\nDelivering Hub", default: "Service and Zone" },
	],
};
