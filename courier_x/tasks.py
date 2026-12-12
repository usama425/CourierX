"""Scheduled jobs."""

import frappe
from frappe.utils import cint

from courier_x.utils import billing, notify, shipments
from courier_x.utils.settings import setting


def hourly():
	shipments.refresh_open_slas()


def daily():
	shipments.refresh_open_slas()
	notify.daily_alerts()
	if cint(setting("auto_remittances", 1)):
		billing.due_remittances()
	frappe.db.commit()
