import frappe
from frappe import _

from courier_x.utils import shipments
from courier_x.utils.settings import brand_name

no_cache = 1


def get_context(context):
	awb = (frappe.form_dict.get("awb") or "").strip()[:40]
	context.brand = brand_name()
	context.title = _("Track a parcel")
	context.awb = awb
	context.result = None
	context.error = None
	if awb:
		try:
			context.result = shipments.public_view(awb)
		except frappe.ValidationError:
			frappe.clear_messages()
			context.result = None
		if not context.result:
			context.error = _("We could not find parcel {0}. Check the number and try again.").format(awb)
	return context
