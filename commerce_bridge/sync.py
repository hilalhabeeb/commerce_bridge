"""One store per site. Only the POST endpoints are callable from Desk."""

import hashlib
import json
from datetime import timedelta
from decimal import Decimal

try:
    import frappe

    post = frappe.whitelist(methods=["POST"])
except ModuleNotFoundError:  # pure domain tests outside a bench
    frappe = None

    def post(fn):
        return fn


from .orders import build_order, check_total
from .woo import Woo


def catalog(woo):
    for product in woo.pages("products", status="publish"):
        path = "products/" + str(int(product["id"]))
        if product["type"] == "variable":
            for row in woo.pages(path + "/variations", status="publish"):
                yield path + "/variations/" + str(int(row["id"])), row
        elif product["type"] == "simple":
            yield path, product


def index(rows):
    result = {}
    for path, row in rows:
        key = (row.get("sku") or "").strip()
        result[key] = None if not key or key in result else (path, row)
    return result


def available(rows):
    return max(
        0,
        int(
            sum(
                Decimal(str(r.get("actual_qty") or 0)) - Decimal(str(r.get("reserved_qty") or 0))
                for r in rows
            )
        ),
    )


def stock_allowed(product, held):
    return not held and product.get("manage_stock") is True and product.get("backorders") == "no"


def enabled(config, mode):
    return bool(config.get({"apply": "manual_sync", "scheduled": "scheduled_sync"}.get(mode, "")))


def action(order, previous):
    if order.get("refunds") or order.get("status") in ("cancelled", "refunded", "failed"):
        return "review"
    if order.get("status") not in ("processing", "completed"):
        return "hold"
    return "existing" if previous.get("sales_order") else "import"


def client(cfg):
    return Woo(cfg.store_url, cfg.get_password("consumer_key"), cfg.get_password("consumer_secret"))


@post
def connect():
    frappe.only_for("System Manager")
    woo = client(frappe.get_single("Bridge Settings"))
    for path in ("orders", "products"):
        next(woo.pages(path, per_page=1), None)
    return "Orders and products are readable."


@post
def run(mode="preview"):
    frappe.only_for("System Manager")
    if mode not in ("preview", "apply"):
        raise ValueError("Choose preview or apply.")
    if mode == "apply" and not frappe.db.get_single_value("Bridge Settings", "manual_sync"):
        frappe.throw("Enable manual sync in Bridge Settings first.")
    return safe_run(mode)


def scheduled():
    if frappe.db.get_single_value("Bridge Settings", "scheduled_sync"):
        safe_run("scheduled")


def safe_run(mode):
    # Keep raw responses out of background traceback locals.
    try:
        return execute(mode)
    except Exception:
        pass
    raise RuntimeError(
        "Sync stopped. Check store access, settings and ERP permissions before retrying."
    )


@post
def resolve(reference):
    frappe.only_for("System Manager")
    doc = frappe.get_doc("Bridge Order", reference)
    if doc.state != "Review":
        frappe.throw("Only cancellation or refund reviews can be resolved.")
    doc.db_set("reviewed", 1)


def execute(mode):
    # Hold a transaction-level row lock until Frappe commits the request or job.
    frappe.db.sql(
        "select field from tabSingles where doctype='Bridge Settings' and field='store_url' for update"
    )
    cfg = frappe.get_single("Bridge Settings")
    write = enabled(cfg.as_dict(), mode)
    if mode != "preview" and not write:
        frappe.throw("Enable this sync mode in Bridge Settings first.")
    woo = client(cfg)
    started = frappe.utils.now_datetime()
    cfg.company_currency = frappe.db.get_value("Company", cfg.company, "default_currency")
    if frappe.db.get_value("Price List", cfg.price_list, "currency") != cfg.currency:
        frappe.throw("Price list currency must match the store.")
    warehouses = list(
        dict.fromkeys(
            [cfg.warehouse]
            + [s.strip() for s in (cfg.extra_warehouses or "").splitlines() if s.strip()]
        )
    )
    for wh in warehouses:
        if not frappe.db.exists(
            "Warehouse", {"name": wh, "company": cfg.company, "is_group": 0, "disabled": 0}
        ):
            frappe.throw("Check warehouse company and status.")
    products = index(catalog(woo))
    items = {
        i.name: i
        for i in frappe.get_all(
            "Item",
            filters={"disabled": 0, "is_sales_item": 1, "has_variants": 0},
            fields=["name", "item_name", "is_stock_item", "stock_uom"],
        )
    }
    report = []
    holds = set()
    # Full replay from the chosen boundary deliberately overlaps every run.
    since = frappe.utils.getdate(cfg.start_date) - timedelta(days=1)
    seen = set()
    for order in woo.pages(
        "orders",
        dp=3,
        after=str(since) + "T23:59:59",
        dates_are_gmt="true",
        orderby="id",
        order="asc",
    ):
        ref = str(int(order["id"]))
        if ref in seen:
            continue
        seen.add(ref)
        held, status = process_order(order, cfg, items, products, write)
        holds.update(held)
        report.append(["Order " + ref, status])
    for prior in frappe.get_all("Bridge Order", fields=["name", "skus", "state", "reviewed"]):
        if prior.name not in seen and not prior.reviewed:
            holds.update(json.loads(prior.skus or "[]"))
            report.append(
                ["Order " + prior.name, "Missing from scan. Check import date and store."]
            )
    for sku in sorted(products.keys() | items.keys()):
        if not products.get(sku) or sku not in items:
            report.append([sku or "(empty SKU)", "Unlinked or duplicate SKU"])
            continue
        path, product = products[sku]
        changes = reconcile(
            cfg, items[sku], product, warehouses, sku in holds or "*" in holds, write
        )
        if "erp_item_name" in changes:
            report.append([sku, "ERP item name: " + changes.pop("erp_item_name")])
        if changes:
            if write:
                current = woo.get(path)
                if current.get("sku") != sku or any(
                    current.get(k) != product.get(k)
                    for k in (*changes, "manage_stock", "backorders")
                ):
                    report.append([sku, "Store changed during scan. Retry after review."])
                    continue
                woo.update(path, changes)
            report.append([sku, json.dumps(changes, ensure_ascii=False)])
    result = {
        "mode": mode,
        "rows": report,
        "orders": len(seen),
        "products": len(products),
        "holds": sorted(holds),
    }
    if write:
        frappe.db.set_single_value("Bridge Settings", "last_run", started)
        frappe.db.set_single_value(
            "Bridge Settings", "last_result", json.dumps(result, ensure_ascii=False)
        )
    return result


def reconcile(cfg, item, product, warehouses, held, write):
    sku = item.name
    changes = {}
    if (
        cfg.sync_stock
        and item.is_stock_item
        and stock_allowed(product, held)
        and not frappe.db.exists("Product Bundle", {"new_item_code": sku, "disabled": 0})
    ):
        rows = frappe.get_all(
            "Bin",
            filters={"item_code": sku, "warehouse": ["in", warehouses]},
            fields=["actual_qty", "reserved_qty"],
        )
        qty = available(rows)
        if qty != product.get("stock_quantity"):
            changes["stock_quantity"] = qty
    if cfg.sync_prices:
        today = frappe.utils.today()
        prices = frappe.get_all(
            "Item Price",
            filters={
                "item_code": sku,
                "price_list": cfg.price_list,
                "selling": 1,
                "currency": cfg.currency,
                "uom": item.stock_uom,
            },
            fields=[
                "price_list_rate",
                "customer",
                "batch_no",
                "valid_from",
                "valid_upto",
                "packing_unit",
            ],
        )
        rates = [
            p.price_list_rate
            for p in prices
            if not p.customer
            and not p.batch_no
            and (p.packing_unit or 0) <= 1
            and (not p.valid_from or str(p.valid_from) <= today)
            and (not p.valid_upto or str(p.valid_upto) >= today)
        ]
        if (
            len(rates) == 1
            and rates[0] > 0
            and Decimal(str(rates[0])) != Decimal(product.get("regular_price") or "0")
        ):
            changes["regular_price"] = format(Decimal(str(rates[0])), "f")
    if (
        product.get("type") == "simple"
        and product.get("name")
        and product["name"] != item.item_name
    ):
        if cfg.name_owner == "ERPNext":
            changes["name"] = item.item_name
        elif cfg.name_owner == "WooCommerce":
            if write:
                doc = frappe.get_doc("Item", sku)
                doc.item_name = product["name"]
                doc.save()
            # Report inbound changes without putting an ERP field in a Woo request.
            changes["erp_item_name"] = product["name"]
    return changes


def matches(doc, lines, warehouse):
    if doc.status in ("Closed", "On Hold", "Cancelled"):
        return False
    expected = sorted((line["sku"].strip(), Decimal(str(line["quantity"]))) for line in lines)
    actual = sorted((row.item_code, Decimal(str(row.stock_qty))) for row in doc.items)
    return (
        bool(expected)
        and expected == actual
        and all(row.warehouse == warehouse for row in doc.items)
    )


def process_order(order, cfg, items, products, write):
    ref = str(int(order["id"]))
    exists = frappe.db.exists("Bridge Order", ref)
    record = frappe.get_doc("Bridge Order", ref) if exists else frappe.new_doc("Bridge Order")
    record.reference = record.remote_id = ref
    lines = order.get("line_items") or []
    keys = {str(line.get("sku") or "").strip() or "*" for line in lines} or {"*"}
    old_keys = set(json.loads(record.skus or "[]"))
    refunds = {
        str(int(row["id"])): str(Decimal(str(row["total"]))) for row in order.get("refunds", [])
    }
    digest = hashlib.sha256(
        json.dumps(
            [
                order.get(k)
                for k in (
                    "currency",
                    "total",
                    "customer_id",
                    "line_items",
                    "fee_lines",
                    "shipping_lines",
                    "total_tax",
                )
            ],
            sort_keys=True,
        ).encode()
    ).hexdigest()
    kind = action(order, record.as_dict())
    refund_text = json.dumps(refunds, sort_keys=True)
    if record.refunds != refund_text or record.modified_remote != order.get("date_modified_gmt"):
        record.reviewed = 0
    record.refunds = refund_text
    record.modified_remote = order.get("date_modified_gmt")
    held = keys | old_keys
    record.skus = json.dumps(sorted(held))
    if kind == "review":
        record.state = "Review"
        record.reason = (
            "Check drafts or prepare a credit note and reverse reservations. No automatic reversal."
        )
        if record.reviewed:
            held = set()
            record.reason = "Review resolved"
    elif kind == "hold":
        record.state = "Waiting"
        record.reason = "Awaiting payment or supported order status"
    elif kind == "existing":
        status = frappe.db.get_value("Sales Order", record.sales_order, "docstatus")
        if record.fingerprint != digest or status not in (0, 1):
            record.state = "Blocked"
            record.reason = "Order changed or ERP document missing/cancelled. Reconcile manually."
        elif status == 1 and matches(
            frappe.get_doc("Sales Order", record.sales_order), lines, cfg.warehouse
        ):
            record.state = "Submitted"
            record.reason = "ERP reservation active"
            held = set()
        else:
            record.state = "Draft"
            record.reason = "Awaiting Sales Order submission"
            if status == 1:
                record.state = "Blocked"
                record.reason = "Verify ERP quantities, warehouse and reservation status."
    else:
        if write:
            frappe.db.savepoint("bridge_order")
        try:
            if any(k not in items or not products.get(k) for k in keys):
                raise ValueError("Unmapped SKU")
            for line in lines:
                path, _ = products[line["sku"].strip()]
                if path != "products/" + str(int(line["product_id"])) + (
                    "/variations/" + str(int(line["variation_id"]))
                    if line.get("variation_id")
                    else ""
                ):
                    raise ValueError("Product identity mismatch")
            uid = int(order.get("customer_id", 0))
            customer = (
                json.loads(cfg.customer_map or "{}").get(str(uid)) if uid else cfg.guest_customer
            )
            if not customer or not frappe.db.exists("Customer", {"name": customer, "disabled": 0}):
                raise ValueError("Missing customer")
            rate = (
                1
                if order["currency"] == cfg.company_currency
                else json.loads(cfg.rates or "{}").get(order["currency"])
            )
            settings = dict(cfg.as_dict(), company_currency=cfg.company_currency)
            payload = build_order(order, settings, customer, rate)
            record.state = "Draft"
            record.reason = "Create draft" if not write else "Draft created"
            if write:
                for row in payload["items"]:
                    unit = items[row["item_code"]].stock_uom
                    row.update(uom=unit, stock_uom=unit, conversion_factor=1)
                from copy import deepcopy

                so = frappe.get_doc(deepcopy(payload)).insert()
                check_total(order, so.grand_total)
                record.sales_order = so.name
                record.fingerprint = digest
                if cfg.draft_invoices:
                    payload.update(
                        doctype="Sales Invoice", posting_date=frappe.utils.today(), update_stock=0
                    )
                    invoice = frappe.get_doc(payload).insert()
                    check_total(order, invoice.grand_total)
                    record.invoice = invoice.name
        except (
            ValueError,
            KeyError,
            TypeError,
            frappe.ValidationError,
            frappe.DoesNotExistError,
            frappe.LinkValidationError,
        ):
            if write:
                frappe.db.rollback(save_point="bridge_order")
            record.sales_order = record.invoice = record.fingerprint = None
            record.state = "Blocked"
            record.reason = (
                "Check SKUs, customer, accounts, currency, taxes and ERP totals. Retry sync."
            )
    if write:
        record.save(ignore_permissions=True)
    return held, record.state + " / " + record.reason
