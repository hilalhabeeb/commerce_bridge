import json

import frappe
from frappe.model.document import Document


class BridgeSettings(Document):
    def validate(self):
        for key in ("customer_map", "rates"):
            if not isinstance(json.loads(self.get(key) or "{}"), dict):
                frappe.throw("Use JSON objects for customer mappings and rates.")
        self.store_url = self.store_url.strip().rstrip("/")
        old = frappe.db.get_single_value(self.doctype, "store_url")
        if old and old != self.store_url:
            frappe.throw("Store URL is fixed to protect credentials and imported orders.")
        if not self.store_url.startswith("https://"):
            frappe.throw("Enter an HTTPS store URL.")
        if self.scheduled_sync and not self.start_date:
            frappe.throw("Choose an import start date.")
