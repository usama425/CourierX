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
