"""CourierX Settings, cached for the request, and a few site-wide helpers."""

from contextlib import contextmanager

import frappe
from frappe import _
from frappe.utils import cint, flt, get_url, getdate, nowdate

SETTINGS = "CourierX Settings"

# Where the desk lives: /desk from Frappe v16, /app before
DESK = "/desk"


def today():
	"""Today, or the day a simulation (demo data, tests) has set in frappe.flags.courier_x_today."""
	return getdate(frappe.flags.courier_x_today or nowdate())


def get_settings():
	return frappe.get_cached_doc(SETTINGS)


def setting(fieldname: str, default=None):
	value = get_settings().get(fieldname)
	return default if value in (None, "") else value


def setting_int(fieldname: str, default: int = 0) -> int:
	value = get_settings().get(fieldname)
	return default if value in (None, "") else cint(value)


def setting_float(fieldname: str, default: float = 0.0) -> float:
	value = get_settings().get(fieldname)
	return default if value in (None, "") else flt(value)


def require_setting(fieldname: str, label: str):
	value = setting(fieldname)
	if not value:
		frappe.throw(_("Set {0} in {1} first.").format(_(label), settings_link()))
	return value


def default_currency() -> str:
	"""The currency donations are recorded in unless one is given."""
	return (
		setting("currency")
		or frappe.db.get_default("currency")
		or frappe.db.get_single_value("System Settings", "currency")
		or "USD"
	)


def has_erpnext() -> bool:
	return "erpnext" in frappe.get_installed_apps()


def has_payments() -> bool:
	return "payments" in frappe.get_installed_apps()


def desk_url(path: str = "", full: bool = False) -> str:
	"""A link into the desk, e.g. desk_url("cx-shipment") → /desk/cx-shipment."""
	url = DESK + ("/" + path.lstrip("/") if path else "")
	return get_url(url) if full else url


def form_url(doctype: str, name: str, full: bool = False) -> str:
	return desk_url(f"{frappe.scrub(doctype).replace('_', '-')}/{name}", full=full)


def settings_link() -> str:
	url = desk_url("courierx-settings")
	label = _("CourierX Settings")
	return f'<a href="{url}">{label}</a>'


def brand_name() -> str:
	return setting("company_name") or "CourierX"


def site_secret() -> str:
	"""Secret for links sent by email: the site's encryption key, never shown anywhere."""
	from frappe.utils.password import get_encryption_key

	return get_encryption_key()


def hash_token(token: str) -> str:
	"""Links sent to visitors carry a random token; only this keyed hash of it is stored."""
	import hashlib
	import hmac

	return hmac.new(site_secret().encode(), (token or "").encode(), hashlib.sha256).hexdigest()


def keep_writes() -> None:
	"""Frappe rolls back the database after GET requests; pages that record something must ask to keep it."""
	frappe.local.flags.commit = True


@contextmanager
def run_as(user: str = "Administrator"):
	"""Do work that checks the session user's permissions (invoices) from a guest page
	or a scheduled job, then switch back."""
	previous = frappe.session.user
	frappe.set_user(user)
	try:
		yield
	finally:
		frappe.set_user(previous)


def _cache() -> dict:
	if not hasattr(frappe.local, "courier_x_cache"):
		frappe.local.courier_x_cache = {}
	return frappe.local.courier_x_cache


def request_cache(key: str) -> dict:
	"""A dict that lives for the current request (or test), for lookups done many times."""
	return _cache().setdefault(key, {})


def clear_cache():
	if hasattr(frappe.local, "courier_x_cache"):
		del frappe.local.courier_x_cache
