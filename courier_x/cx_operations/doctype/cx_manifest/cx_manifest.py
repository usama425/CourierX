# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from courier_x.utils import operations
from courier_x.utils.roles import require_hub


class CXManifest(Document):
	def validate(self):
		if self.from_hub == self.to_hub:
			frappe.throw(_("A manifest goes from one hub to another."))
		operations.manifest_totals(self)

	def on_trash(self):
		if self.status != "Open":
			frappe.throw(_("Dispatched manifests cannot be deleted."))

	@frappe.whitelist()
	def add(self, awb: str):
		require_hub()
		return operations.manifest_add(self, awb)

	@frappe.whitelist()
	def dispatch(self):
		require_hub()
		operations.dispatch(self)

	@frappe.whitelist()
	def receive(self, awb: str):
		require_hub()
		return operations.receive_scan(self, awb)

	@frappe.whitelist()
	def close_receiving(self):
		require_hub()
		return operations.close_receiving(self)
