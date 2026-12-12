# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from courier_x.utils import operations
from courier_x.utils.roles import RIDER, has_any, require_ops


class CXPickupRequest(Document):
	def validate(self):
		if not self.address:
			self.address = frappe.db.get_value("CX Merchant", self.merchant, "pickup_address")
		if self.rider and self.status == "Pending":
			self.status = "Assigned"

	def check_rider(self):
		if (
			has_any(RIDER)
			and not has_any("CX Manager", "CX Operations", "CX Hub Staff")
			and operations.my_rider() != self.rider
		):
			frappe.throw(_("This pickup is assigned to another rider."), frappe.PermissionError)

	@frappe.whitelist()
	def scan(self, awb: str):
		self.check_rider()
		return operations.pickup_scan(self, awb)

	@frappe.whitelist()
	def complete(self):
		self.check_rider()
		operations.complete_pickup(self)

	@frappe.whitelist()
	def cancel_pickup(self):
		require_ops()
		self.status = "Cancelled"
		self.save()
