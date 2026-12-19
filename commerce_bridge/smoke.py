"""Read-only checks for a fresh disposable bench with no store set up."""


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
