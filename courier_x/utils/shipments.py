"""Shipments: AWB numbers, weights, zones, charges, promised dates, status changes and the tracking history."""

import frappe
from frappe import _
from frappe.model.naming import getseries
from frappe.utils import cint, flt, get_datetime, getdate, now_datetime

from courier_x.utils import awb, lifecycle, rates, transit
from courier_x.utils.settings import (
	default_currency,
	request_cache,
	setting,
	setting_float,
	setting_int,
	today,
)

OPEN = (
	"Booked",
	"Picked Up",
	"At Hub",
	"In Transit",
	"Out for Delivery",
	"Failed Attempt",
	"Return to Origin",
)


def next_awb() -> str:
	prefix = (setting("awb_prefix") or "CX").strip().upper()
	return awb.make(prefix, int(getseries(f"CX-AWB-{prefix}-", 8)))


def find(scanned: str, required: bool = True):
	"""The shipment for a scanned or typed AWB (or merchant reference), checking the check digit."""
	code = awb.clean(scanned)
	prefix = (setting("awb_prefix") or "CX").strip().upper()
	if code.startswith(prefix) and not awb.valid(code, prefix):
		frappe.throw(_("{0} is not a valid AWB: the check digit does not match.").format(code))
	name = frappe.db.exists("CX Shipment", code) or frappe.db.get_value(
		"CX Shipment", {"reference": scanned}, "name"
	)
	if not name:
		if required:
			frappe.throw(_("No shipment {0}.").format(code))
		return None
	return frappe.get_doc("CX Shipment", name)


# ---------------------------------------------------------------- zones, cards and charges
def zone_areas() -> list[dict]:
	cache = request_cache("zones")
	if "areas" not in cache:
		cache["areas"] = frappe.get_all(
			"CX Zone Area",
			fields=["parent as zone", "postcode_prefix", "city", "remote"],
			order_by="parent, idx",
		)
	return cache["areas"]


def holidays() -> set:
	out = set()
	for line in (setting("holidays") or "").splitlines():
		try:
			out.add(getdate(line.strip()))
		except Exception:
			continue
	return out


def find_card(service: str, from_zone: str | None, to_zone: str | None, merchant: str | None = None):
	"""The merchant's own card, else the most specific active card for the service and zones."""
	if merchant:
		own = frappe.db.get_value("CX Merchant", merchant, "rate_card")
		if own:
			return own
	best, best_score = None, -1
	for c in frappe.get_all(
		"CX Rate Card", filters={"service": service, "is_active": 1}, fields=["name", "from_zone", "to_zone"]
	):
		if (c.from_zone and c.from_zone != from_zone) or (c.to_zone and c.to_zone != to_zone):
			continue
		score = (2 if c.to_zone else 0) + (1 if c.from_zone else 0)
		if score > best_score:
			best, best_score = c.name, score
	return best


def card_dict(name: str) -> dict:
	cache = request_cache("cards")
	if name not in cache:
		card = frappe.get_cached_doc("CX Rate Card", name)
		cache[name] = {
			"slabs": [{"upto_kg": s.upto_kg, "rate": s.rate} for s in card.slabs],
			"additional_per_kg": card.additional_per_kg,
			"additional_step": card.additional_step or 0.5,
			"fuel_pct": card.fuel_pct,
			"cod_pct": card.cod_pct,
			"cod_min": card.cod_min,
			"insurance_pct": card.insurance_pct,
			"remote_fee": card.remote_fee,
		}
	return cache[name]


def quote(
	service, weight, from_zone=None, to_zone=None, merchant=None, cod_amount=0, declared_value=0, remote=False
) -> dict:
	card = find_card(service, from_zone, to_zone, merchant)
	if not card:
		frappe.throw(
			_("No rate card for {0} from {1} to {2}.").format(
				service, from_zone or _("any zone"), to_zone or _("any zone")
			)
		)
	q = rates.quote(
		flt(weight),
		card_dict(card),
		flt(cod_amount),
		flt(declared_value),
		bool(remote),
		setting_float("tax_pct"),
	)
	q["rate_card"] = card
	return q


def promised(doc) -> object:
	service = frappe.get_cached_doc("CX Service", doc.service)
	days = (
		service.days_same_zone
		if doc.origin_zone and doc.origin_zone == doc.destination_zone
		else service.days_other_zone
	)
	cutoff = service.cutoff_time and get_datetime(f"2000-01-01 {service.cutoff_time}").time()
	return transit.promised_date(get_datetime(doc.booked_at), cint(days) or 1, cutoff, holidays())


# ---------------------------------------------------------------- validation
def validate(doc) -> None:
	if not doc.booked_at:
		doc.booked_at = now_datetime()
	if not doc.service:
		doc.service = setting("default_service")
	if not doc.currency:
		doc.currency = default_currency()
	merchant = frappe.get_cached_doc("CX Merchant", doc.merchant)
	if doc.is_new() and not merchant.is_active:
		frappe.throw(_("Merchant {0} is not active.").format(doc.merchant))
	if not doc.sender_name:
		doc.sender_name = merchant.merchant_name
		doc.sender_phone = doc.sender_phone or merchant.phone
		doc.sender_address = doc.sender_address or merchant.pickup_address
		doc.sender_city = doc.sender_city or merchant.pickup_city
		doc.sender_postcode = doc.sender_postcode or merchant.pickup_postcode
	if not doc.origin_hub:
		doc.origin_hub = merchant.pickup_hub
	if flt(doc.cod_amount) < 0 or flt(doc.declared_value) < 0:
		frappe.throw(_("COD and declared value cannot be negative."))
	if flt(doc.cod_amount) and not frappe.get_cached_value("CX Service", doc.service, "cod_allowed"):
		frappe.throw(_("Service {0} does not take cash on delivery.").format(doc.service))
	weigh(doc)
	route(doc)
	if not doc.billing_statement and not doc.charges_deducted:
		price(doc)
	if doc.is_new() or not doc.promised_date:
		doc.promised_date = promised(doc)
	refresh_sla(doc)


def weigh(doc) -> None:
	divisor = setting_float("volumetric_divisor", 5000.0)
	pieces = []
	for p in doc.pieces:
		if flt(p.weight) <= 0 and not (p.length and p.width and p.height):
			frappe.throw(_("Row {0}: give a weight or the dimensions.").format(p.idx))
		p.qty = cint(p.qty) or 1
		p.volumetric = rates.volumetric_kg(flt(p.length), flt(p.width), flt(p.height), divisor)
		pieces.append(
			{"qty": p.qty, "weight": p.weight, "length": p.length, "width": p.width, "height": p.height}
		)
	w = rates.chargeable_kg(pieces, divisor, setting_float("weight_step", 0.5))
	doc.actual_weight, doc.volumetric_weight, doc.chargeable_weight = (
		w["actual"],
		w["volumetric"],
		w["chargeable"],
	)
	doc.piece_count = sum(cint(p.qty) for p in doc.pieces)


def route(doc) -> None:
	areas = zone_areas()
	doc.origin_zone = transit.resolve_zone(doc.sender_postcode, doc.sender_city, areas)
	dest = transit.match_area(doc.receiver_postcode, doc.receiver_city, areas)
	doc.destination_zone = dest["zone"] if dest else None
	doc.remote_area = 1 if dest and dest.get("remote") else 0
	doc.destination_hub = (
		frappe.get_cached_value("CX Zone", doc.destination_zone, "delivery_hub")
		if doc.destination_zone
		else None
	)


def price(doc) -> None:
	q = quote(
		doc.service,
		doc.chargeable_weight,
		doc.origin_zone,
		doc.destination_zone,
		doc.merchant,
		doc.cod_amount,
		doc.declared_value,
		doc.remote_area,
	)
	doc.freight = q["freight"]
	doc.surcharges = round(q["fuel"] + q["cod_fee"] + q["insurance"] + q["remote_fee"], 2)
	doc.tax = q["tax"]
	doc.total_charges = q["total"]


def refresh_sla(doc) -> None:
	delivered = getdate(doc.delivered_at) if doc.status == "Delivered" and doc.delivered_at else None
	if doc.status in ("Cancelled", "Returned", "Return to Origin") or doc.is_return:
		doc.sla_status = ""
		return
	doc.sla_status = transit.sla_status(
		getdate(doc.promised_date) if doc.promised_date else None, today(), delivered
	)


# ---------------------------------------------------------------- status changes
def event(doc, status=None, hub=None, note=None, location=None, public=1, when=None) -> None:
	frappe.get_doc(
		{
			"doctype": "CX Tracking Event",
			"shipment": doc.name,
			"awb": doc.awb,
			"event_time": when or now_datetime(),
			"status": status or doc.status,
			"hub": hub,
			"location": location or (frappe.get_cached_value("CX Hub", hub, "city") if hub else None),
			"note": note,
			"recorded_by": frappe.session.user,
			"public": public,
		}
	).insert(ignore_permissions=True)


def move(doc, status: str, hub=None, note=None, location=None, force=False, **values) -> None:
	"""Change a shipment's status, write the tracking event and save."""
	if doc.status == status and status != "At Hub":
		return
	if not force and not lifecycle.can_move(doc.status, status):
		frappe.throw(
			_("Shipment {0} is {1}; it cannot become {2}.").format(doc.name, _(doc.status), _(status))
		)
	doc.status = status
	if hub:
		doc.current_hub = hub
	doc.update(values)
	doc.flags.status_change = True
	doc.save(ignore_permissions=True)
	event(doc, status, hub, note, location)
	if status == "Out for Delivery":
		from courier_x.utils import notify

		notify.out_for_delivery(doc)


def cancel(doc, reason: str | None = None) -> None:
	if doc.status not in ("Booked",):
		frappe.throw(_("Only shipments not yet picked up can be cancelled."))
	move(doc, "Cancelled", note=reason or _("Cancelled"))


def hand_back(doc) -> None:
	"""A returning parcel has reached its origin hub and goes back to the merchant."""
	if not doc.is_return:
		frappe.throw(_("Only returning shipments can be handed back."))
	if doc.status not in ("At Hub", "Return to Origin"):
		frappe.throw(_("The parcel must be at its origin hub to be handed back."))
	if doc.origin_hub and doc.current_hub != doc.origin_hub:
		frappe.throw(
			_("The parcel is at {0}, not its origin hub {1}.").format(doc.current_hub, doc.origin_hub)
		)
	move(doc, "Returned", hub=doc.current_hub, note=_("Handed back to the sender"))


def refresh_open_slas() -> int:
	"""Hourly: move At Risk and Late flags on open shipments as days pass."""
	changed = 0
	for s in frappe.get_all(
		"CX Shipment",
		filters={"status": ["in", OPEN], "is_return": 0, "promised_date": ["is", "set"]},
		fields=["name", "promised_date", "sla_status"],
	):
		new = transit.sla_status(getdate(s.promised_date), today())
		if new != s.sla_status:
			frappe.db.set_value("CX Shipment", s.name, "sla_status", new, update_modified=False)
			changed += 1
	return changed


def stuck(hours: int | None = None) -> list[dict]:
	"""Open shipments with no scan for a while."""
	hours = hours or setting_int("stuck_hours", 48)
	cutoff = frappe.utils.add_to_date(now_datetime(), hours=-hours)
	return frappe.db.sql(
		"""select s.name, s.status, s.current_hub, max(e.event_time) as last_scan
		from `tabCX Shipment` s left join `tabCX Tracking Event` e on e.shipment = s.name
		where s.status in %(open)s and s.status != 'Booked'
		group by s.name, s.status, s.current_hub having max(e.event_time) < %(cutoff)s or max(e.event_time) is null
		order by last_scan""",
		{"open": OPEN, "cutoff": cutoff},
		as_dict=True,
	)


# ---------------------------------------------------------------- public tracking
def public_view(code: str) -> dict | None:
	"""What anyone with the AWB may see: statuses, cities and dates, no names or addresses."""
	doc = find(code, required=False)
	if not doc:
		return None
	events = frappe.get_all(
		"CX Tracking Event",
		filters={"shipment": doc.name, "public": 1},
		fields=["event_time", "status", "location", "note"],
		order_by="event_time desc",
	)
	return {
		"awb": doc.awb,
		"status": doc.status,
		"service": doc.service,
		"from_city": doc.sender_city,
		"to_city": doc.receiver_city,
		"promised_date": doc.promised_date,
		"delivered_at": doc.delivered_at,
		"received_by": (doc.received_by or "")[:1] + "***" if doc.received_by else None,
		"pieces": doc.piece_count,
		"events": events,
	}
