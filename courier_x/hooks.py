app_name = "courier_x"
app_title = "CourierX"
app_publisher = "Usama Abdullah"
app_description = "Courier and parcel operations: rate cards, AWBs, pickups, hub scanning, manifests, rider runs with proof of delivery, returns, SLAs, COD remittances, billing, public tracking and a merchant API"
app_email = "uabdullah425@gmail.com"
app_license = "MIT"
required_apps = ["frappe"]

add_to_apps_screen = [
	{
		"name": "courier_x",
		"logo": "/assets/courier_x/images/courierx-logo.svg",
		"title": "CourierX",
		"route": "/desk/courierx",
		"has_permission": "courier_x.utils.roles.has_app_permission",
	}
]

# Assets
app_include_css = "/assets/courier_x/css/courier_x.css"
app_include_js = "/assets/courier_x/js/courier_x.js"
web_include_css = "/assets/courier_x/css/courier_x_web.css"

# Installation
after_install = "courier_x.install.after_install"
after_migrate = "courier_x.install.after_migrate"
before_uninstall = "courier_x.install.before_uninstall"
before_tests = "courier_x.install.before_tests"

# Scheduled jobs (anyone can follow a parcel by its AWB at /track)
scheduler_events = {
	# At Risk and Late flags as days pass
	"hourly": ["courier_x.tasks.hourly"],
	# alerts for late and stuck parcels and riders holding cash, COD remittances that are due
	"daily": ["courier_x.tasks.daily"],
}

jinja = {
	"methods": ["courier_x.utils.labels.barcode_data_uri", "courier_x.utils.labels.tracking_qr_data_uri"]
}

# Riders only see their own work
permission_query_conditions = {
	"CX Delivery Run": "courier_x.utils.permissions.run_query",
	"CX Pickup Request": "courier_x.utils.permissions.pickup_query",
	"CX Shipment": "courier_x.utils.permissions.shipment_query",
}
has_permission = {
	"CX Delivery Run": "courier_x.utils.permissions.has_run_permission",
	"CX Pickup Request": "courier_x.utils.permissions.has_pickup_permission",
	"CX Shipment": "courier_x.utils.permissions.has_shipment_permission",
}
