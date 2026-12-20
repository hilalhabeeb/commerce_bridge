import json
import socket
from pathlib import Path
from commerce_bridge.woo import Woo


def run():
    """Only the clean Actions site is allowed to create these synthetic fixtures."""
    import frappe
    from unittest.mock import patch
    from commerce_bridge import sync

    if frappe.local.site != "test.localhost" or frappe.db.count("Company"):
        raise RuntimeError("Use an empty disposable test.localhost site")
    try:
        from frappe.desk.page.setup_wizard.setup_wizard import setup_complete

        year = frappe.utils.getdate().year
        setup_complete(
            dict(
                currency="USD",
                full_name="Example User",
                company_name="Example Shop",
                timezone="America/New_York",
                company_abbr="EXS",
                industry="Manufacturing",
                country="United States",
                fy_start_date=f"{year}-01-01",
                fy_end_date=f"{year}-12-31",
                language="english",
                company_tagline="Testing",
                email="test@example.com",
                password=frappe.generate_hash(length=24),
                chart_of_accounts="Standard",
            )
        )
        frappe.set_user("Administrator")
        company = frappe.get_doc("Company", "Example Shop")
        warehouse = frappe.db.get_value(
            "Warehouse", {"company": company.name, "is_group": 0}, "name"
        )
        customer = frappe.get_doc(
            dict(
                doctype="Customer",
                customer_name="Example Guest",
                customer_group="Individual",
                customer_type="Individual",
                territory="All Territories",
            )
        ).insert()
        item = frappe.get_doc(
            dict(
                doctype="Item",
                item_code="CANVAS-BLUE",
                item_name="Sample",
                stock_uom="Nos",
                item_group="Products",
                is_stock_item=1,
            )
        ).insert()
        cfg = frappe.get_single("Bridge Settings")
        cfg.update(
            dict(
                store_url="https://shop.example",
                company=company.name,
                currency="USD",
                warehouse=warehouse,
                price_list="Standard Selling",
                guest_customer=customer.name,
                cost_center=company.cost_center,
                start_date=frappe.utils.today(),
                draft_invoices=1,
                manual_sync=1,
            )
        )
        frappe.db.set_value("Price List", "Standard Selling", "currency", "USD")
        frappe.get_doc(
            dict(
                doctype="Item",
                item_code="CORD-10M",
                item_name="Cord",
                stock_uom="Nos",
                item_group="Products",
                is_stock_item=1,
            )
        ).insert()
        cfg.sync_stock = 1
        cfg.start_date = frappe.utils.add_days(frappe.utils.today(), -1)
        woo = Woo("https://shop", *json.loads(Path("/tmp/demo.json").read_text()))
        report = {}
        with (
            patch("commerce_bridge.woo._public_address", return_value=socket.gethostbyname("shop")),
            patch.object(sync, "client", return_value=woo),
            patch.object(
                frappe,
                "get_single",
                side_effect=lambda name: (
                    cfg if name == "Bridge Settings" else frappe.get_doc(name, name)
                ),
            ),
        ):
            order = next(woo.pages("orders"))
            ref = str(order["id"])
            report["preview"] = sync.execute("preview")
            assert not frappe.db.count("Sales Order")
            assert report["preview"]["holds"] == ["CANVAS-BLUE"], report
            report["apply"] = sync.execute("apply")
            report["replay"] = sync.execute("apply")
            assert frappe.db.count("Sales Order") == frappe.db.count("Sales Invoice") == 1, (
                report,
                frappe.get_message_log(),
            )
            for dt in ("Sales Order", "Sales Invoice"):
                doc = frappe.get_doc(dt, frappe.db.get_value(dt, {}, "name"))
                assert doc.docstatus == 0 and doc.grand_total == 50
                report[dt] = [doc.name, doc.grand_total, doc.currency]
            stock = {r["sku"]: r["stock_quantity"] for r in woo.pages("products")}
            assert stock["CORD-10M"] == 0 and stock["CANVAS-BLUE"] == 10, stock
            woo.update("orders/" + ref, {"status": "on-hold"})
            report["waiting"] = sync.execute("apply")
            assert frappe.db.get_value("Bridge Order", ref, "state") == "Waiting"
            woo.update("orders/" + ref, {"status": "cancelled"})
            report["review"] = sync.execute("apply")
            assert frappe.db.get_value("Bridge Order", ref, "state") == "Review"
            report["stock"] = stock
            Path("/tmp/report.json").write_text(json.dumps(report, indent=2))
        # Only synthetic records and nonfunctional placeholders reach the browser.
        values = {f.fieldname: cfg.get(f.fieldname) for f in cfg.meta.fields if f.fieldtype in (
            "Data", "Link", "Date", "Check", "Select"
        )}
        cfg = frappe.get_single("Bridge Settings")
        cfg.update(values)
        cfg.consumer_key = cfg.consumer_secret = "example-only"
        cfg.manual_sync = 0
        cfg.last_result = json.dumps(report["review"])
        cfg.last_run = frappe.utils.now_datetime()
        cfg.save()
        frappe.db.commit()
    finally:
        frappe.db.rollback()
