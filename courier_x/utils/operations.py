"""Hub and rider work: pickups, inbound scans, line-haul manifests with reconciliation, delivery runs with
proof of delivery, failed attempts, returns and the riders' cash."""

import frappe
from frappe import _
from frappe.utils import cint, flt, now_datetime

from courier_x.utils import lifecycle, reconcile, shipments
from courier_x.utils.settings import hash_token, setting_int


# ---------------------------------------------------------------- pickups
def pickup_scan(pickup, code: str) -> dict:
	if pickup.status not in ("Pending", "Assigned"):
		frappe.throw(_("Pickup {0} is {1}.").format(pickup.name, _(pickup.status)))
	doc = shipments.find(code)
	if doc.merchant != pickup.merchant:
		frappe.throw(_("{0} belongs to {1}, not {2}.").format(doc.name, doc.merchant, pickup.merchant))
	shipments.move(doc, "Picked Up", note=_("Collected from the sender"), location=doc.sender_city)
	pickup.db_set("collected_pieces", cint(pickup.collected_pieces) + 1)
	return {"awb": doc.name, "receiver_city": doc.receiver_city}


def complete_pickup(pickup) -> None:
	pickup.status = "Done"
	pickup.completed_at = now_datetime()
	pickup.save(ignore_permissions=True)


# ---------------------------------------------------------------- hub scans
def inbound_scan(hub: str, code: str) -> dict:
	"""A parcel arrives at a hub without a manifest (from a pickup rider or the counter)."""
	doc = shipments.find(code)
	if doc.status in lifecycle.FINAL:
		frappe.throw(_("{0} is already {1}.").format(doc.name, _(doc.status)))
	if open_manifest_for(doc.name, statuses=("Dispatched",)):
		frappe.throw(_("{0} is on a dispatched manifest: receive it against the manifest.").format(doc.name))
	shipments.move(doc, "At Hub", hub=hub, note=_("Arrived at the hub"))
	return {"awb": doc.name, "next": next_step(doc, hub)}


def next_step(doc, hub: str) -> str:
	if doc.is_return:
		return (
			_("Hand back to the sender")
			if hub == doc.origin_hub
			else _("Send to {0}").format(doc.origin_hub or "?")
		)
	if doc.destination_hub and doc.destination_hub != hub:
		return _("Send to {0}").format(doc.destination_hub)
	return _("Out for delivery")


# ---------------------------------------------------------------- manifests
def open_manifest_for(shipment: str, statuses=("Open", "Dispatched")) -> str | None:
	rows = frappe.db.sql(
		"""select m.name from `tabCX Manifest Item` i join `tabCX Manifest` m on m.name = i.parent
		where i.shipment = %s and m.status in %s and coalesce(i.result, '') != 'Extra' limit 1""",
		(shipment, statuses),
	)
	return rows[0][0] if rows else None


def manifest_add(manifest, code: str) -> dict:
	if manifest.status != "Open":
		frappe.throw(_("Manifest {0} is {1}.").format(manifest.name, _(manifest.status)))
	doc = shipments.find(code)
	if doc.status not in ("At Hub", "Return to Origin") or doc.current_hub != manifest.from_hub:
		frappe.throw(
			_("{0} is not at {1} (it is {2} at {3}).").format(
				doc.name, manifest.from_hub, _(doc.status), doc.current_hub or "-"
			)
		)
	other = open_manifest_for(doc.name)
	if other:
		frappe.throw(_("{0} is already on manifest {1}.").format(doc.name, other))
	manifest.append("items", {"shipment": doc.name, "awb": doc.awb})
	manifest.save(ignore_permissions=True)
	return {"awb": doc.name, "count": len(manifest.items)}


def dispatch(manifest) -> None:
	if manifest.status != "Open" or not manifest.items:
		frappe.throw(_("Only open manifests with shipments can be dispatched."))
	for row in manifest.items:
		doc = frappe.get_doc("CX Shipment", row.shipment)
		shipments.move(
			doc,
			"In Transit",
			hub=manifest.from_hub,
			note=_("Left {0} for {1}").format(manifest.from_hub, manifest.to_hub),
		)
	manifest.status = "Dispatched"
	manifest.dispatched_at = now_datetime()
	manifest.save(ignore_permissions=True)


def receive_scan(manifest, code: str) -> dict:
	if manifest.status != "Dispatched":
		frappe.throw(_("Manifest {0} is {1}.").format(manifest.name, _(manifest.status)))
	doc = shipments.find(code)
	row = next((r for r in manifest.items if r.shipment == doc.name), None)
	if row and row.received:
		return {"awb": doc.name, "result": "Already scanned"}
	if not row:
		row = manifest.append("items", {"shipment": doc.name, "awb": doc.awb, "result": "Extra"})
	row.received = 1
	manifest.save(ignore_permissions=True)
	if doc.status in lifecycle.FINAL:
		return {
			"awb": doc.name,
			"result": row.result or "Matched",
			"warning": _("{0} is already {1}.").format(doc.name, _(doc.status)),
		}
	shipments.move(
		doc, "At Hub", hub=manifest.to_hub, note=_("Arrived at the hub"), force=row.result == "Extra"
	)
	return {"awb": doc.name, "result": row.result or "Matched", "next": next_step(doc, manifest.to_hub)}


def close_receiving(manifest) -> dict:
	"""Finish unloading: everything sent but not scanned is missing."""
	if manifest.status != "Dispatched":
		frappe.throw(_("Only dispatched manifests can be received."))
	sent = [r.shipment for r in manifest.items if r.result != "Extra"]
	got = [r.shipment for r in manifest.items if r.received]
	result = reconcile.reconcile(sent, got)
	missing, extra = set(result["missing"]), set(result["extra"])
	for row in manifest.items:
		row.result = "Missing" if row.shipment in missing else "Extra" if row.shipment in extra else "Matched"
	manifest.status = "Received"
	manifest.received_at = now_datetime()
	manifest.missing_count, manifest.extra_count = len(missing), len(extra)
	manifest.save(ignore_permissions=True)
	for name in missing:
		shipments.event(
			frappe.get_doc("CX Shipment", name),
			hub=manifest.to_hub,
			note=_("Missing from manifest {0}").format(manifest.name),
			public=0,
		)
	if missing:
		from courier_x.utils import notify

		notify.manifest_short(manifest, sorted(missing))
	return result


def manifest_totals(manifest) -> None:
	names = [r.shipment for r in manifest.items if r.result != "Extra"]
	manifest.shipment_count = len(names)
	weights = (
		dict(
			frappe.get_all(
				"CX Shipment",
				filters={"name": ["in", names]},
				fields=["name", "chargeable_weight"],
				as_list=True,
			)
		)
		if names
		else {}
	)
	manifest.total_weight = round(sum(flt(weights.get(n)) for n in names), 3)
	for row in manifest.items:
		if not row.awb:
			row.awb = row.shipment


# ---------------------------------------------------------------- delivery runs
def run_add(run, code: str) -> dict:
	if run.status != "Planned":
		frappe.throw(_("Run {0} has already started.").format(run.name))
	doc = shipments.find(code)
	if doc.status != "At Hub" or doc.current_hub != run.hub:
		frappe.throw(
			_("{0} is not at {1} (it is {2} at {3}).").format(
				doc.name, run.hub, _(doc.status), doc.current_hub or "-"
			)
		)
	if doc.is_return:
		frappe.throw(_("{0} is returning to the sender: hand it back instead.").format(doc.name))
	other = frappe.db.sql(
		"""select r.name from `tabCX Run Stop` s join `tabCX Delivery Run` r on r.name = s.parent
		where s.shipment = %s and r.status in ('Planned', 'In Progress') and s.result = 'Pending' and r.name != %s""",
		(doc.name, run.name),
	)
	if other or any(s.shipment == doc.name for s in run.stops):
		frappe.throw(_("{0} is already on a run.").format(doc.name))
	run.append(
		"stops",
		{
			"shipment": doc.name,
			"awb": doc.awb,
			"receiver_name": doc.receiver_name,
			"cod_amount": doc.cod_amount,
		},
	)
	order_stops(run)
	run.save(ignore_permissions=True)
	return {"awb": doc.name, "stops": len(run.stops)}


def order_stops(run) -> None:
	hub = frappe.get_cached_value("CX Hub", run.hub, ["latitude", "longitude"])
	start = (hub[0], hub[1]) if hub and hub[0] and hub[1] else None
	points = {
		s.name: s
		for s in frappe.get_all(
			"CX Shipment",
			filters={"name": ["in", [r.shipment for r in run.stops]]},
			fields=["name", "receiver_latitude as lat", "receiver_longitude as lng"],
		)
	}
	pending = [r for r in run.stops if r.result == "Pending"]
	done = [r for r in run.stops if r.result != "Pending"]
	ordered = reconcile.order_stops(
		start,
		[
			{
				"key": r.name,
				"lat": points.get(r.shipment, {}).get("lat"),
				"lng": points.get(r.shipment, {}).get("lng"),
			}
			for r in pending
		],
	)
	by_key = {r.name: r for r in pending}
	rows = done + [by_key[o["key"]] for o in ordered]
	for i, r in enumerate(rows, 1):
		r.sequence = i
		r.idx = i
	run.stops = rows


def run_totals(run) -> None:
	run.total_stops = len(run.stops)
	run.delivered = sum(1 for s in run.stops if s.result == "Delivered")
	run.failed = sum(1 for s in run.stops if s.result == "Failed")
	run.cod_expected = sum(flt(s.cod_amount) for s in run.stops)
	run.cod_collected = sum(flt(s.cod_collected) for s in run.stops if s.result == "Delivered")


def start_run(run) -> None:
	if run.status != "Planned" or not run.stops:
		frappe.throw(_("Only planned runs with stops can start."))
	for s in run.stops:
		doc = frappe.get_doc("CX Shipment", s.shipment)
		shipments.move(
			doc, "Out for Delivery", hub=run.hub, note=_("Out for delivery"), delivery_run=run.name
		)
	run.status = "In Progress"
	run.save(ignore_permissions=True)


def stop_row(run, stop: str):
	row = next((s for s in run.stops if s.name == stop or s.shipment == stop), None)
	if not row:
		frappe.throw(_("Stop {0} is not on run {1}.").format(stop, run.name))
	if run.status != "In Progress":
		frappe.throw(_("Run {0} is not in progress.").format(run.name))
	if row.result != "Pending":
		frappe.throw(_("{0} is already {1}.").format(row.shipment, _(row.result)))
	return row


def deliver(
	run, stop: str, received_by: str, cod_collected=0, otp: str | None = None, pod_photo: str | None = None
) -> dict:
	row = stop_row(run, stop)
	doc = frappe.get_doc("CX Shipment", row.shipment)
	if not (received_by or "").strip():
		frappe.throw(_("Enter who received the parcel."))
	if doc.otp_hash and hash_token((otp or "").strip()) != doc.otp_hash:
		frappe.throw(_("The delivery code is wrong."))
	if flt(doc.cod_amount) and abs(flt(cod_collected) - flt(doc.cod_amount)) > 0.005:
		frappe.throw(
			_("Collect {0} in cash on delivery.").format(
				frappe.format_value(doc.cod_amount, {"fieldtype": "Currency", "options": doc.currency})
			)
		)
	now = now_datetime()
	shipments.move(
		doc,
		"Delivered",
		note=_("Delivered"),
		location=doc.receiver_city,
		delivered_at=now,
		received_by=received_by.strip(),
		cod_collected=flt(doc.cod_amount),
		pod_photo=pod_photo,
		otp_hash=None,
	)
	row.update(
		{
			"result": "Delivered",
			"received_by": received_by.strip(),
			"cod_collected": flt(doc.cod_amount),
			"done_at": now,
		}
	)
	run.save(ignore_permissions=True)
	if flt(doc.cod_amount):
		refresh_rider_cash(run.rider)
		from courier_x.utils.billing import refresh_merchant_balance

		refresh_merchant_balance(doc.merchant)
	return {"awb": doc.name, "status": "Delivered"}


def fail(run, stop: str, reason: str, note: str | None = None) -> dict:
	row = stop_row(run, stop)
	doc = frappe.get_doc("CX Shipment", row.shipment)
	why = frappe.get_cached_doc("CX Failure Reason", reason)
	attempts = cint(doc.attempts) + (1 if why.counts_as_attempt else 0)
	shipments.move(
		doc, "Failed Attempt", note=reason, location=doc.receiver_city, attempts=attempts, last_failure=reason
	)
	if note:
		doc.add_comment("Comment", _("Rider's note: {0}").format(note))
	row.update({"result": "Failed", "failure_reason": reason, "done_at": now_datetime()})
	run.save(ignore_permissions=True)
	return {
		"awb": doc.name,
		"status": "Failed Attempt",
		"next": lifecycle.after_failure(attempts, setting_int("max_attempts", 3), bool(why.forces_return)),
	}


def complete_run(run) -> None:
	"""Back at the hub: failed parcels go back on the shelf for another try or start their way home."""
	if run.status != "In Progress":
		frappe.throw(_("Only runs in progress can be completed."))
	if any(s.result == "Pending" for s in run.stops):
		frappe.throw(_("Deliver or fail every stop first."))
	max_attempts = setting_int("max_attempts", 3)
	for s in run.stops:
		if s.result != "Failed":
			continue
		doc = frappe.get_doc("CX Shipment", s.shipment)
		forces = bool(frappe.get_cached_value("CX Failure Reason", s.failure_reason, "forces_return"))
		nxt = lifecycle.after_failure(cint(doc.attempts), max_attempts, forces)
		if nxt == "Return to Origin":
			shipments.move(doc, nxt, hub=run.hub, note=_("Returning to the sender"), is_return=1)
		else:
			shipments.move(doc, "At Hub", hub=run.hub, note=_("Back at the hub for another attempt"))
	run.status = "Completed"
	run.save(ignore_permissions=True)


def hand_in_cash(run) -> None:
	if run.status != "Completed":
		frappe.throw(_("Complete the run first."))
	if run.cash_handed_in:
		return
	run.cash_handed_in = 1
	run.handed_in_at = now_datetime()
	run.save(ignore_permissions=True)
	refresh_rider_cash(run.rider)


def refresh_rider_cash(rider: str) -> None:
	held = frappe.db.sql(
		"""select coalesce(sum(s.cod_collected), 0) from `tabCX Run Stop` s join `tabCX Delivery Run` r on r.name = s.parent
		where r.rider = %s and r.cash_handed_in = 0 and s.result = 'Delivered'""",
		rider,
	)[0][0]
	frappe.db.set_value("CX Rider", rider, "cod_in_hand", flt(held), update_modified=False)


def my_rider(user: str | None = None) -> str | None:
	return frappe.db.get_value("CX Rider", {"user": user or frappe.session.user, "is_active": 1}, "name")
