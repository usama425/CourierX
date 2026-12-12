# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


class CXService(Document):
	def validate(self):
		self.code = (self.code or "").strip().upper()
		if cint(self.days_same_zone) < 0 or cint(self.days_other_zone) < cint(self.days_same_zone):
			frappe.throw(_("Days between zones cannot be fewer than days within a zone."))
