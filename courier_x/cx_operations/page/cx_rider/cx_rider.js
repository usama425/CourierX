frappe.pages["cx-rider"].on_page_load = (wrapper) => {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Rider App"), single_column: true });
	wrapper.app = new courier_x.RiderApp(page);
};

frappe.pages["cx-rider"].on_page_show = (wrapper) => wrapper.app && wrapper.app.load();

courier_x.RiderApp = class RiderApp {
	constructor(page) {
		this.page = page;
		page.set_secondary_action(__("Refresh"), () => this.load(), "refresh");
		this.$root = $(`<div class="cx-rider"></div>`).appendTo(page.main);
	}

	load() {
		courier_x.call("rider_today").then((d) => {
			this.data = d;
			this.render();
		});
	}

	run_call(run, method, args) {
		return courier_x.doc_call("CX Delivery Run", run, method, args).then((r) => {
			this.load();
			return r;
		});
	}

	render() {
		const d = this.data;
		const e = courier_x.e;
		if (!d.rider) {
			this.$root.html(`<div class="cx-card">${__("Your user is not set up as a rider. Ask the operations team to add you as a CX Rider.")}</div>`);
			return;
		}
		const cash = d.cash && d.cash.cod_in_hand ? `<div class="cx-card">${__("COD in hand")}: <span class="cx-cod">${courier_x.money(d.cash.cod_in_hand, d.cash.currency)}</span></div>` : "";
		const pickups = d.pickups
			.map(
				(p) => `<div class="cx-card">
					<div><strong>${__("Pickup")}: ${e(p.merchant)}</strong> · ${e(__(p.window))}</div>
					<div class="text-muted">${e(p.address || "")}</div>
					<div>${__("{0} of {1} collected", [p.collected_pieces || 0, p.expected_pieces || "?"])}</div>
					<button class="btn btn-default btn-lg cx-pscan" data-p="${e(p.name)}">${__("Scan Parcels")}</button>
					<button class="btn btn-primary btn-lg cx-pdone" data-p="${e(p.name)}">${__("Pickup Done")}</button>
				</div>`
			)
			.join("");
		const runs = d.runs
			.map((run) => {
				const stops = run.stops
					.map((s) => {
						const pending = s.result === "Pending" && run.status === "In Progress";
						return `<div class="cx-stop">
							<div><span class="text-muted">${s.sequence}.</span> <span class="cx-awb">${e(s.awb)}</span> ${courier_x.pill(s.result)}</div>
							<div><strong>${e(s.receiver_name)}</strong>${s.piece_count > 1 ? ` · ${__("{0} pieces", [s.piece_count])}` : ""}</div>
							<div class="text-muted">${e(s.receiver_address || "")}, ${e(s.receiver_city || "")}</div>
							${s.cod_amount ? `<div class="cx-cod">${__("Collect")} ${courier_x.money(s.cod_amount, run.currency)}</div>` : ""}
							<div style="margin-top:6px">
								${s.receiver_phone ? `<a class="btn btn-sm btn-default" href="tel:${e(s.receiver_phone)}">${__("Call")}</a>` : ""}
								<a class="btn btn-sm btn-default" target="_blank" rel="noopener" href="${courier_x.map_url(s)}">${__("Map")}</a>
								${pending ? `<button class="btn btn-sm btn-primary cx-deliver" data-r="${e(run.name)}" data-s="${e(s.name)}">${__("Delivered")}</button>
								<button class="btn btn-sm btn-danger cx-fail" data-r="${e(run.name)}" data-s="${e(s.name)}">${__("Failed")}</button>` : ""}
							</div>
						</div>`;
					})
					.join("");
				const left = run.stops.filter((s) => s.result === "Pending").length;
				return `<div class="cx-card">
					<div><strong>${courier_x.link("CX Delivery Run", run.name)}</strong> ${courier_x.pill(run.status)}</div>
					<div class="text-muted">${__("{0} delivered, {1} failed, {2} to go", [run.delivered || 0, run.failed || 0, left])} · ${__("COD")} ${courier_x.money(run.cod_collected, run.currency)} / ${courier_x.money(run.cod_expected, run.currency)}</div>
					${run.status === "Planned" ? `<button class="btn btn-primary btn-lg cx-start" data-r="${e(run.name)}">${__("Start Run")}</button>` : ""}
					${stops}
					${run.status === "In Progress" && !left ? `<button class="btn btn-primary btn-lg cx-complete" data-r="${e(run.name)}">${__("Back at the Hub: Complete Run")}</button>` : ""}
				</div>`;
			})
			.join("");
		this.$root.html(cash + pickups + (runs || `<div class="cx-card">${__("No runs for you right now.")}</div>`));
		const stop = (r, s) => this.data.runs.find((x) => x.name === r).stops.find((x) => x.name === s);
		this.$root.find(".cx-start").on("click", (ev) => this.run_call($(ev.currentTarget).data("r"), "start"));
		this.$root.find(".cx-complete").on("click", (ev) => this.run_call($(ev.currentTarget).data("r"), "complete"));
		this.$root.find(".cx-deliver").on("click", (ev) => {
			const $b = $(ev.currentTarget);
			this.deliver($b.data("r"), stop($b.data("r"), $b.data("s")));
		});
		this.$root.find(".cx-fail").on("click", (ev) => {
			const $b = $(ev.currentTarget);
			this.fail($b.data("r"), stop($b.data("r"), $b.data("s")));
		});
		this.$root.find(".cx-pscan").on("click", (ev) => this.pickup_scan($(ev.currentTarget).data("p")));
		this.$root.find(".cx-pdone").on("click", (ev) =>
			courier_x.doc_call("CX Pickup Request", $(ev.currentTarget).data("p"), "complete").then(() => this.load())
		);
	}

	deliver(run, s) {
		const run_doc = this.data.runs.find((x) => x.name === run);
		const d = new frappe.ui.Dialog({
			title: __("Deliver {0}", [s.awb]),
			fields: [
				{ fieldname: "received_by", fieldtype: "Data", label: __("Received By"), reqd: 1, default: s.receiver_name },
				{ fieldname: "cod_collected", fieldtype: "Currency", label: __("Cash Collected"), options: run_doc.currency, default: s.cod_amount, hidden: !s.cod_amount, read_only: 1 },
				{ fieldname: "cod_confirm", fieldtype: "Check", label: __("I have collected {0} in cash", [courier_x.money(s.cod_amount, run_doc.currency)]), hidden: !s.cod_amount },
				{ fieldname: "otp", fieldtype: "Data", label: __("Delivery Code from the Receiver"), hidden: !s.needs_otp, reqd: s.needs_otp ? 1 : 0 },
				{ fieldname: "pod_photo", fieldtype: "Attach Image", label: __("Photo (proof of delivery)") },
			],
			primary_action_label: __("Delivered"),
			primary_action: (v) => {
				if (s.cod_amount && !v.cod_confirm) return frappe.msgprint(__("Confirm you have collected the cash."));
				d.hide();
				this.run_call(run, "deliver", { stop: s.name, received_by: v.received_by, cod_collected: s.cod_amount || 0, otp: v.otp, pod_photo: v.pod_photo }).then(() =>
					frappe.show_alert({ message: __("{0} delivered", [s.awb]), indicator: "green" })
				);
			},
		});
		d.show();
	}

	fail(run, s) {
		frappe.prompt(
			[
				{ fieldname: "reason", fieldtype: "Select", label: __("Reason"), options: this.data.reasons, reqd: 1 },
				{ fieldname: "note", fieldtype: "Small Text", label: __("Note") },
			],
			(v) => this.run_call(run, "fail", { stop: s.name, reason: v.reason, note: v.note }).then((r) => frappe.show_alert({ message: __("Next: {0}", [__(r.next)]), indicator: "orange" })),
			__("Could not deliver {0}", [s.awb]),
			__("Save")
		);
	}

	pickup_scan(pickup) {
		const scan = (code) =>
			courier_x.doc_call("CX Pickup Request", pickup, "scan", { awb: code }).then((r) => {
				frappe.show_alert({ message: __("{0} collected", [r.awb]), indicator: "green" });
				this.load();
			});
		const d = new frappe.ui.Dialog({
			title: __("Scan Parcels"),
			fields: [
				{ fieldname: "awb", fieldtype: "Data", label: __("AWB"), description: __("Scan with a reader, type, or use the camera.") },
				{ fieldname: "cam", fieldtype: "Button", label: __("Camera") },
			],
			primary_action_label: __("Add"),
			primary_action: (v) => {
				if (!v.awb) return;
				scan(v.awb);
				d.set_value("awb", "");
			},
		});
		d.fields_dict.cam.input.onclick = () => courier_x.camera((code) => scan(code));
		d.show();
	}
};
