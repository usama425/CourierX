frappe.pages["cx-scan-station"].on_page_load = (wrapper) => {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Scan Station"), single_column: true });
	wrapper.station = new courier_x.ScanStation(page);
};

frappe.pages["cx-scan-station"].on_page_show = (wrapper) => {
	const st = wrapper.station;
	if (!st) return;
	const opts = frappe.route_options || {};
	frappe.route_options = null;
	if (opts.hub) st.hub.set_value(opts.hub);
	if (opts.mode) st.mode.set_value(opts.mode);
	if (opts.target) setTimeout(() => st.target.set_value(opts.target), 200);
	st.load();
};

courier_x.ScanStation = class ScanStation {
	constructor(page) {
		this.page = page;
		this.hub = page.add_field({ fieldname: "hub", label: __("Hub"), fieldtype: "Link", options: "CX Hub", change: () => this.load() });
		this.mode = page.add_field({
			fieldname: "mode",
			label: __("Mode"),
			fieldtype: "Select",
			options: ["Inbound", "Load Manifest", "Receive Manifest", "Load Run"].map((v) => ({ value: v, label: __(v) })),
			default: "Inbound",
			change: () => this.set_target(),
		});
		this.target = page.add_field({ fieldname: "target", label: __("Manifest or Run"), fieldtype: "Link", options: "CX Manifest", get_query: () => this.target_query(), change: () => this.render_actions() });
		page.add_inner_button(__("New Manifest"), () => frappe.new_doc("CX Manifest", { from_hub: this.hub.get_value() }));
		page.add_inner_button(__("New Delivery Run"), () => frappe.new_doc("CX Delivery Run", { hub: this.hub.get_value() }));
		this.feed = [];
		this.$root = $(`<div>
			<div class="cx-scan">
				<input class="form-control input-lg cx-code" placeholder="${__("Scan or type an AWB")}" autocomplete="off">
				<button class="btn btn-primary cx-go">${__("Scan")}</button>
				<button class="btn btn-default cx-cam">${__("Camera")}</button>
			</div>
			<div class="row">
				<div class="col-md-6"><div class="cx-feed"></div></div>
				<div class="col-md-6 cx-board"></div>
			</div>
		</div>`).appendTo(page.main);
		this.$code = this.$root.find(".cx-code");
		this.$code.on("keydown", (e) => e.key === "Enter" && this.scan());
		this.$root.find(".cx-go").on("click", () => this.scan());
		this.$root.find(".cx-cam").on("click", () => courier_x.camera((code) => this.scan(code)));
		this.set_target();
	}

	target_doctype() {
		return this.mode.get_value() === "Load Run" ? "CX Delivery Run" : "CX Manifest";
	}

	target_query() {
		const mode = this.mode.get_value();
		const hub = this.hub.get_value() || undefined;
		if (mode === "Load Run") return { filters: { status: "Planned", hub } };
		if (mode === "Receive Manifest") return { filters: { status: "Dispatched", to_hub: hub } };
		return { filters: { status: "Open", from_hub: hub } };
	}

	set_target() {
		const needs = this.mode.get_value() !== "Inbound";
		this.target.df.options = this.target_doctype();
		this.target.set_value("");
		$(this.target.wrapper).toggle(needs);
		this.render_actions();
	}

	scan(code) {
		code = (code || this.$code.val() || "").trim();
		this.$code.val("").focus();
		if (!code) return;
		const mode = this.mode.get_value();
		if (mode === "Inbound" && !this.hub.get_value()) return frappe.msgprint(__("Choose the hub first."));
		if (mode !== "Inbound" && !this.target.get_value()) return frappe.msgprint(__("Choose the manifest or run first."));
		courier_x.call("scan", { mode, code, hub: this.hub.get_value(), target: this.target.get_value() }).then((r) => {
			this.feed.unshift(r);
			this.feed = this.feed.slice(0, 200);
			if (frappe.utils.play_sound) frappe.utils.play_sound(r.ok && !r.warning ? "submit" : "error");
			this.render_feed();
			this.load();
		});
	}

	render_feed() {
		const e = courier_x.e;
		const ok = this.feed.filter((r) => r.ok).length;
		this.$root.find(".cx-feed").html(
			`<div class="text-muted small" style="margin-bottom:6px">${__("{0} scanned, {1} problems", [ok, this.feed.length - ok])}</div>` +
				this.feed
					.map(
						(r) => `<div class="cx-row ${r.ok && !r.warning ? "ok" : "bad"}">
							<span class="cx-awb">${e(r.awb || r.code)}</span>
							<span>${r.ok ? e(r.warning || r.next || r.result || (r.count ? __("{0} on manifest", [r.count]) : r.stops ? __("{0} stops", [r.stops]) : __("OK"))) : e(r.message)}</span>
						</div>`
					)
					.join("")
		);
	}

	load() {
		const hub = this.hub.get_value();
		if (!hub) return this.$root.find(".cx-board").html(`<div class="cx-empty">${__("Choose a hub to see its floor.")}</div>`);
		courier_x.call("hub_board", { hub }).then((d) => {
			this.board = d;
			this.render_board();
		});
	}

	render_board() {
		const d = this.board;
		const e = courier_x.e;
		const groups = Object.entries(d.groups)
			.map(([k, rows]) => `<div class="cx-row"><span>${e(k)}</span><strong>${rows.length}</strong></div>`)
			.join("");
		const list = (title, rows, fmt) => (rows.length ? `<h6 style="margin-top:14px">${e(title)}</h6>` + rows.map(fmt).join("") : "");
		this.$root.find(".cx-board").html(`
			<h6>${__("On the floor: {0}", [d.count])}</h6>
			<div class="cx-feed">${groups || `<div class="cx-empty">${__("Nothing waiting.")}</div>`}</div>
			${list(__("Incoming manifests"), d.incoming, (m) => `<div class="cx-row"><span>${courier_x.link("CX Manifest", m.name)} · ${e(m.from_hub)}</span><a class="cx-pick" data-mode="Receive Manifest" data-t="${e(m.name)}">${__("Receive")}</a></div>`)}
			${list(__("Open manifests"), d.open_manifests, (m) => `<div class="cx-row"><span>${courier_x.link("CX Manifest", m.name)} → ${e(m.to_hub)} · ${m.shipment_count || 0}</span><a class="cx-pick" data-mode="Load Manifest" data-t="${e(m.name)}">${__("Load")}</a></div>`)}
			${list(__("Planned runs"), d.runs, (r) => `<div class="cx-row"><span>${courier_x.link("CX Delivery Run", r.name)} · ${e(r.rider)} · ${r.total_stops || 0}</span><a class="cx-pick" data-mode="Load Run" data-t="${e(r.name)}">${__("Load")}</a></div>`)}
		`);
		this.$root.find(".cx-pick").on("click", (ev) => {
			const $a = $(ev.currentTarget);
			this.mode.set_value($a.data("mode"));
			setTimeout(() => this.target.set_value($a.data("t")).then(() => this.render_actions()), 200);
		});
	}

	render_actions() {
		this.page.clear_primary_action();
		const t = this.target.get_value && this.target.get_value();
		const mode = this.mode.get_value();
		const act = (label, dt, method) =>
			this.page.set_primary_action(label, () =>
				courier_x.doc_call(dt, t, method).then(() => {
					frappe.show_alert({ message: __("Done"), indicator: "green" });
					this.target.set_value("");
					this.load();
				})
			);
		if (!t) return;
		if (mode === "Load Manifest") act(__("Dispatch Manifest"), "CX Manifest", "dispatch");
		if (mode === "Receive Manifest") act(__("Finish Receiving"), "CX Manifest", "close_receiving");
		if (mode === "Load Run") act(__("Start Run"), "CX Delivery Run", "start");
	}
};
