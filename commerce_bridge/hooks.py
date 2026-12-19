app_name = "commerce_bridge"
app_title = "Commerce Bridge"
app_publisher = "Hilal Habeeb"
app_description = "Review WooCommerce orders and inventory in ERPNext"
app_email = "hilalhabeeb@users.noreply.github.com"
app_license = "GPL-3.0-or-later"
required_apps = ["erpnext"]
scheduler_events = {"cron": {"*/15 * * * *": ["commerce_bridge.sync.scheduled"]}}
