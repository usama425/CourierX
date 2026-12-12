frappe.ui.form.on("CX Billing Statement", {
	refresh(frm) {
		if (frm.doc.docstatus === 0 && !frm.is_new()) {
			frm.add_custom_button(__("Reload Shipments"), () => {
				frm.clear_table("lines");
				frm.save();
			});
		}
	},
});
