frappe.provide("courier_x");

// where the desk lives: /desk from Frappe v16, /app before
courier_x.desk = "/desk";

courier_x.COLORS = {
	Booked: "gray",
	"Picked Up": "blue",
	"At Hub": "blue",
	"In Transit": "purple",
	"Out for Delivery": "orange",
	Delivered: "green",
	"Failed Attempt": "red",
	"Return to Origin": "orange",
	Returned: "gray",
	Cancelled: "gray",
	Lost: "red",
	Open: "orange",
	Dispatched: "blue",
	Received: "green",
	Planned: "gray",
	"In Progress": "blue",
	Completed: "green",
	Pending: "orange",
	Assigned: "blue",
	Done: "green",
	Draft: "gray",
	Submitted: "green",
	"On Time": "green",
	"At Risk": "orange",
	Late: "red",
	Active: "green",
	Paused: "orange",
	Failed: "red",
	Missing: "red",
	Extra: "orange",
	Matched: "green",
};

courier_x.e = (value) => frappe.utils.escape_html(value == null ? "" : String(value));

courier_x.call = (method, args) => frappe.xcall(`courier_x.api.${method}`, args || {});

courier_x.num = (value, decimals = 3) => (value == null || value === "" ? "—" : format_number(value, null, decimals));

courier_x.pct = (value, decimals = 1) => (value == null ? "—" : `${flt(value, decimals)}%`);

courier_x.money = (value, currency) => format_currency(value || 0, currency || frappe.defaults.get_default("currency"));

courier_x.pill = (text, color) =>
	`<span class="indicator-pill ${color || courier_x.COLORS[text] || "gray"}">${courier_x.e(__(text))}</span>`;

courier_x.indicator = (status, field = "status") => [__(status), courier_x.COLORS[status] || "gray", `${field},=,${status}`];

courier_x.url = (doctype, name) => `${courier_x.desk}/${frappe.router.slug(doctype)}${name ? "/" + encodeURIComponent(name) : ""}`;

courier_x.link = (doctype, name, label) => `<a href="${courier_x.url(doctype, name)}">${courier_x.e(label || name)}</a>`;

courier_x.kpi = (label, value, color, href) => `
	<a class="cx-kpi ${color || ""}" ${href ? `href="${href}"` : ""}>
		<div class="cx-kpi-value">${value}</div>
		<div class="cx-kpi-label">${courier_x.e(label)}</div>
	</a>`;

courier_x.table = (columns, rows, empty) => {
	if (!rows.length) return `<div class="cx-empty">${courier_x.e(empty || __("Nothing here yet."))}</div>`;
	const head = columns.map((c) => `<th class="${c.num ? "num" : ""}">${courier_x.e(c.label)}</th>`).join("");
	const body = rows
		.map((r) => `<tr>${columns.map((c) => `<td class="${c.num ? "num" : ""}">${c.html ? c.html(r) : courier_x.e(r[c.field])}</td>`).join("")}</tr>`)
		.join("");
	return `<table class="cx-table"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
};

// call a whitelisted method of a saved document (from pages that do not hold the form)
courier_x.doc_call = (doctype, name, method, args) =>
	frappe.xcall("run_doc_method", { dt: doctype, dn: name, method, args: JSON.stringify(args || {}) });

courier_x.track_url = (awb) => `/track?awb=${encodeURIComponent(awb)}`;

courier_x.map_url = (s) =>
	s.receiver_latitude && s.receiver_longitude
		? `https://www.openstreetmap.org/?mlat=${s.receiver_latitude}&mlon=${s.receiver_longitude}#map=17/${s.receiver_latitude}/${s.receiver_longitude}`
		: `https://www.openstreetmap.org/search?query=${encodeURIComponent([s.receiver_address, s.receiver_city].filter(Boolean).join(", "))}`;

courier_x.camera = (on_scan) => {
	if (!frappe.ui.Scanner) return frappe.msgprint(__("Camera scanning needs a newer Frappe."));
	new frappe.ui.Scanner({ dialog: true, multiple: false, on_scan: (r) => on_scan(r.decodedText) });
};
