"""Demo data: three hubs and zones, services and rate cards, riders, merchants and two weeks of shipments moved
through the real code (pickups, inbound scans, line-haul manifests, delivery runs with failures, returns to the
sender and redeliveries), one run still on the road, a COD remittance and a billing statement. No emails are sent."""

import random
from datetime import datetime, time, timedelta

import frappe
from frappe import _
from frappe.utils import add_days, getdate, now_datetime, nowdate

from courier_x.utils import billing, operations, shipments, transit
from courier_x.utils.settings import clear_cache

HUBS = [  # hub, city, latitude, longitude, zone, postcode prefixes
	("Central Hub", "Riverton", 24.8600, 67.0100, "Central", ["100", "101"]),
	("North Hub", "Northgate", 25.3900, 68.3600, "North", ["200"]),
	("East Hub", "Eastport", 24.7500, 67.9200, "East", ["300", "39"]),
]
RIDERS = [
	("sam.ortiz", "Sam Ortiz", "Central Hub"),
	("lena.park", "Lena Park", "North Hub"),
	("omar.haddad", "Omar Haddad", "East Hub"),
]
MERCHANTS = [  # name, hub, city, postcode, COD share, deduct charges, cycle
	("Bright Bazaar", "Central Hub", "Riverton", "10010", 0.7, 1, 7),
	("Nimbus Gadgets", "North Hub", "Northgate", "20020", 0.5, 0, 3),
	("Fern and Co", "Central Hub", "Riverton", "10110", 0.0, 0, 7),
]
NAMES = [
	"Aisha Malik",
	"Ben Turner",
	"Carla Diaz",
	"Dev Patel",
	"Elif Kaya",
	"Farid Noor",
	"Gina Rossi",
	"Hamza Ali",
	"Ivy Chen",
	"Jon Berg",
	"Kemi Okafor",
	"Liam Walsh",
]


def load() -> str:
	if frappe.db.exists("CX Hub", "Central Hub"):
		return _("The demo data is already there.")
	rng = random.Random(24)
	settings = frappe.get_single("CourierX Settings")
	notify_before = settings.notify_receivers
	frappe.db.set_single_value(
		"CourierX Settings", {"notify_receivers": 0, "require_otp_for_cod": 0, "max_attempts": 2}
	)
	clear_cache()
	try:
		setup()
		count = simulate(rng)
		settle()
	finally:
		frappe.db.set_single_value(
			"CourierX Settings", {"notify_receivers": notify_before, "max_attempts": 3}
		)
		clear_cache()
	shipments.refresh_open_slas()
	return _(
		"Demo data created: {0} shipments with their pickups, manifests, delivery runs, a remittance and a statement."
	).format(count)


# ---------------------------------------------------------------- masters
def setup():
	for hub, city, lat, lng, _zone, _p in HUBS:
		frappe.get_doc(
			{
				"doctype": "CX Hub",
				"hub_name": hub,
				"city": city,
				"latitude": lat,
				"longitude": lng,
				"hub_type": "Origin and Delivery",
			}
		).insert(ignore_permissions=True)
	for hub, city, _lat, _lng, zone, prefixes in HUBS:
		areas = [{"postcode_prefix": p, "remote": 1 if p == "39" else 0} for p in prefixes] + [{"city": city}]
		frappe.get_doc({"doctype": "CX Zone", "zone_name": zone, "delivery_hub": hub, "areas": areas}).insert(
			ignore_permissions=True
		)
	if not frappe.db.exists("CX Service", "Express"):
		frappe.get_doc(
			{
				"doctype": "CX Service",
				"service_name": "Express",
				"code": "EXP",
				"days_same_zone": 1,
				"days_other_zone": 1,
				"cutoff_time": "12:00:00",
			}
		).insert(ignore_permissions=True)
	cards = [
		("Standard Countrywide", "Standard", None, None, [(0.5, 4.0), (1, 5.5), (2, 7.5), (5, 12.0)], 2.0),
		(
			"Standard Within Central",
			"Standard",
			"Central",
			"Central",
			[(0.5, 3.0), (1, 4.0), (2, 5.5), (5, 9.0)],
			1.5,
		),
		("Express Countrywide", "Express", None, None, [(0.5, 7.0), (1, 9.0), (2, 12.0), (5, 18.0)], 3.0),
	]
	for name, service, src, dst, slabs, extra in cards:
		frappe.get_doc(
			{
				"doctype": "CX Rate Card",
				"card_name": name,
				"service": service,
				"from_zone": src,
				"to_zone": dst,
				"slabs": [{"upto_kg": w, "rate": r} for w, r in slabs],
				"additional_per_kg": extra,
				"fuel_pct": 8,
				"cod_pct": 1.5,
				"cod_min": 0.5,
				"insurance_pct": 0.4,
				"remote_fee": 2,
			}
		).insert(ignore_permissions=True)
	for login, name, hub in RIDERS:
		email = f"{login}@example.com"
		if not frappe.db.exists("User", email):
			first, last = name.split(" ", 1)
			frappe.get_doc(
				{
					"doctype": "User",
					"email": email,
					"first_name": first,
					"last_name": last,
					"send_welcome_email": 0,
					"user_type": "System User",
				}
			).insert(ignore_permissions=True)
		frappe.get_doc(
			{"doctype": "CX Rider", "rider_name": name, "user": email, "hub": hub, "phone": "+1 555 0100"}
		).insert(ignore_permissions=True)
	for name, hub, city, postcode, _cod, deduct, cycle in MERCHANTS:
		frappe.get_doc(
			{
				"doctype": "CX Merchant",
				"merchant_name": name,
				"contact_name": "Orders Desk",
				"email": f"orders@{name.lower().replace(' ', '')}.example.com",
				"pickup_address": "Unit 4, Trade Park",
				"pickup_city": city,
				"pickup_postcode": postcode,
				"pickup_hub": hub,
				"deduct_charges": deduct,
				"cod_cycle_days": cycle,
			}
		).insert(ignore_permissions=True)


# ---------------------------------------------------------------- the simulation
def at(day, hour, minute=0):
	return datetime.combine(getdate(day), time(hour, minute))


def stamp(since, start, minutes):
	"""Spread the tracking events written since `since` over `minutes` from `start`, keeping their order."""
	events = frappe.get_all(
		"CX Tracking Event",
		filters={"creation": [">=", since]},
		fields=["name", "shipment", "status"],
		order_by="creation asc",
	)
	step = minutes / max(len(events), 1)
	for i, ev in enumerate(events):
		when = start + timedelta(minutes=round(i * step, 2))
		frappe.db.set_value("CX Tracking Event", ev.name, "event_time", when, update_modified=False)
		if ev.status == "Delivered":
			promised = frappe.db.get_value("CX Shipment", ev.shipment, "promised_date")
			frappe.db.set_value(
				"CX Shipment",
				ev.shipment,
				{
					"delivered_at": when,
					"sla_status": transit.sla_status(promised, getdate(when), getdate(when)),
				},
				update_modified=False,
			)
	return now_datetime()


def book(rng, day) -> list[str]:
	names = []
	for merchant, _hub, _city, _pc, cod_share, *_r in MERCHANTS:
		for _i in range(rng.randint(2, 4)):
			_hub, city, lat, lng, _zone, prefixes = rng.choice(HUBS)
			cod = round(rng.choice([15, 22.5, 40, 65, 120]), 2) if rng.random() < cod_share else 0
			doc = frappe.get_doc(
				{
					"doctype": "CX Shipment",
					"merchant": merchant,
					"service": "Express" if rng.random() < 0.2 else "Standard",
					"reference": f"ORD-{rng.randint(10000, 99999)}",
					"receiver_name": rng.choice(NAMES),
					"receiver_phone": f"+1 555 01{rng.randint(10, 99)}",
					"receiver_address": f"{rng.randint(1, 250)} Market Street",
					"receiver_city": city,
					"receiver_postcode": f"{rng.choice(prefixes)}{rng.randint(10, 99)}",
					"receiver_latitude": round(lat + rng.uniform(-0.05, 0.05), 6),
					"receiver_longitude": round(lng + rng.uniform(-0.05, 0.05), 6),
					"cod_amount": cod,
					"declared_value": cod or rng.choice([0, 0, 50, 200]),
					"booked_at": at(day, 9, rng.randint(0, 59)),
					"pieces": [
						{
							"description": "Parcel",
							"qty": 1,
							"weight": round(rng.uniform(0.2, 4.5), 2),
							"length": 30,
							"width": 20,
							"height": rng.choice([5, 10, 15, 25]),
						}
					],
				}
			)
			doc.insert(ignore_permissions=True)
			names.append(doc.name)
	return names


def collect(day, names):
	by_merchant: dict = {}
	for n in names:
		by_merchant.setdefault(frappe.db.get_value("CX Shipment", n, "merchant"), []).append(n)
	for merchant, items in by_merchant.items():
		hub = frappe.db.get_value("CX Merchant", merchant, "pickup_hub")
		pickup = frappe.get_doc(
			{
				"doctype": "CX Pickup Request",
				"merchant": merchant,
				"pickup_date": day,
				"rider": rider_at(hub),
				"expected_pieces": len(items),
			}
		).insert(ignore_permissions=True)
		for n in items:
			operations.pickup_scan(pickup, n)
		pickup.reload()
		operations.complete_pickup(pickup)
		frappe.db.set_value(
			"CX Pickup Request", pickup.name, "completed_at", at(day, 15), update_modified=False
		)
		for n in items:
			operations.inbound_scan(hub, n)


def rider_at(hub):
	return frappe.db.get_value("CX Rider", {"hub": hub}, "name")


def line_haul(day):
	"""One manifest per hub pair for everything on a hub's floor that belongs elsewhere (returns go home)."""
	lanes: dict = {}
	for s in frappe.get_all(
		"CX Shipment",
		filters={"status": ["in", ["At Hub", "Return to Origin"]]},
		fields=["name", "current_hub", "destination_hub", "origin_hub", "is_return"],
	):
		target = s.origin_hub if s.is_return else s.destination_hub
		if target and target != s.current_hub:
			lanes.setdefault((s.current_hub, target), []).append(s.name)
	manifests = []
	for (src, dst), items in lanes.items():
		m = frappe.get_doc(
			{
				"doctype": "CX Manifest",
				"from_hub": src,
				"to_hub": dst,
				"vehicle": f"TRK-{10 + len(src) * 3 + len(dst)}",
			}
		).insert(ignore_permissions=True)
		for n in items:
			operations.manifest_add(m, n)
		operations.dispatch(m)
		frappe.db.set_value("CX Manifest", m.name, "dispatched_at", at(day, 21), update_modified=False)
		manifests.append(m.name)
	return manifests


def receive(day, manifests):
	for name in manifests:
		m = frappe.get_doc("CX Manifest", name)
		for row in list(m.items):
			operations.receive_scan(m, row.shipment)
			m.reload()
		operations.close_receiving(m)
		frappe.db.set_value(
			"CX Manifest", name, "received_at", at(add_days(day, 1), 6), update_modified=False
		)


def hand_backs():
	for s in frappe.get_all(
		"CX Shipment",
		filters={"is_return": 1, "status": ["in", ["At Hub", "Return to Origin"]]},
		fields=["name", "current_hub", "origin_hub"],
	):
		if s.current_hub == s.origin_hub:
			shipments.hand_back(frappe.get_doc("CX Shipment", s.name))


def deliveries(rng, day, last: bool):
	run_day = add_days(day, 1)
	runs = []
	for hub, *_r in HUBS:
		ready = frappe.get_all(
			"CX Shipment",
			filters={"status": "At Hub", "current_hub": hub, "is_return": 0, "destination_hub": hub},
			pluck="name",
		)
		ready = [n for n in ready if rng.random() > 0.08]  # a few miss the van and go late
		if not ready:
			continue
		run = frappe.get_doc(
			{"doctype": "CX Delivery Run", "rider": rider_at(hub), "hub": hub, "run_date": run_day}
		).insert(ignore_permissions=True)
		for n in ready:
			operations.run_add(run, n)
		operations.start_run(run)
		runs.append(run.name)
	reasons = frappe.get_all("CX Failure Reason", fields=["name", "forces_return"])
	for name in runs:
		run = frappe.get_doc("CX Delivery Run", name)
		stops = list(run.stops)
		if last:
			stops = stops[: len(stops) // 2]
		for s in stops:
			run.reload()
			if rng.random() < 0.14:
				reason = rng.choice(reasons)
				operations.fail(run, s.name, reason.name)
			else:
				doc = frappe.get_doc("CX Shipment", s.shipment)
				operations.deliver(run, s.name, doc.receiver_name.split()[0], doc.cod_amount)
	return runs


def finish_runs(runs, last: bool):
	for name in runs:
		run = frappe.get_doc("CX Delivery Run", name)
		if run.status != "In Progress" or any(s.result == "Pending" for s in run.stops):
			continue
		operations.complete_run(run)
		if not last:
			run.reload()
			operations.hand_in_cash(run)


def simulate(rng) -> int:
	count = 0
	for back in range(14, 0, -1):
		day = getdate(add_days(nowdate(), -back))
		last = back == 1
		mark = now_datetime()
		names = book(rng, day)
		count += len(names)
		collect(day, names)
		mark = stamp(mark, at(day, 9), 9 * 60)
		manifests = line_haul(day)
		mark = stamp(mark, at(day, 21), 30)
		receive(day, manifests)
		hand_backs()
		mark = stamp(mark, at(add_days(day, 1), 6), 60)
		runs = deliveries(rng, day, last)
		mark = stamp(mark, at(add_days(day, 1), 9), 8 * 60)
		finish_runs(runs, last)
		stamp(mark, at(add_days(day, 1), 18), 30)
	today = getdate(nowdate())
	booked_today = book(rng, today)
	collect(today, booked_today[: len(booked_today) // 2])
	return count + len(booked_today)


def settle():
	day = getdate(nowdate())
	lines = billing.remittance_lines("Bright Bazaar", add_days(day, -3))
	if lines:
		doc = frappe.get_doc(
			{
				"doctype": "CX COD Remittance",
				"merchant": "Bright Bazaar",
				"remittance_date": add_days(day, -2),
				"up_to": add_days(day, -3),
				"payment_reference": "BANK-TRF-2041",
			}
		).insert(ignore_permissions=True)
		doc.flags.ignore_permissions = True
		doc.flags.no_email = True
		doc.submit()
	if billing.statement_lines("Fern and Co", add_days(day, -14), add_days(day, -1)):
		st = frappe.get_doc(
			{
				"doctype": "CX Billing Statement",
				"merchant": "Fern and Co",
				"from_date": add_days(day, -14),
				"to_date": add_days(day, -1),
			}
		).insert(ignore_permissions=True)
		st.flags.ignore_permissions = True
		st.submit()
