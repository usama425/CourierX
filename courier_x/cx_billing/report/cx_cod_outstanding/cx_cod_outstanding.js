frappe.query_reports["CX COD Outstanding"] = {
	filters: [
		{ fieldname: "merchant", label: __("Merchant"), fieldtype: "Link", options: "CX Merchant" },
	],
};
