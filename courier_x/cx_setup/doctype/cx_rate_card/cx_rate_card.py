# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from courier_x.utils.settings import default_currency


class CXRateCard(Document):
	def validate(self):
		self.currency = self.currency or default_currency()
		if not self.slabs:
			frappe.throw(_("Add at least one weight slab."))
		self.slabs.sort(key=lambda s: flt(s.upto_kg))
		last = 0.0
		for i, s in enumerate(self.slabs, 1):
			s.idx = i
			if flt(s.upto_kg) <= last:
				frappe.throw(_("Slab weights must rise: {0} kg repeats or is zero.").format(s.upto_kg))
			last = flt(s.upto_kg)
		clash = frappe.db.exists(
			"CX Rate Card",
			{
				"service": self.service,
				"from_zone": self.from_zone or ["is", "not set"],
				"to_zone": self.to_zone or ["is", "not set"],
				"is_active": 1,
				"name": ["!=", self.name],
			},
		)
		if clash and self.is_active:
			frappe.throw(_("Rate card {0} already covers this service and these zones.").format(clash))
