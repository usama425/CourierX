frappe.listview_settings["CX Manifest"] = {
	add_fields: ["status"],
	get_indicator: (doc) => courier_x.indicator(doc.status),
};
