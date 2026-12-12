# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from courier_x.utils import operations, shipments
from courier_x.utils.roles import require_hub, require_ops


class CXShipment(Document):
	def autoname(self):
		self.awb = shipments.next_awb()
		self.name = self.awb

	def validate(self):
		if not self.is_new() and not self.flags.status_change:
			before = self.get_doc_before_save()
			if before and before.status != self.status:
				frappe.throw(_("Change the status by scanning, not by editing it."))
		shipments.validate(self)

	def after_insert(self):
		shipments.event(self, "Booked", note=_("Shipment booked"))

	def on_trash(self):
		if self.status != "Booked":
			frappe.throw(_("Only shipments not yet picked up can be deleted; cancel it instead."))
		frappe.db.delete("CX Tracking Event", {"shipment": self.name})

	@frappe.whitelist()
	def cancel_shipment(self, reason: str | None = None):
		require_ops()
		shipments.cancel(self, reason)

	@frappe.whitelist()
	def hand_back(self):
		require_hub()
		shipments.hand_back(self)

	@frappe.whitelist()
	def mark_lost(self, note: str | None = None):
		require_ops()
		shipments.move(self, "Lost", note=note or _("Reported lost"), force=True)

	@frappe.whitelist()
	def found(self, hub: str):
		require_hub()
		operations.inbound_scan(hub, self.name)

	@frappe.whitelist()
	def history(self):
		return frappe.get_all(
			"CX Tracking Event",
			filters={"shipment": self.name},
			fields=["event_time", "status", "hub", "location", "note", "recorded_by", "public"],
			order_by="event_time desc",
		)
