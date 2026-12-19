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
