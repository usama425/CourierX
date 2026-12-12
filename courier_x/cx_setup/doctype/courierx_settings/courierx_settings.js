frappe.ui.form.on("CourierX Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Load Demo Data"), () =>
			frappe.confirm(__("Create demo zones, hubs, rate cards, merchants, riders and two weeks of shipments moved through pickups, manifests and delivery runs?"), () =>
				frappe.call({ method: "courier_x.api.load_demo", freeze: true, freeze_message: __("Creating demo data...") }).then((r) => frappe.msgprint(r.message))
			)
		);
		frm.add_custom_button(__("Run Scheduled Checks Now"), () => frappe.call({ method: "courier_x.api.run_checks", freeze: true }).then(() => frappe.show_alert({ message: __("Done"), indicator: "green" })));
		frm.add_custom_button(__("Tracking Page"), () => window.open("/track"));
	},
});
