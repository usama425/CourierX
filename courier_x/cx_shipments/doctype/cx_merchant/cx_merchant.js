frappe.ui.form.on("CX Merchant", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("New Shipment"), () => frappe.new_doc("CX Shipment", { merchant: frm.doc.name }), __("Create"));
		frm.add_custom_button(__("Pickup Request"), () => frappe.new_doc("CX Pickup Request", { merchant: frm.doc.name }), __("Create"));
		frm.add_custom_button(__("COD Remittance"), () => frappe.new_doc("CX COD Remittance", { merchant: frm.doc.name }), __("Create"));
		frm.add_custom_button(__("Billing Statement"), () => frappe.new_doc("CX Billing Statement", { merchant: frm.doc.name }), __("Create"));
		frm.add_custom_button(__("Generate API Key"), () =>
			frappe.confirm(__("A new key replaces the old one, which stops working. Continue?"), () =>
				frm.call("generate_api_key").then((r) => {
					frm.reload_doc();
					frappe.msgprint({
						title: __("API Key"),
						message: `<p>${__("Copy it now: it is not shown again.")}</p><pre style="user-select:all">${courier_x.e(r.message)}</pre><p class="text-muted">${__("Send it in the X-CourierX-Key header.")}</p>`,
					});
				})
			)
		, __("API"));
		if (frm.doc.api_key_hint) frm.add_custom_button(__("Revoke API Key"), () => frm.call("revoke_api_key").then(() => frm.reload_doc()), __("API"));
	},
});
