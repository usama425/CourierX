"""Integration tests for CourierX (need a site):
bench --site <site> run-tests --app courier_x --module courier_x.tests.test_courier_x"""

import frappe
from frappe.utils import add_days, nowdate

try:
	from frappe.tests import IntegrationTestCase
except ImportError:  # Frappe v14
	from frappe.tests.utils import FrappeTestCase as IntegrationTestCase

from courier_x.utils import awb, billing, operations, shipments
from courier_x.utils.settings import clear_cache, hash_token

HUB_A, HUB_B = "_CX Hub A", "_CX Hub B"
RIDER_USER = "_cx_rider@test.example.com"


def ensure_masters():
	frappe.db.set_single_value(
		"CourierX Settings",
		{
			"awb_prefix": "CX",
			"notify_receivers": 0,
			"require_otp_for_cod": 0,
			"max_attempts": 2,
			"volumetric_divisor": 5000,
			"weight_step": 0.5,
			"tax_pct": 0,
		},
	)
	clear_cache()
	for hub in (HUB_A, HUB_B):
		if not frappe.db.exists("CX Hub", hub):
			frappe.get_doc({"doctype": "CX Hub", "hub_name": hub, "city": hub}).insert()
	for zone, hub, prefix in (("_CX Zone A", HUB_A, "910"), ("_CX Zone B", HUB_B, "920")):
		if not frappe.db.exists("CX Zone", zone):
			frappe.get_doc(
				{
					"doctype": "CX Zone",
					"zone_name": zone,
					"delivery_hub": hub,
					"areas": [{"postcode_prefix": prefix}, {"postcode_prefix": prefix + "9", "remote": 1}],
				}
			).insert()
	if not frappe.db.exists("CX Service", "_CX Test"):
		frappe.get_doc(
			{
				"doctype": "CX Service",
				"service_name": "_CX Test",
				"code": "_CXT",
				"days_same_zone": 1,
				"days_other_zone": 2,
			}
		).insert()
	if not frappe.db.exists("CX Rate Card", "_CX Card"):
		frappe.get_doc(
			{
				"doctype": "CX Rate Card",
				"card_name": "_CX Card",
				"service": "_CX Test",
				"slabs": [{"upto_kg": 1, "rate": 5}, {"upto_kg": 3, "rate": 8}],
				"additional_per_kg": 2,
				"cod_pct": 2,
				"cod_min": 1,
				"remote_fee": 3,
			}
		).insert()
	if not frappe.db.exists("CX Merchant", "_CX Shop"):
		frappe.get_doc(
			{
				"doctype": "CX Merchant",
				"merchant_name": "_CX Shop",
				"pickup_city": HUB_A,
				"pickup_postcode": "91001",
				"pickup_hub": HUB_A,
				"deduct_charges": 1,
			}
		).insert()
	if not frappe.db.exists("User", RIDER_USER):
		frappe.get_doc(
			{"doctype": "User", "email": RIDER_USER, "first_name": "Rider", "send_welcome_email": 0}
		).insert()
	if not frappe.db.exists("CX Rider", RIDER_USER):
		frappe.get_doc(
			{"doctype": "CX Rider", "rider_name": "Test Rider", "user": RIDER_USER, "hub": HUB_B}
		).insert()
	for reason, forces in (("_CX Not home", 0), ("_CX Refused", 1)):
		if not frappe.db.exists("CX Failure Reason", reason):
			frappe.get_doc(
				{
					"doctype": "CX Failure Reason",
					"reason": reason,
					"forces_return": forces,
					"counts_as_attempt": 1,
				}
			).insert()


def shipment(postcode="92001", weight=0.8, cod=0, **kw):
	return frappe.get_doc(
		dict(
			{
				"doctype": "CX Shipment",
				"merchant": "_CX Shop",
				"service": "_CX Test",
				"receiver_name": "Test Receiver",
				"receiver_phone": "123",
				"receiver_address": "1 Test Road",
				"receiver_city": "Testville",
				"receiver_postcode": postcode,
				"cod_amount": cod,
				"pieces": [{"qty": 1, "weight": weight}],
			},
			**kw,
		)
	).insert()


def to_hub_b(doc):
	"""Pick up at A, carry to B on a manifest, receive it."""
	operations.inbound_scan(HUB_A, doc.name)
	m = frappe.get_doc({"doctype": "CX Manifest", "from_hub": HUB_A, "to_hub": HUB_B}).insert()
	operations.manifest_add(m, doc.name)
	operations.dispatch(m)
	m.reload()
	operations.receive_scan(m, doc.name)
	m.reload()
	operations.close_receiving(m)
	return m


def new_run():
	return frappe.get_doc(
		{"doctype": "CX Delivery Run", "rider": RIDER_USER, "hub": HUB_B, "run_date": nowdate()}
	).insert()


class CourierXTestCase(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		ensure_masters()
		self.addCleanup(clear_cache)


class TestBooking(CourierXTestCase):
	def test_awb_routing_and_charges(self):
		doc = shipment(cod=100, pieces=[{"qty": 1, "weight": 0.5, "length": 30, "width": 20, "height": 20}])
		self.assertTrue(awb.valid(doc.name, "CX"))
		self.assertEqual(doc.awb, doc.name)
		self.assertEqual(doc.chargeable_weight, 2.5)  # 2.4 kg by volume, rounded up
		self.assertEqual(
			(doc.origin_zone, doc.destination_zone, doc.destination_hub), ("_CX Zone A", "_CX Zone B", HUB_B)
		)
		self.assertEqual(doc.freight, 8)
		self.assertEqual(doc.surcharges, 2)  # COD 2% of 100
		self.assertTrue(doc.promised_date)
		self.assertEqual(frappe.db.count("CX Tracking Event", {"shipment": doc.name}), 1)
		remote = shipment(postcode="92091")
		self.assertEqual((remote.remote_area, remote.surcharges), (1, 3))
		with self.assertRaises(frappe.ValidationError):
			operations.inbound_scan(
				HUB_A, doc.name[:-1] + str((int(doc.name[-1]) + 1) % 10)
			)  # bad check digit

	def test_status_only_by_scanning(self):
		doc = shipment()
		doc.status = "Delivered"
		with self.assertRaises(frappe.ValidationError):
			doc.save()
		doc.reload()
		shipments.cancel(doc)
		self.assertEqual(frappe.db.get_value("CX Shipment", doc.name, "status"), "Cancelled")


class TestFlow(CourierXTestCase):
	def test_manifest_shortage(self):
		a, b = shipment(), shipment()
		for d in (a, b):
			operations.inbound_scan(HUB_A, d.name)
		m = frappe.get_doc({"doctype": "CX Manifest", "from_hub": HUB_A, "to_hub": HUB_B}).insert()
		operations.manifest_add(m, a.name)
		operations.manifest_add(m, b.name)
		with self.assertRaises(frappe.ValidationError):
			operations.manifest_add(m, a.name)
		operations.dispatch(m)
		m.reload()
		operations.receive_scan(m, a.name)
		m.reload()
		result = operations.close_receiving(m)
		self.assertEqual(result["missing"], [b.name])
		self.assertEqual(frappe.db.get_value("CX Manifest", m.name, "missing_count"), 1)
		self.assertEqual(frappe.db.get_value("CX Shipment", a.name, "status"), "At Hub")
		self.assertEqual(frappe.db.get_value("CX Shipment", b.name, "status"), "In Transit")

	def test_delivery_cod_and_remittance(self):
		doc = shipment(cod=50)
		to_hub_b(doc)
		run = new_run()
		operations.run_add(run, doc.name)
		operations.start_run(run)
		run.reload()
		with self.assertRaises(frappe.ValidationError):
			operations.deliver(run, run.stops[0].name, "Receiver", cod_collected=10)
		operations.deliver(run, run.stops[0].name, "Receiver", cod_collected=50)
		self.assertEqual(frappe.db.get_value("CX Rider", RIDER_USER, "cod_in_hand") >= 50, True)
		run.reload()
		operations.complete_run(run)
		run.reload()
		self.assertEqual(billing.remittance_lines("_CX Shop", nowdate()), [])  # cash not handed in yet
		operations.hand_in_cash(run)
		rem = frappe.get_doc(
			{"doctype": "CX COD Remittance", "merchant": "_CX Shop", "up_to": nowdate()}
		).insert()
		line = next(x for x in rem.lines if x.shipment == doc.name)
		self.assertEqual((line.cod_collected, line.charges), (50, doc.total_charges))
		rem.flags.no_email = True
		rem.submit()
		self.assertTrue(frappe.db.get_value("CX Shipment", doc.name, "charges_deducted"))
		self.assertFalse(
			[x for x in billing.statement_lines("_CX Shop", nowdate(), nowdate()) if x.shipment == doc.name]
		)
		rem.cancel()
		self.assertFalse(frappe.db.get_value("CX Shipment", doc.name, "cod_remittance"))

	def test_failures_and_return(self):
		doc = shipment()
		to_hub_b(doc)
		run = new_run()
		operations.run_add(run, doc.name)
		operations.start_run(run)
		run.reload()
		self.assertEqual(operations.fail(run, run.stops[0].name, "_CX Not home")["next"], "At Hub")
		run.reload()
		operations.complete_run(run)
		self.assertEqual(frappe.db.get_value("CX Shipment", doc.name, "status"), "At Hub")
		run2 = new_run()
		operations.run_add(run2, doc.name)
		operations.start_run(run2)
		run2.reload()
		operations.fail(run2, run2.stops[0].name, "_CX Not home")
		run2.reload()
		operations.complete_run(run2)  # second attempt of two: back to the sender
		ship = frappe.get_doc("CX Shipment", doc.name)
		self.assertEqual((ship.status, ship.is_return, ship.attempts), ("Return to Origin", 1, 2))
		with self.assertRaises(frappe.ValidationError):
			shipments.hand_back(ship)  # not at the origin hub yet
		m = frappe.get_doc({"doctype": "CX Manifest", "from_hub": HUB_B, "to_hub": HUB_A}).insert()
		operations.manifest_add(m, doc.name)
		operations.dispatch(m)
		m.reload()
		operations.receive_scan(m, doc.name)
		shipments.hand_back(frappe.get_doc("CX Shipment", doc.name))
		self.assertEqual(frappe.db.get_value("CX Shipment", doc.name, "status"), "Returned")

	def test_delivery_code(self):
		frappe.db.set_single_value("CourierX Settings", "require_otp_for_cod", 1)
		clear_cache()
		self.addCleanup(frappe.db.set_single_value, "CourierX Settings", "require_otp_for_cod", 0)
		doc = shipment(cod=20, receiver_email="receiver@test.example.com")
		to_hub_b(doc)
		run = new_run()
		operations.run_add(run, doc.name)
		operations.start_run(run)
		self.assertTrue(frappe.db.get_value("CX Shipment", doc.name, "otp_hash"))
		run.reload()
		with self.assertRaises(frappe.ValidationError):
			operations.deliver(run, run.stops[0].name, "R", 20, otp="000000x")
		frappe.db.set_value("CX Shipment", doc.name, "otp_hash", hash_token("424242"))
		operations.deliver(run, run.stops[0].name, "R", 20, otp="424242")
		self.assertEqual(frappe.db.get_value("CX Shipment", doc.name, "status"), "Delivered")


class TestBilling(CourierXTestCase):
	def test_statement(self):
		doc = shipment()
		st = frappe.get_doc(
			{
				"doctype": "CX Billing Statement",
				"merchant": "_CX Shop",
				"from_date": add_days(nowdate(), -1),
				"to_date": nowdate(),
			}
		).insert()
		self.assertIn(doc.name, [x.shipment for x in st.lines])
		st.submit()
		self.assertEqual(frappe.db.get_value("CX Shipment", doc.name, "billing_statement"), st.name)
		st.cancel()
		self.assertFalse(frappe.db.get_value("CX Shipment", doc.name, "billing_statement"))

	def test_public_view_hides_people(self):
		doc = shipment()
		view = shipments.public_view(doc.name)
		self.assertEqual(view["status"], "Booked")
		self.assertNotIn("receiver_name", view)
		self.assertNotIn("receiver_address", view)
