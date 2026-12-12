# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from courier_x.utils.roles import RIDER
from courier_x.utils.settings import default_currency


class CXRider(Document):
	def validate(self):
		self.currency = self.currency or default_currency()

	def after_insert(self):
		import frappe

		user = frappe.get_doc("User", self.user)
		if RIDER not in [r.role for r in user.roles]:
			user.add_roles(RIDER)
