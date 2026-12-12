frappe.listview_settings["CX Delivery Run"] = {
	add_fields: ["status"],
	get_indicator: (doc) => courier_x.indicator(doc.status),
};
