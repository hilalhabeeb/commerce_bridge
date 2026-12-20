import unittest
from unittest.mock import MagicMock, patch

from commerce_bridge import sync


class SyncTests(unittest.TestCase):
    def test_variants(self):
        woo = MagicMock()
        woo.pages.side_effect = [[dict(id=1, type="variable")], [dict(id=2, sku="SKU")]]
        self.assertEqual(list(sync.catalog(woo))[0][0], "products/1/variations/2")

    def test_duplicates(self):
        self.assertEqual(sync.index([("x", {"sku": "A"}), ("y", {"sku": "A"})]), {"A": None})

    def test_holds(self):
        self.assertFalse(sync.stock_allowed({"manage_stock": True, "backorders": "no"}, True))
        self.assertFalse(sync.stock_allowed({"manage_stock": True, "backorders": "yes"}, False))
        self.assertTrue(sync.stock_allowed({"manage_stock": True, "backorders": "no"}, False))

    def test_reservations(self):
        rows = [dict(actual_qty=10, reserved_qty=4), dict(actual_qty=2, reserved_qty=5)]
        self.assertEqual(sync.available(rows), 3)
        self.assertEqual(sync.available(rows[1:]), 0)

    def test_preview(self):
        self.assertFalse(sync.enabled({}, "preview"))
        self.assertFalse(sync.enabled({"manual_sync": 1}, "scheduled"))
        self.assertFalse(sync.enabled({"scheduled_sync": 1}, "apply"))
        self.assertTrue(sync.enabled({"manual_sync": 1}, "apply"))

    def test_replay(self):
        self.assertEqual(sync.action({"status": "processing"}, {"sales_order": "SO-1"}), "existing")
        self.assertEqual(sync.action({"status": "processing"}, {}), "import")
        self.assertEqual(sync.action({"status": "cancelled"}, {"sales_order": "SO-1"}), "review")
        self.assertEqual(
            sync.action({"status": "completed", "refunds": [{"id": 123}]}, {}), "review"
        )

    def test_existing_order_returns_to_hold_until_payment_status_recovers(self):
        previous = {"sales_order": "SO-1"}
        for status in ("pending", "on-hold", "custom-status", None):
            with self.subTest(status=status):
                self.assertEqual(sync.action({"status": status}, previous), "hold")
        self.assertEqual(sync.action({"status": "completed"}, previous), "existing")
        self.assertEqual(sync.action({"status": "on-hold", "refunds": [{"id": 1}]}, previous), "review")

    def test_permission(self):
        with patch.object(sync, "frappe") as f:
            f.only_for.side_effect = PermissionError
            with self.assertRaises(PermissionError):
                sync.run("apply")
            f.get_single.assert_not_called()

    def test_reservation_requires_matching_lines(self):
        from types import SimpleNamespace as Row

        so = Row(
            status="To Deliver",
            items=[Row(item_code="A", stock_qty=2, warehouse="Main", delivered_qty=0)],
        )
        lines = [{"sku": "A", "quantity": 2}]
        self.assertTrue(sync.matches(so, lines, "Main"))
        self.assertFalse(sync.matches(so, lines, "Other"))
        so.items[0].stock_qty = 24
        self.assertFalse(sync.matches(so, lines, "Main"))
        so.status = "Closed"
        self.assertFalse(sync.matches(so, lines, "Main"))

    def test_schedule_sanitizes_exception(self):
        with (
            patch.object(sync, "frappe"),
            patch.object(sync, "execute", side_effect=RuntimeError("secret")),
        ):
            with self.assertRaises(RuntimeError) as err:
                sync.scheduled()
            self.assertNotIn("secret", str(err.exception))
            self.assertIsNone(err.exception.__context__)
