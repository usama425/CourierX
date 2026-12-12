"""Optional ERPNext billing: a submitted billing statement becomes a draft Sales Invoice for the merchant's customer."""

import frappe
from frappe import _
from frappe.utils import flt

from courier_x.utils.settings import setting


def has_erpnext() -> bool:
	return "erpnext" in frappe.get_installed_apps()


def get_custom_fields() -> dict:
	return {
		"CourierX Settings": [
			{
				"fieldname": "billing_section",
				"label": "Billing (ERPNext)",
				"fieldtype": "Section Break",
				"insert_after": "auto_remittances",
			},
			{
				"fieldname": "company",
				"label": "Company",
				"fieldtype": "Link",
				"options": "Company",
				"insert_after": "billing_section",
			},
			{
				"fieldname": "courier_item",
				"label": "Item for Courier Charges",
				"fieldtype": "Link",
				"options": "Item",
				"insert_after": "company",
			},
		],
		"CX Merchant": [
			{
				"fieldname": "customer",
				"label": "Customer",
				"fieldtype": "Link",
				"options": "Customer",
				"insert_after": "cod_payable",
			},
		],
		"CX Billing Statement": [
			{
				"fieldname": "sales_invoice",
				"label": "Sales Invoice",
				"fieldtype": "Link",
				"options": "Sales Invoice",
				"insert_after": "shipment_count",
				"read_only": 1,
				"no_copy": 1,
			},
		],
	}


def sync_custom_fields():
	if not has_erpnext():
		return
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(get_custom_fields(), ignore_validate=True, update=True)


def statement_invoice(doc) -> str | None:
	if not has_erpnext() or doc.get("sales_invoice"):
		return None
	customer = frappe.db.get_value("CX Merchant", doc.merchant, "customer")
	item, company = setting("courier_item"), setting("company")
	if not customer:
		return None
	if not item or not company:
		doc.add_comment("Comment", _("Not invoiced: set the company and courier item in CourierX Settings."))
		return None
	net = round(flt(doc.total) - flt(doc.tax), 2)
	si = frappe.get_doc(
		{
			"doctype": "Sales Invoice",
			"customer": customer,
			"company": company,
			"posting_date": doc.to_date,
			"due_date": doc.to_date,
			"items": [
				{
					"item_code": item,
					"qty": 1,
					"rate": net,
					"description": _("Courier charges for {0} shipments, {1} to {2} ({3})").format(
						doc.shipment_count, doc.from_date, doc.to_date, doc.name
					),
				}
			],
		}
	)
	si.run_method("set_missing_values")
	for row in si.items:
		row.rate = net
	si.run_method("calculate_taxes_and_totals")
	si.flags.ignore_permissions = True
	si.insert()
	frappe.db.set_value("CX Billing Statement", doc.name, "sales_invoice", si.name, update_modified=False)
	return si.name
