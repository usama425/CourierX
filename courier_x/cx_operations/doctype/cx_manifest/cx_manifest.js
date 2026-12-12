frappe.ui.form.on("CX Manifest", {
	refresh(frm) {
		if (frm.is_new()) return;
		const s = frm.doc.status;
		const station = (mode, hub) => () => {
			frappe.route_options = { hub, mode, target: frm.doc.name };
			frappe.set_route("cx-scan-station");
		};
		if (s === "Open") {
			frm.add_custom_button(__("Load by Scanning"), station("Load Manifest", frm.doc.from_hub));
			if ((frm.doc.items || []).length) frm.add_custom_button(__("Dispatch"), () => frm.call("dispatch").then(() => frm.reload_doc())).addClass("btn-primary");
		}
		if (s === "Dispatched") {
			frm.add_custom_button(__("Receive by Scanning"), station("Receive Manifest", frm.doc.to_hub)).addClass("btn-primary");
			frm.add_custom_button(__("Finish Receiving"), () =>
				frappe.confirm(__("Everything not scanned will be marked missing. Continue?"), () => frm.call("close_receiving").then(() => frm.reload_doc()))
			);
		}
		frm.add_custom_button(__("Manifest Sheet"), () => frappe.utils.print("CX Manifest", frm.doc.name, "CX Manifest Sheet"), __("View"));
	},
});
