"""Synthetic Woo REST orders, with no dependency on Frappe."""

import unittest

from commerce_bridge.orders import build_order, check_total


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.settings = dict(
            company="Example",
            price_list="Retail",
            warehouse="Main",
            currency="BHD",
            company_currency="USD",
            cost_center="Sales",
            shipping_account="Freight",
            fee_account="Fees",
            tax_account="VAT",
        )
        self.item = dict(
            sku="SAMPLE-BLUE",
            quantity=2,
            subtotal="10.000",
            total="9.250",
            subtotal_tax="1.000",
            total_tax="0.925",
        )
        self.order = dict(
            id=101,
            currency="BHD",
            date_created="2026-05-02T23:59:59",
            line_items=[self.item],
            discount_total="0.750",
            discount_tax="0.075",
            shipping_lines=[dict(total="1.000", total_tax="0.100")],
            fee_lines=[dict(total="0.250", total_tax="0.025")],
            shipping_total="1.000",
            shipping_tax="0.100",
            cart_tax="0.950",
            tax_lines=[dict(tax_total="0.950", shipping_tax_total="0.100")],
            total_tax="1.050",
            total="11.550",
            billing={"first_name": "Private"},
        )

    def test_draft_uses_discounted_rate_once_and_separate_charges(self):
        doc = build_order(self.order, self.settings, "Guest", "2.65")
        self.assertEqual((doc["doctype"], doc["docstatus"]), ("Sales Order", 0))
        self.assertEqual(doc["customer"], "Guest")
        self.assertEqual(doc["transaction_date"], "2026-05-02")
        self.assertEqual(doc["conversion_rate"], 2.65)
        self.assertEqual(doc["items"][0]["item_code"], "SAMPLE-BLUE")
        self.assertEqual(doc["items"][0]["rate"], 4.625)
        self.assertEqual(
            [(r["account_head"], r["tax_amount"]) for r in doc["taxes"]],
            [("Freight", 1), ("Fees", 0.25), ("VAT", 1.05)],
        )
        self.assertNotIn("Private", str(doc))

    def test_one_fils_difference_requires_review(self):
        for key in (
            "discount_total",
            "discount_tax",
            "shipping_total",
            "shipping_tax",
            "cart_tax",
            "total_tax",
            "total",
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                build_order(dict(self.order, **{key: "0.001"}), self.settings, "Guest", 2)
        check_total(self.order, 11.55)
        with self.assertRaises(ValueError):
            check_total(self.order, 11.551)

    def test_no_silent_rounding_or_invalid_amounts(self):
        for value in ("NaN", "Infinity", "Private", "-1", "9.2501", None):
            self.item["total"] = value
            with self.subTest(value=value), self.assertRaises(ValueError) as caught:
                build_order(self.order, self.settings, "Guest", 2)
            self.assertNotIn("Private", str(caught.exception))

    def test_reject_unmapped_and_unsupported_orders(self):
        for key in self.settings:
            with self.subTest(key=key), self.assertRaises(ValueError):
                build_order(self.order, dict(self.settings, **{key: ""}), "Guest", 2)
        for customer, rate in (("", 2), ("Guest", 0), ("Guest", None)):
            with self.assertRaises(ValueError):
                build_order(self.order, self.settings, customer, rate)
        for changes in (
            dict(currency="USD"),
            dict(line_items=[]),
            dict(fee_lines=[None]),
            dict(tax_lines=[]),
            dict(date_created="invalid"),
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                build_order(dict(self.order, **changes), self.settings, "Guest", 2)
        for changes in (dict(sku=" "), dict(quantity=0), dict(quantity=True)):
            with self.assertRaises(ValueError):
                build_order(
                    dict(self.order, line_items=[dict(self.item, **changes)]),
                    self.settings,
                    "Guest",
                    2,
                )

    def test_domestic_order_without_tax_or_charge_accounts(self):
        order = dict(
            currency="AED",
            date_created="2026-06-01T00:00:00",
            line_items=[dict(sku="UNIT", quantity=1, subtotal="5", total="5", total_tax="0")],
            shipping_lines=[],
            fee_lines=[],
            shipping_total="0",
            total_tax="0",
            discount_total="0",
            total="5",
        )
        settings = dict(
            self.settings,
            company_currency="AED",
            currency="AED",
            fee_account="",
            shipping_account="",
            tax_account="",
        )
        self.assertEqual(build_order(order, settings, "Guest", 1)["taxes"], [])
        with self.assertRaises(ValueError):
            build_order(order, settings, "Guest", 2)
        with self.assertRaises(ValueError):
            check_total(dict(order, total="5.001"), "5.001")
