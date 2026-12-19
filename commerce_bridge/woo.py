# SPDX-License-Identifier: GPL-3.0-or-later
"""Small WooCommerce v3 client for one public HTTPS storefront."""

from decimal import Decimal, InvalidOperation
import json
import re
import socket
import ssl
from base64 import b64encode
from http.client import HTTPException, HTTPSConnection
from ipaddress import ip_address
from time import sleep
from urllib.parse import urlencode, urlsplit


class WooError(RuntimeError):
    """Safe to display without exposing response bodies or credentials."""


class _Transient(WooError):
    pass


def _public_address(host, port):
    results = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    for result in results:
        ip = ip_address(result[4][0])
        if not ip.is_global or ip.is_multicast or ip.is_reserved:
            raise WooError("The store must have a public address.")
    if not results:
        raise _Transient("Store address unavailable.")
    return results[0][4][0]


class _StoreConnection(HTTPSConnection):
    def __init__(self, host, port):
        super().__init__(host, port, timeout=20)
        self.address = _public_address(host, port)

    def connect(self):
        # Pin the checked address, retaining the DNS name for TLS and Host.
        with socket.create_connection((self.address, self.port), self.timeout) as sock:
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


class Woo:
    def __init__(self, url, key, secret):
        try:
            store = urlsplit(url)
            port = store.port
        except ValueError:
            raise WooError("Invalid store URL.") from None
        if (
            store.scheme != "https"
            or not store.hostname
            or store.username is not None
            or store.query
            or store.fragment
            or port == 0
            or "\\" in url
            or not re.fullmatch(r"(/[a-zA-Z0-9_~-]+)*/?", store.path)
        ):
            raise WooError("Use the HTTPS store URL without credentials, query or fragment.")
        if not key or not secret:
            raise WooError("Store credentials are required.")
        self.host = store.hostname
        self.port = port or 443
        self.prefix = store.path.rstrip("/") + "/wp-json/wc/v3/"
        token = b64encode(f"{key}:{secret}".encode()).decode("ascii")
        self._headers = {"Authorization": "Basic " + token, "Content-Type": "application/json"}

    def _request(self, method, path, params, changes=None):
        if not re.fullmatch(r"[a-zA-Z0-9_-]+(/[a-zA-Z0-9_-]+)*", path):
            raise WooError("Invalid WooCommerce endpoint.")
        target = self.prefix + path
        if params:
            target += "?" + urlencode(params, doseq=True)
        body = json.dumps(changes).encode() if changes is not None else None
        try:
            connection = _StoreConnection(self.host, self.port)
            try:
                connection.request(method, target, body=body, headers=self._headers)
                reply = connection.getresponse()
                if reply.status in (408, 429) or 500 <= reply.status < 600:
                    raise _Transient(f"Store returned HTTP {reply.status}.")
                if not 200 <= reply.status < 300:
                    # http.client never follows redirects.
                    raise WooError(f"Store returned HTTP {reply.status}.")
                return json.loads(reply.read()), reply.getheader("X-WP-TotalPages")
            finally:
                connection.close()
        except ssl.SSLError:
            raise WooError("Store TLS verification failed.") from None
        except (OSError, HTTPException):
            raise _Transient("Store connection failed.") from None
        except ValueError:
            raise _Transient("Invalid store response.") from None

    def _read(self, path, params):
        for attempt in range(3):
            try:
                return self._request("GET", path, params)
            except _Transient:
                if attempt == 2:
                    raise
                sleep(2**attempt)

    def get(self, path, **params):
        data, _ = self._read(path, params)
        if not isinstance(data, dict):
            raise WooError("Expected a store record.")
        return data

    def pages(self, path, **params):
        size = int(params.pop("per_page", 100))
        if not 1 <= size <= 100:
            raise WooError("Invalid WooCommerce page size.")
        for page in range(1, 10001):
            records, total = self._read(path, dict(params, page=page, per_page=size))
            if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
                raise WooError("Expected a list of store records.")
            if total is not None:
                try:
                    total = int(total)
                except ValueError:
                    raise WooError("Invalid store page count.") from None
                if total < 0 or (total == 0 and records) or (total > 0 and not records):
                    raise WooError("Inconsistent store pagination.")
            yield from records
            if page >= total if total is not None else len(records) < size:
                return
        raise WooError("Store pagination limit reached.")

    def update(self, path, changes):
        """Set absolute field values. Check ambiguous outcomes before any replay."""
        if not isinstance(changes, dict) or not changes:
            raise WooError("Expected store field updates.")
        try:
            data, _ = self._request("PUT", path, {}, changes)
        except _Transient:
            sleep(1)
            data = self.get(path)
        if not isinstance(data, dict):
            raise WooError("Expected an updated store record.")
        for key, wanted in changes.items():
            actual = data.get(key)
            if key == "regular_price":
                try:
                    if Decimal(str(actual)) == Decimal(str(wanted)):
                        continue
                except InvalidOperation:
                    pass
            if actual != wanted:
                raise WooError("Store value differs. Review before running another sync.")
        return data
