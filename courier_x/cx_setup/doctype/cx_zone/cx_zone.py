# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class CXZone(Document):
	def validate(self):
		seen = set()
		for a in self.areas:
			if not (a.postcode_prefix or a.city):
				frappe.throw(_("Row {0}: give a postcode prefix or a city.").format(a.idx))
			a.postcode_prefix = (a.postcode_prefix or "").replace(" ", "").upper() or None
			key = (a.postcode_prefix or "", (a.city or "").strip().lower())
			if key in seen:
				frappe.throw(_("Row {0} repeats an area.").format(a.idx))
			seen.add(key)
			if a.postcode_prefix:
				other = frappe.db.get_value(
					"CX Zone Area",
					{"postcode_prefix": a.postcode_prefix, "parent": ["!=", self.name]},
					"parent",
				)
				if other:
					frappe.throw(
						_("Postcode prefix {0} is already in zone {1}.").format(a.postcode_prefix, other)
					)
