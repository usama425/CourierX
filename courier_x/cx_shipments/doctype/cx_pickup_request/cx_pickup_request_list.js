frappe.listview_settings["CX Pickup Request"] = {
	add_fields: ["status"],
	get_indicator: (doc) => courier_x.indicator(doc.status),
};
