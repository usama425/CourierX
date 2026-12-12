frappe.ui.form.on("CX Pickup Request", {
	refresh(frm) {
		if (frm.is_new() || !["Pending", "Assigned"].includes(frm.doc.status)) return;
		frm.add_custom_button(__("Scan Parcel"), () =>
			frappe.prompt({ fieldname: "awb", fieldtype: "Data", label: __("AWB"), reqd: 1 }, (v) =>
				frm.call("scan", v).then((r) => {
					frappe.show_alert({ message: __("{0} collected", [r.message.awb]), indicator: "green" });
					frm.reload_doc();
				})
			)
		);
		frm.add_custom_button(__("Pickup Done"), () => frm.call("complete").then(() => frm.reload_doc())).addClass("btn-primary");
		frm.add_custom_button(__("Cancel Pickup"), () => frm.call("cancel_pickup").then(() => frm.reload_doc()), __("Actions"));
	},
});
