# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from courier_x.utils import billing


class CXCODRemittance(Document):
	def validate(self):
		billing.fill_remittance(self)

	def on_submit(self):
		billing.submit_remittance(self)
		if not self.flags.no_email:
			from courier_x.utils import notify

			notify.remittance_sent(self)

	def on_cancel(self):
		billing.cancel_remittance(self)
