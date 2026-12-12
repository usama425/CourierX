frappe.ui.form.on("CX Delivery Run", {
	setup(frm) {
		frm.set_query("rider", () => ({ filters: { is_active: 1, hub: frm.doc.hub || undefined } }));
	},
	refresh(frm) {
		if (frm.is_new()) return;
		const s = frm.doc.status;
		if (s === "Planned") {
			frm.add_custom_button(__("Load by Scanning"), () => {
				frappe.route_options = { hub: frm.doc.hub, mode: "Load Run", target: frm.doc.name };
				frappe.set_route("cx-scan-station");
			});
			frm.add_custom_button(__("Order Stops by Route"), () => frm.call("optimise").then(() => frm.reload_doc()));
			if ((frm.doc.stops || []).length) frm.add_custom_button(__("Start Run"), () => frm.call("start").then(() => frm.reload_doc())).addClass("btn-primary");
		}
		if (s === "In Progress") {
			frm.add_custom_button(__("Rider App"), () => frappe.set_route("cx-rider"));
			frm.add_custom_button(__("Complete Run"), () => frm.call("complete").then(() => frm.reload_doc())).addClass("btn-primary");
		}
		if (s === "Completed" && !frm.doc.cash_handed_in && frm.doc.cod_collected) {
			frm.add_custom_button(__("COD Handed In"), () =>
				frappe.confirm(__("Confirm the rider handed in {0}?", [courier_x.money(frm.doc.cod_collected, frm.doc.currency)]), () => frm.call("hand_in_cash").then(() => frm.reload_doc()))
			).addClass("btn-primary");
		}
		frm.add_custom_button(__("Run Sheet"), () => frappe.utils.print("CX Delivery Run", frm.doc.name, "CX Delivery Run Sheet"), __("View"));
	},
});
