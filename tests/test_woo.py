# SPDX-License-Identifier: GPL-3.0-or-later
import json
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from commerce_bridge.woo import Woo, WooError


def response(status, data=None, pages=None):
    reply = Mock(status=status)
    reply.read.return_value = json.dumps(data).encode()
    reply.getheader.return_value = pages
    return reply


class WooTests(unittest.TestCase):
    def setUp(self):
        self.dns = self.enter_patch("socket.getaddrinfo")
        self.dns.return_value = [(2, 1, 6, "", ("93.184.216.34", 443))]
        self.request = self.enter_patch("http.client.HTTPSConnection.request")
        self.reply = self.enter_patch("http.client.HTTPSConnection.getresponse")
        self.sleep = self.enter_patch("commerce_bridge.woo.sleep")
        self.store = Woo("https://shop.example/sub/", "key", "secret")

    def enter_patch(self, target):
        replacement = patch(target)
        self.addCleanup(replacement.stop)
        return replacement.start()

    def methods(self):
        return [call.args[0] for call in self.request.call_args_list]

    def test_pagination_preserves_filters_and_uses_basic_auth(self):
        self.reply.side_effect = [response(200, [{"id": 1}], "2"), response(200, [{"id": 2}], "2")]
        self.assertEqual(
            list(self.store.pages("orders", status="processing")), [{"id": 1}, {"id": 2}]
        )
        for number, call in enumerate(self.request.call_args_list, 1):
            url = urlsplit(call.args[1])
            self.assertEqual(url.path, "/sub/wp-json/wc/v3/orders")
            self.assertEqual(
                parse_qs(url.query),
                {"page": [str(number)], "per_page": ["100"], "status": ["processing"]},
            )
            self.assertEqual(call.kwargs["headers"]["Authorization"], "Basic a2V5OnNlY3JldA==")

    def test_reject_unsafe_destinations_and_paths(self):
        for url in ("http://shop.example", "https://key@shop.example", "https://shop.example/?x"):
            with self.assertRaises(WooError):
                Woo(url, "key", "secret")
        for path in ("//other.example", "../users", "products?key=secret"):
            with self.assertRaises(WooError):
                self.store.get(path)
        for address in ("127.0.0.1", "10.0.0.2", "::1", "169.254.169.254", "ff02::1"):
            self.dns.return_value = [(2, 1, 6, "", (address, 443))]
            with self.assertRaises(WooError):
                self.store.get("orders")
        self.assertEqual(self.methods(), [])

    def test_redirect_and_auth_failures_do_not_retry_or_leak(self):
        for status in (302, 401):
            self.reply.return_value = response(status, {"message": "secret"})
            with self.assertRaises(WooError) as error:
                self.store.get("orders")
            self.assertNotIn("secret", str(error.exception))
        self.assertEqual(self.methods(), ["GET", "GET"])

    def test_transient_errors_stop_after_three_attempts(self):
        self.reply.side_effect = [response(429), response(503), TimeoutError("secret")]
        with self.assertRaises(WooError) as error:
            self.store.get("products/1")
        self.assertNotIn("secret", str(error.exception))
        self.assertEqual(self.methods(), ["GET"] * 3)
        self.assertEqual([c.args[0] for c in self.sleep.call_args_list], [1, 2])

    def test_lost_acknowledgement_does_not_duplicate_update(self):
        record = {"id": 1, "stock_quantity": 4}
        self.reply.side_effect = [TimeoutError(), response(200, record)]
        self.assertEqual(self.store.update("products/1", {"stock_quantity": 4}), record)
        self.assertEqual(self.methods(), ["PUT", "GET"])

    def test_divergent_readback_stops_stock_writes(self):
        changes = {"stock_quantity": 0}
        self.reply.side_effect = [
            response(502),
            response(200, {"stock_quantity": 1}),
            response(200, changes),
        ]
        with self.assertRaises(WooError):
            self.store.update("products/1", changes)
        self.assertEqual(self.methods(), ["PUT", "GET"])

    def test_success_must_confirm_fields(self):
        self.reply.return_value = response(200, {"stock_quantity": 2})
        with self.assertRaises(WooError):
            self.store.update("products/1", {"stock_quantity": 3})

    def test_failed_readback_stops_writes(self):
        self.reply.side_effect = [TimeoutError(), response(403)]
        with self.assertRaises(WooError):
            self.store.update("products/1", {"stock_quantity": 0})
        self.assertEqual(self.methods(), ["PUT", "GET"])

    def test_invalid_collection_never_yields_partial_page(self):
        self.reply.return_value = response(200, [{"id": 1}, None])
        with self.assertRaises(WooError):
            next(self.store.pages("products"))

    def test_empty_advertised_last_page_aborts_incomplete_scan(self):
        self.reply.side_effect = [response(200, [{"id": 1}], "2"), response(200, [], "2")]
        with self.assertRaises(WooError):
            list(self.store.pages("orders"))

    def test_reads_until_short_page_without_pagination_header(self):
        self.reply.side_effect = [response(200, [{"id": 1}]), response(200, [])]
        self.assertEqual(list(self.store.pages("orders", per_page=1)), [{"id": 1}])
        self.assertEqual(self.methods(), ["GET", "GET"])

    def test_pin_validated_address_and_verify_original_tls_name(self):
        from commerce_bridge.woo import _StoreConnection

        connect = self.enter_patch("socket.create_connection")
        wrap = self.enter_patch("ssl.SSLContext.wrap_socket")
        connection = _StoreConnection("shop.example", 443)
        self.addCleanup(connection.close)
        connection.connect()
        self.assertEqual(connect.call_args.args[0], ("93.184.216.34", 443))
        self.assertEqual(wrap.call_args.kwargs["server_hostname"], "shop.example")
