"""Translate Woo REST orders without importing Frappe or copying billing data."""

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation


def _required(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing order mapping")
    return value.strip()


def _number(value):
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        raise ValueError("Invalid numeric field") from None
    if not number.is_finite() or number < 0 or number >= 10**14 or number.as_tuple().exponent < -18:
        raise ValueError("Unsupported numeric field")
    return number


def _currency(order):
    currency = _required(order.get("currency"))
    if not re.fullmatch("[A-Z]{3}", currency):
        raise ValueError("Invalid currency")
    return currency


def _money(value, currency):
    places = 2
    if currency in {"BHD", "IQD", "JOD", "KWD", "LYD", "OMR", "TND"}:
        places = 3
    elif currency in [
        "BIF",
        "CLP",
        "DJF",
        "GNF",
        "ISK",
        "JPY",
        "KMF",
        "KRW",
        "PYG",
        "RWF",
        "UGX",
        "VND",
        "VUV",
        "XAF",
        "XOF",
        "XPF",
    ]:
        places = 0
    number = _number(value)
    if number != number.quantize(Decimal(1).scaleb(-places)):
        raise ValueError("Unsupported currency precision")
    return number


def check_total(order, actual):
    """Run after ERP recalculation, before committing either draft."""
    currency = _currency(order)
    if _money(order.get("total"), currency) != _money(actual, currency):
        raise ValueError("Order total mismatch")


def _rows(order, key):
    rows = order.get(key)
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("Missing or invalid order rows")
    return rows


def build_order(order, settings, customer, rate):
    """Caller resolves identities, handles refunds and verifies existing item codes."""
    if not isinstance(order, dict) or not isinstance(settings, dict):
        raise ValueError("Invalid input")
    currency = _currency(order)
    conversion = _number(rate)
    domestic = currency == _required(settings.get("company_currency"))
    if currency != settings.get("currency") or not conversion or (domestic and conversion != 1):
        raise ValueError("Check currency and exchange rate")
    try:
        day = datetime.fromisoformat(order.get("date_created")).date().isoformat()
    except (TypeError, ValueError):
        raise ValueError("Invalid order date") from None

    def amount(row, key):
        return _money(row.get(key), currency)

    def reconcile(key, expected):
        if amount(order, key) != expected:
            raise ValueError(f"Mismatch in {key}")

    warehouse = _required(settings.get("warehouse"))
    items = []
    net = discount = tax = tax_discount = Decimal(0)
    for row in _rows(order, "line_items"):
        qty = _number(row.get("quantity"))
        subtotal, total = amount(row, "subtotal"), amount(row, "total")
        if not qty or total > subtotal:
            raise ValueError("Invalid quantity or discount")
        vat = amount(row, "total_tax")
        if "subtotal_tax" in row or "discount_tax" in order:
            before = amount(row, "subtotal_tax")
            if before < vat:
                raise ValueError("Invalid tax discount")
            tax_discount += before - vat
        tax += vat
        discount += subtotal - total
        net += total
        # Woo line totals are already net of coupons and exclude VAT.
        items.append(
            dict(
                item_code=_required(row.get("sku")),
                qty=float(qty),
                rate=float(total / qty),
                warehouse=warehouse,
                delivery_date=day,
            )
        )
    if not items:
        raise ValueError("Order has no items")
    reconcile("discount_total", discount)
    if "discount_tax" in order:
        reconcile("discount_tax", tax_discount)

    def charges(key):
        rows = _rows(order, key)
        return sum(amount(r, "total") for r in rows), sum(amount(r, "total_tax") for r in rows)

    shipping, shipping_tax = charges("shipping_lines")
    fees, fee_tax = charges("fee_lines")
    cart_tax = tax + fee_tax
    vat = cart_tax + shipping_tax
    reconcile("shipping_total", shipping)
    reconcile("total_tax", vat)
    for key, expected in (("shipping_tax", shipping_tax), ("cart_tax", cart_tax)):
        if key in order:
            reconcile(key, expected)
    if "tax_lines" in order:
        lines = _rows(order, "tax_lines")
        for key, expected in (("tax_total", cart_tax), ("shipping_tax_total", shipping_tax)):
            if sum(amount(r, key) for r in lines) != expected:
                raise ValueError("Tax breakdown mismatch")
    check_total(order, net + shipping + fees + vat)

    taxes = []
    for key, label, value in (
        ("shipping_account", "Shipping", shipping),
        ("fee_account", "Fees", fees),
        ("tax_account", "VAT", vat),
    ):
        if value:
            taxes.append(
                dict(
                    charge_type="Actual",
                    account_head=_required(settings.get(key)),
                    description=label,
                    tax_amount=float(value),
                    cost_center=_required(settings.get("cost_center")),
                )
            )
    return dict(
        doctype="Sales Order",
        docstatus=0,
        order_type="Sales",
        company=_required(settings.get("company")),
        customer=_required(customer),
        transaction_date=day,
        delivery_date=day,
        currency=currency,
        conversion_rate=float(conversion),
        selling_price_list=_required(settings.get("price_list")),
        price_list_currency=currency,
        plc_conversion_rate=float(conversion),
        ignore_pricing_rule=1,
        disable_rounded_total=1,
        items=items,
        taxes=taxes,
    )
