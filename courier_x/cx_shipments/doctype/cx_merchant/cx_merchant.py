# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import secrets

import frappe
from frappe import _
from frappe.model.document import Document

from courier_x.utils.roles import require_manager
from courier_x.utils.settings import default_currency, hash_token


class CXMerchant(Document):
	def validate(self):
		self.currency = self.currency or default_currency()

	@frappe.whitelist()
	def generate_api_key(self):
		"""A new key for the merchant API; only its hash is kept, so it is shown once."""
		require_manager()
		key = "cxk_" + secrets.token_urlsafe(24)
		self.db_set({"api_key_hash": hash_token(key), "api_key_hint": key[-4:]})
		return key

	@frappe.whitelist()
	def revoke_api_key(self):
		require_manager()
		self.db_set({"api_key_hash": None, "api_key_hint": None})
		frappe.msgprint(_("The API key no longer works."))
