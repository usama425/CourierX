# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from courier_x.utils import operations
from courier_x.utils.roles import has_any, require_finance, require_hub


class CXDeliveryRun(Document):
	def validate(self):
		if not self.currency:
			from courier_x.utils.settings import default_currency

			self.currency = default_currency()
		operations.run_totals(self)

	def on_trash(self):
		if self.status != "Planned":
			frappe.throw(_("Started runs cannot be deleted."))

	def check_rider(self):
		if not has_any("CX Manager", "CX Operations", "CX Hub Staff") and operations.my_rider() != self.rider:
			frappe.throw(_("This run belongs to another rider."), frappe.PermissionError)

	@frappe.whitelist()
	def add(self, awb: str):
		require_hub()
		return operations.run_add(self, awb)

	@frappe.whitelist()
	def optimise(self):
		require_hub()
		operations.order_stops(self)
		self.save()

	@frappe.whitelist()
	def start(self):
		self.check_rider()
		operations.start_run(self)

	@frappe.whitelist()
	def deliver(
		self,
		stop: str,
		received_by: str,
		cod_collected=0,
		otp: str | None = None,
		pod_photo: str | None = None,
	):
		self.check_rider()
		return operations.deliver(self, stop, received_by, cod_collected, otp, pod_photo)

	@frappe.whitelist()
	def fail(self, stop: str, reason: str, note: str | None = None):
		self.check_rider()
		return operations.fail(self, stop, reason, note)

	@frappe.whitelist()
	def complete(self):
		self.check_rider()
		operations.complete_run(self)

	@frappe.whitelist()
	def hand_in_cash(self):
		if not has_any("CX Manager", "CX Hub Staff", "CX Finance"):
			require_finance()
		operations.hand_in_cash(self)
