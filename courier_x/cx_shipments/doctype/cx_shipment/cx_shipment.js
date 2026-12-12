frappe.ui.form.on("CX Shipment", {
	setup(frm) {
		frm.set_query("origin_hub", () => ({ filters: { is_active: 1 } }));
	},
	merchant(frm) {
		if (!frm.doc.merchant) return;
		frappe.db.get_value("CX Merchant", frm.doc.merchant, ["pickup_hub"]).then(({ message }) => {
			if (message && message.pickup_hub && !frm.doc.origin_hub) frm.set_value("origin_hub", message.pickup_hub);
		});
	},
	refresh(frm) {
		if (frm.is_new()) return;
		const s = frm.doc.status;
		frm.add_custom_button(__("Shipping Label"), () => frappe.utils.print("CX Shipment", frm.doc.name, "CX Shipping Label"), __("View"));
		frm.add_custom_button(__("Tracking Page"), () => window.open(courier_x.track_url(frm.doc.awb)), __("View"));
		if (s === "Booked") {
			frm.add_custom_button(__("Cancel Shipment"), () =>
				frappe.prompt({ fieldname: "reason", fieldtype: "Data", label: __("Reason") }, (v) => frm.call("cancel_shipment", v).then(() => frm.reload_doc()))
			, __("Actions"));
		}
		if (frm.doc.is_return && ["At Hub", "Return to Origin"].includes(s)) {
			frm.add_custom_button(__("Hand Back to Sender"), () => frm.call("hand_back").then(() => frm.reload_doc())).addClass("btn-primary");
		}
		if (!["Delivered", "Returned", "Cancelled", "Lost", "Booked"].includes(s)) {
			frm.add_custom_button(__("Report Lost"), () =>
				frappe.prompt({ fieldname: "note", fieldtype: "Small Text", label: __("What happened") }, (v) => frm.call("mark_lost", v).then(() => frm.reload_doc()))
			, __("Actions"));
		}
		if (s === "Lost") {
			frm.add_custom_button(__("Found at a Hub"), () =>
				frappe.prompt({ fieldname: "hub", fieldtype: "Link", options: "CX Hub", label: __("Hub"), reqd: 1 }, (v) => frm.call("found", v).then(() => frm.reload_doc()))
			, __("Actions"));
		}
		frm.call("history").then((r) => {
			const e = courier_x.e;
			const rows = (r.message || [])
				.map((ev) => `<tr><td>${e(frappe.datetime.str_to_user(ev.event_time))}</td><td>${courier_x.pill(ev.status)}</td><td>${e(ev.hub || ev.location || "")}</td><td>${e(ev.note || "")}${ev.public ? "" : ` <span class="text-muted">(${__("internal")})</span>`}</td><td class="text-muted">${e(ev.recorded_by || "")}</td></tr>`)
				.join("");
			frm.dashboard.add_section(`<table class="table table-sm">${rows}</table>`, __("Tracking History"));
		});
		if (frm.doc.sla_status) frm.dashboard.set_headline_alert(`${__("SLA")}: ${courier_x.pill(frm.doc.sla_status)} · ${__("promised {0}", [frappe.datetime.str_to_user(frm.doc.promised_date)])}`);
	},
});
