"""The merchant API. Each request carries the merchant's key in the X-CourierX-Key header.

POST /api/method/courier_x.merchant_api.create_shipment   book a shipment, returns the AWB and charges
POST /api/method/courier_x.merchant_api.quote             price a parcel without booking it
GET  /api/method/courier_x.merchant_api.track?awb=...     status and tracking events
POST /api/method/courier_x.merchant_api.cancel            cancel a shipment not yet picked up
POST /api/method/courier_x.merchant_api.request_pickup    ask for a pickup
"""

import json

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, flt

from courier_x.utils import rates, shipments, transit
from courier_x.utils.settings import hash_token, run_as, setting, setting_float

FIELDS = (
	"service", "reference", "receiver_name", "receiver_phone", "receiver_email", "receiver_address", "receiver_city",
	"receiver_postcode", "receiver_latitude", "receiver_longitude", "sender_name", "sender_phone", "sender_address",
	"sender_city", "sender_postcode", "cod_amount", "declared_value",
)  # fmt: skip


def merchant() -> str:
	if not cint(setting("api_enabled", 1)):
		frappe.throw(_("The merchant API is switched off."), frappe.PermissionError)
	key = frappe.get_request_header("X-CourierX-Key") or ""
	name = key and frappe.db.get_value(
		"CX Merchant", {"api_key_hash": hash_token(key), "is_active": 1}, "name"
	)
	if not name:
		frappe.throw(_("Missing or wrong API key."), frappe.AuthenticationError)
	return name


def _pieces(pieces) -> list[dict]:
	if isinstance(pieces, str):
		pieces = json.loads(pieces)
	out = []
	for p in pieces or []:
		out.append({k: p.get(k) for k in ("description", "qty", "weight", "length", "width", "height")})
	if not out:
		frappe.throw(_("Send at least one piece with a weight or dimensions."))
	return out


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=600, seconds=60 * 60)
def create_shipment(pieces=None, **data):
	m = merchant()
	values = {k: data.get(k) for k in FIELDS if data.get(k) not in (None, "")}
	if values.get("reference") and frappe.db.exists(
		"CX Shipment", {"merchant": m, "reference": values["reference"], "status": ["!=", "Cancelled"]}
	):
		frappe.throw(
			_("A shipment with reference {0} already exists.").format(values["reference"]),
			frappe.DuplicateEntryError,
		)
	with run_as():
		doc = frappe.get_doc(dict(values, doctype="CX Shipment", merchant=m, pieces=_pieces(pieces)))
		doc.insert(ignore_permissions=True)
	return {
		"awb": doc.awb,
		"status": doc.status,
		"promised_date": str(doc.promised_date),
		"chargeable_weight": doc.chargeable_weight,
		"total_charges": doc.total_charges,
		"currency": doc.currency,
		"tracking_url": frappe.utils.get_url(f"/track?awb={doc.awb}"),
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=1200, seconds=60 * 60)
def quote(
	pieces=None,
	service=None,
	sender_postcode=None,
	sender_city=None,
	receiver_postcode=None,
	receiver_city=None,
	cod_amount=0,
	declared_value=0,
):
	m = merchant()
	w = rates.chargeable_kg(
		_pieces(pieces), setting_float("volumetric_divisor", 5000.0), setting_float("weight_step", 0.5)
	)
	areas = shipments.zone_areas()
	dest = transit.match_area(receiver_postcode, receiver_city, areas)
	service = service or setting("default_service")
	q = shipments.quote(
		service,
		w["chargeable"],
		transit.resolve_zone(sender_postcode, sender_city, areas),
		dest and dest["zone"],
		m,
		flt(cod_amount),
		flt(declared_value),
		bool(dest and dest.get("remote")),
	)
	q.pop("rate_card", None)
	return dict(q, service=service, chargeable_weight=w["chargeable"])


@frappe.whitelist(allow_guest=True, methods=["GET", "POST"])
@rate_limit(limit=3000, seconds=60 * 60)
def track(awb: str):
	m = merchant()
	doc = shipments.find(awb, required=False)
	if not doc or doc.merchant != m:
		frappe.throw(_("No shipment {0}.").format(awb), frappe.DoesNotExistError)
	view = shipments.public_view(doc.name)
	view.update(
		{
			"reference": doc.reference,
			"attempts": doc.attempts,
			"last_failure": doc.last_failure,
			"cod_collected": doc.cod_collected,
			"received_by": doc.received_by,
		}
	)
	return view


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=600, seconds=60 * 60)
def cancel(awb: str, reason: str | None = None):
	m = merchant()
	doc = shipments.find(awb)
	if doc.merchant != m:
		frappe.throw(_("No shipment {0}.").format(awb), frappe.DoesNotExistError)
	with run_as():
		shipments.cancel(doc, reason or _("Cancelled by the merchant"))
	return {"awb": doc.awb, "status": doc.status}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=120, seconds=60 * 60)
def request_pickup(pickup_date=None, window: str = "Afternoon", expected_pieces=0, notes: str | None = None):
	m = merchant()
	with run_as():
		doc = frappe.get_doc(
			{
				"doctype": "CX Pickup Request",
				"merchant": m,
				"pickup_date": pickup_date or frappe.utils.nowdate(),
				"window": window,
				"expected_pieces": cint(expected_pieces),
				"notes": notes,
			}
		).insert(ignore_permissions=True)
	return {"pickup": doc.name, "status": doc.status}
