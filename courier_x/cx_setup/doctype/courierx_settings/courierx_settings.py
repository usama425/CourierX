# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

from courier_x.utils.settings import clear_cache


class CourierXSettings(Document):
	def validate(self):
		self.awb_prefix = (self.awb_prefix or "CX").strip().upper()
		if not self.awb_prefix.isalpha() or len(self.awb_prefix) > 4:
			frappe.throw(_("The AWB prefix must be one to four letters."))
		if cint(self.max_attempts) < 1:
			self.max_attempts = 1
		if (self.volumetric_divisor or 0) <= 0:
			frappe.throw(_("The volumetric divisor must be more than zero."))

	def on_update(self):
		clear_cache()
