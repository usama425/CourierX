"""Pure tests for AWBs, rates, transit times, status rules, reconciliation and COD (no database needed).

Run with: bench --site <site> run-tests --app courier_x --module courier_x.tests.test_calculations
"""

import unittest
from datetime import date, datetime, time

from courier_x.utils import awb, barcode, lifecycle, rates, reconcile, transit

CARD = {
	"slabs": [{"upto_kg": 0.5, "rate": 5}, {"upto_kg": 1, "rate": 7}, {"upto_kg": 2, "rate": 10}],
	"additional_per_kg": 4,
	"fuel_pct": 10,
	"cod_pct": 2,
	"cod_min": 1,
	"insurance_pct": 0.5,
	"remote_fee": 3,
}


class TestAWB(unittest.TestCase):
	def test_make_and_check(self):
		number = awb.make("CX", 1234)
		self.assertEqual(number, "CX000012342")  # 1234 = 176 x 7 + 2
		self.assertTrue(awb.valid(number, "CX"))
		self.assertFalse(awb.valid("CX000012345", "CX"))
		self.assertFalse(awb.valid("ZZ000012342", "CX"))
		self.assertFalse(awb.valid("CXABC", "CX"))
		self.assertEqual(awb.clean(" cx0000 12342 "), "CX000012342")


class TestBarcode(unittest.TestCase):
	def test_code128(self):
		self.assertEqual(len(barcode.PATTERNS), 107)
		self.assertEqual(len(set(barcode.PATTERNS)), 107)
		self.assertTrue(all(sum(map(int, p)) == 11 for p in barcode.PATTERNS[:106]))
		# "CX1": C=35, X=56, 1=17; check = (104 + 35 + 2*56 + 3*17) % 103 = 302 % 103 = 96
		self.assertEqual(barcode.codes("CX1"), [104, 35, 56, 17, 96, 106])
		self.assertEqual(sum(barcode.modules("CX1")), 11 * 5 + 13)
		self.assertIn("<rect", barcode.svg("CX1"))
		with self.assertRaises(ValueError):
			barcode.codes("é")


class TestRates(unittest.TestCase):
	def test_weights(self):
		self.assertEqual(rates.volumetric_kg(50, 40, 30), 12.0)
		w = rates.chargeable_kg(
			[{"qty": 2, "weight": 1.2, "length": 20, "width": 20, "height": 20}, {"qty": 1, "weight": 0.3}]
		)
		# piece 1: 1.6 kg by volume beats 1.2 kg, twice; piece 2: 0.3 kg
		self.assertEqual((w["actual"], w["volumetric"], w["chargeable"]), (2.7, 3.2, 3.5))
		self.assertEqual(rates.round_up(0), 0.5)

	def test_slabs(self):
		self.assertEqual(rates.slab_charge(0.4, CARD["slabs"]), 5)
		self.assertEqual(rates.slab_charge(1, CARD["slabs"]), 7)
		self.assertEqual(rates.slab_charge(3.2, CARD["slabs"], 4), 10 + 3 * 4 * 0.5)
		with self.assertRaises(ValueError):
			rates.slab_charge(1, [])

	def test_quote(self):
		q = rates.quote(1, CARD, cod_amount=20, declared_value=400, remote=True, tax_pct=5)
		self.assertEqual(
			(q["freight"], q["fuel"], q["cod_fee"], q["insurance"], q["remote_fee"]), (7, 0.7, 1, 2, 3)
		)
		self.assertEqual(q["net"], 13.7)
		self.assertEqual((q["tax"], q["total"]), (0.69, 14.39))
		self.assertEqual(rates.quote(1, CARD, cod_amount=500)["cod_fee"], 10)


class TestTransit(unittest.TestCase):
	def test_zones(self):
		areas = [
			{"zone": "Metro", "postcode_prefix": "75"},
			{"zone": "Metro Core", "postcode_prefix": "7550"},
			{"zone": "North", "city": "Lahore"},
		]
		self.assertEqual(transit.resolve_zone("75500", None, areas), "Metro Core")
		self.assertEqual(transit.resolve_zone("75100", None, areas), "Metro")
		self.assertEqual(transit.resolve_zone(None, "lahore", areas), "North")
		self.assertIsNone(transit.resolve_zone("10000", "Quetta", areas))
		self.assertEqual(transit.match_area("7550 1", None, areas)["postcode_prefix"], "7550")

	def test_eta_and_sla(self):
		self.assertEqual(
			transit.add_business_days(date(2026, 12, 12), 1), date(2026, 12, 14)
		)  # Saturday + 1 skips Sunday
		self.assertEqual(
			transit.add_business_days(date(2026, 12, 10), 2, {date(2026, 12, 11)}), date(2026, 12, 14)
		)
		self.assertEqual(transit.promised_date(datetime(2026, 12, 9, 10), 1, time(17)), date(2026, 12, 10))
		self.assertEqual(transit.promised_date(datetime(2026, 12, 9, 18), 1, time(17)), date(2026, 12, 11))
		self.assertEqual(transit.sla_status(date(2026, 12, 10), date(2026, 12, 9)), "On Time")
		self.assertEqual(transit.sla_status(date(2026, 12, 10), date(2026, 12, 10)), "At Risk")
		self.assertEqual(transit.sla_status(date(2026, 12, 10), date(2026, 12, 11)), "Late")
		self.assertEqual(
			transit.sla_status(date(2026, 12, 10), date(2026, 12, 20), date(2026, 12, 10)), "On Time"
		)
		self.assertEqual(transit.sla_status(None, date(2026, 12, 20)), "")


class TestLifecycle(unittest.TestCase):
	def test_moves(self):
		self.assertTrue(lifecycle.can_move("Booked", "Picked Up"))
		self.assertTrue(lifecycle.can_move("Out for Delivery", "Delivered"))
		self.assertFalse(lifecycle.can_move("Delivered", "At Hub"))
		self.assertFalse(lifecycle.can_move("Booked", "Delivered"))
		self.assertEqual(lifecycle.after_failure(1, 3), "At Hub")
		self.assertEqual(lifecycle.after_failure(3, 3), "Return to Origin")
		self.assertEqual(lifecycle.after_failure(1, 3, reason_forces_return=True), "Return to Origin")
		self.assertEqual(lifecycle.first_attempt_rate(8, 10), 80.0)
		self.assertIsNone(lifecycle.first_attempt_rate(0, 0))


class TestReconcile(unittest.TestCase):
	def test_manifest_and_cod(self):
		r = reconcile.reconcile(["A", "B", "C"], ["B", "C", "D"])
		self.assertEqual((r["matched"], r["missing"], r["extra"]), (["B", "C"], ["A"], ["D"]))
		pay = reconcile.remittance(
			[{"cod_collected": 100, "charges": 8}, {"cod_collected": 50, "charges": 6}]
		)
		self.assertEqual(pay, {"collected": 150, "charges": 14, "payable": 136})
		self.assertEqual(
			reconcile.remittance([{"cod_collected": 100, "charges": 8}], deduct_charges=False)["payable"], 100
		)

	def test_stop_order(self):
		stops = [
			{"key": "far", "lat": 24.90, "lng": 67.0},
			{"key": "near", "lat": 24.86, "lng": 67.0},
			{"key": "none"},
			{"key": "mid", "lat": 24.88, "lng": 67.0},
		]
		order = [s["key"] for s in reconcile.order_stops((24.85, 67.0), stops)]
		self.assertEqual(order, ["near", "mid", "far", "none"])


if __name__ == "__main__":
	unittest.main()
