# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from courier_x.utils import billing


class CXBillingStatement(Document):
	def validate(self):
		billing.fill_statement(self)

	def on_submit(self):
		billing.submit_statement(self)

	def on_cancel(self):
		billing.cancel_statement(self)
