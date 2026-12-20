"""Rollback-only checks for a fresh disposable bench with no store set up."""


def verify():
    import frappe

    from commerce_bridge import sync

    settings = frappe.get_single("Bridge Settings")
    assert not settings.manual_sync and not settings.scheduled_sync
    assert frappe.get_meta("Bridge Order").has_field("sales_order")
    assert not settings.store_url
    sync.scheduled()
    try:
        sync.run("apply")
    except frappe.ValidationError:
        pass
    else:
        raise AssertionError("Manual apply must be disabled")
    print("Bridge installation and disabled-write guards verified")

    # Exercise actual DocType naming, permissions and replay against MariaDB.
    order = {
        "id": 800101,
        "status": "refunded",
        "line_items": [{"sku": "DEMO"}],
        "refunds": [{"id": 901, "total": "-1.250"}],
        "date_modified_gmt": "2026-01-01T00:00:00",
    }
    assert not frappe.db.exists("Bridge Order", "800101")
    try:
        held, _ = sync.process_order(order, settings, {}, {}, False)
        assert held == {"DEMO"} and not frappe.db.exists("Bridge Order", "800101")
        for _ in range(2):
            sync.process_order(order, settings, {}, {}, True)
        assert frappe.db.count("Bridge Order", {"reference": "800101"}) == 1
        sync.resolve("800101")
        assert not sync.process_order(order, settings, {}, {}, True)[0]
        order["refunds"].append({"id": 902, "total": "-1"})
        assert sync.process_order(order, settings, {}, {}, True)[0] == {"DEMO"}
    finally:
        frappe.db.rollback()
    print("Refund review, replay and hold release verified")


def verify_import():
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
                item_code="BRIDGE-DEMO",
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
        order = dict(
            id=900101,
            status="processing",
            currency="USD",
            customer_id=0,
            date_created=str(frappe.utils.today()) + "T10:00:00",
            line_items=[
                dict(
                    sku=item.name,
                    product_id=71,
                    quantity=2,
                    subtotal="10",
                    total="10",
                    total_tax="0",
                )
            ],
            shipping_lines=[],
            fee_lines=[],
            discount_total="0",
            shipping_total="0",
            total_tax="0",
            total="10",
        )
        with (
            patch.object(sync, "client") as factory,
            patch.object(frappe, "get_single", return_value=cfg) as singleton,
        ):
            # Keep other singleton reads on the real framework during document validation.
            singleton.side_effect = lambda name: (
                cfg if name == "Bridge Settings" else frappe.get_doc(name, name)
            )
            woo = factory.return_value
            woo.pages.side_effect = lambda path, **kw: iter(
                [order] if path == "orders" else [dict(id=71, sku=item.name, type="simple")]
            )
            sync.execute("preview")
            assert not frappe.db.count("Sales Order")
            for _ in range(2):
                result = sync.execute("apply")
                assert item.name in result["holds"], result
                assert frappe.db.count("Sales Order") == 1, (result, frappe.get_message_log())
                assert frappe.db.count("Sales Invoice") == 1
            order["status"] = "on-hold"
            assert item.name in sync.execute("apply")["holds"]
            assert frappe.db.get_value("Bridge Order", "900101", "state") == "Waiting"
            order["status"] = "processing"
            sync.execute("apply")
            assert frappe.db.get_value("Bridge Order", "900101", "state") == "Draft"
            assert frappe.db.count("Sales Order") == frappe.db.count("Sales Invoice") == 1
            woo.update.assert_not_called()
            for name in ("Sales Order", "Sales Invoice"):
                assert tuple(frappe.db.get_value(name, {}, ["docstatus", "grand_total"])) == (0, 10)
    finally:
        frappe.db.rollback()
    print("Preview, actual ERP drafts and duplicate protection verified")
