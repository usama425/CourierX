frappe.ui.form.on("CX Rate Card", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Try a Weight"), () =>
			frappe.prompt(
				[
					{ fieldname: "weight", fieldtype: "Float", label: __("Chargeable Kg"), reqd: 1 },
					{ fieldname: "cod_amount", fieldtype: "Currency", label: __("COD") },
					{ fieldname: "declared_value", fieldtype: "Currency", label: __("Declared Value") },
					{ fieldname: "remote", fieldtype: "Check", label: __("Remote Area") },
				],
				(v) =>
					courier_x.call("quote", Object.assign({ service: frm.doc.service, from_zone: frm.doc.from_zone, to_zone: frm.doc.to_zone }, v)).then((q) => {
						const m = (x) => courier_x.money(x, frm.doc.currency);
						frappe.msgprint(
							`<table class="table table-sm">${[["Freight", q.freight], ["Fuel", q.fuel], ["COD Fee", q.cod_fee], ["Insurance", q.insurance], ["Remote Area Fee", q.remote_fee], ["Tax", q.tax], ["Total", q.total]]
								.map(([l, x]) => `<tr><td>${__(l)}</td><td class="text-right">${m(x)}</td></tr>`)
								.join("")}</table><div class="text-muted small">${__("Priced with card {0}", [courier_x.e(q.rate_card)])}</div>`,
							__("Quote")
						);
					}),
				__("Try a Weight")
			)
		);
	},
});
