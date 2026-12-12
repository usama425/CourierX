frappe.listview_settings["CX Shipment"] = {
	add_fields: ["status", "sla_status", "is_return"],
	get_indicator(doc) {
		if (doc.is_return && !["Returned", "Cancelled"].includes(doc.status)) return [__("Returning"), "orange", "is_return,=,1"];
		if (doc.sla_status === "Late" && !["Delivered", "Returned", "Cancelled"].includes(doc.status)) return [__("Late"), "red", "sla_status,=,Late"];
		return courier_x.indicator(doc.status);
	},
	onload(list) {
		list.page.add_inner_button(__("Scan Station"), () => frappe.set_route("cx-scan-station"));
	},
};
