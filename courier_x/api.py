"""Endpoints for the scanning station, the rider app, the tracking page and the settings buttons."""

import frappe
from frappe import _
from frappe.utils import flt

from courier_x.utils import operations, shipments
from courier_x.utils.roles import HUB, MANAGER, OPS, RIDER, require, require_hub, require_manager, require_ops
from courier_x.utils.settings import today


@frappe.whitelist(methods=["POST"])
def scan(mode: str, code: str, hub: str | None = None, target: str | None = None):
	"""One scan at a hub. mode: Inbound (needs hub), Load Manifest / Receive Manifest / Load Run (need target)."""
	require_hub()
	try:
		if mode == "Inbound":
			if not hub:
				frappe.throw(_("Choose the hub."))
			out = operations.inbound_scan(hub, code)
		elif mode == "Load Manifest":
			out = operations.manifest_add(frappe.get_doc("CX Manifest", target), code)
		elif mode == "Receive Manifest":
			out = operations.receive_scan(frappe.get_doc("CX Manifest", target), code)
		elif mode == "Load Run":
			out = operations.run_add(frappe.get_doc("CX Delivery Run", target), code)
		else:
			frappe.throw(_("Unknown scan mode {0}.").format(mode))
	except frappe.ValidationError as e:
		frappe.db.rollback()
		frappe.clear_messages()
		return {"ok": False, "code": code, "message": str(e)}
	return dict(out, ok=True, code=code)


@frappe.whitelist()
def hub_board(hub: str):
	"""What is on a hub's floor right now, grouped by where it goes next."""
	require_hub()
	rows = frappe.get_all(
		"CX Shipment",
		filters={"current_hub": hub, "status": ["in", ["At Hub", "Return to Origin"]]},
		fields=[
			"name",
			"status",
			"destination_hub",
			"origin_hub",
			"is_return",
			"sla_status",
			"receiver_city",
			"attempts",
		],
		order_by="promised_date asc",
		limit=500,
	)
	groups: dict = {}
	for r in rows:
		if r.is_return:
			key = (
				_("Hand back to the sender")
				if r.origin_hub == hub
				else _("Return to {0}").format(r.origin_hub or "?")
			)
		elif r.destination_hub and r.destination_hub != hub:
			key = _("Send to {0}").format(r.destination_hub)
		else:
			key = _("Deliver from here")
		groups.setdefault(key, []).append(r)
	open_manifests = frappe.get_all(
		"CX Manifest",
		filters={"from_hub": hub, "status": "Open"},
		fields=["name", "to_hub", "shipment_count"],
	)
	incoming = frappe.get_all(
		"CX Manifest",
		filters={"to_hub": hub, "status": "Dispatched"},
		fields=["name", "from_hub", "shipment_count", "dispatched_at"],
	)
	runs = frappe.get_all(
		"CX Delivery Run", filters={"hub": hub, "status": "Planned"}, fields=["name", "rider", "total_stops"]
	)
	return {
		"groups": groups,
		"count": len(rows),
		"open_manifests": open_manifests,
		"incoming": incoming,
		"runs": runs,
	}


@frappe.whitelist()
def rider_today():
	"""The rider's runs and pickups for today."""
	require(RIDER, MANAGER, OPS, HUB)
	rider = operations.my_rider()
	if not rider:
		return {"rider": None}
	runs = frappe.get_all(
		"CX Delivery Run",
		filters={"rider": rider, "status": ["in", ["Planned", "In Progress"]]},
		fields=[
			"name",
			"status",
			"hub",
			"run_date",
			"total_stops",
			"delivered",
			"failed",
			"cod_expected",
			"cod_collected",
			"currency",
		],
		order_by="run_date asc",
	)
	for run in runs:
		stops = frappe.get_all(
			"CX Run Stop",
			filters={"parent": run.name, "parenttype": "CX Delivery Run"},
			fields=["name", "sequence", "shipment", "awb", "receiver_name", "cod_amount", "result"],
			order_by="sequence asc",
		)
		details = {
			s.name: s
			for s in frappe.get_all(
				"CX Shipment",
				filters={"name": ["in", [x.shipment for x in stops] or [""]]},
				fields=[
					"name",
					"receiver_phone",
					"receiver_address",
					"receiver_city",
					"receiver_latitude",
					"receiver_longitude",
					"piece_count",
					"otp_hash",
				],
			)
		}
		for s in stops:
			d = details.get(s.shipment) or {}
			s.update(
				{
					k: d.get(k)
					for k in (
						"receiver_phone",
						"receiver_address",
						"receiver_city",
						"receiver_latitude",
						"receiver_longitude",
						"piece_count",
					)
				}
			)
			s.needs_otp = bool(d.get("otp_hash"))
		run.stops = stops
	pickups = frappe.get_all(
		"CX Pickup Request",
		filters={"rider": rider, "status": ["in", ["Pending", "Assigned"]], "pickup_date": ["<=", today()]},
		fields=[
			"name",
			"merchant",
			"pickup_date",
			"window",
			"address",
			"expected_pieces",
			"collected_pieces",
		],
	)
	reasons = frappe.get_all("CX Failure Reason", pluck="name", order_by="reason")
	cash = frappe.db.get_value("CX Rider", rider, ["cod_in_hand", "currency"], as_dict=True)
	return {"rider": rider, "runs": runs, "pickups": pickups, "reasons": reasons, "cash": cash}


@frappe.whitelist()
def quote(
	service: str,
	weight: float,
	from_zone: str | None = None,
	to_zone: str | None = None,
	merchant: str | None = None,
	cod_amount: float = 0,
	declared_value: float = 0,
	remote: int = 0,
):
	require_ops()
	return shipments.quote(
		service, flt(weight), from_zone, to_zone, merchant, cod_amount, declared_value, bool(int(remote))
	)


@frappe.whitelist(methods=["POST"])
def run_checks():
	require_manager()
	from courier_x import tasks

	tasks.daily()
	return _("Scheduled checks done.")


@frappe.whitelist(methods=["POST"])
def load_demo():
	require_manager()
	from courier_x.utils import demo

	return demo.load()
