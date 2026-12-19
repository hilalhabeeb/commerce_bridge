# ERPNext Commerce Bridge

[![Python checks](https://github.com/hilalhabeeb/commerce_bridge/actions/workflows/check.yml/badge.svg)](https://github.com/hilalhabeeb/commerce_bridge/actions/workflows/check.yml)
[![ERPNext installation](https://github.com/hilalhabeeb/commerce_bridge/actions/workflows/erpnext.yml/badge.svg)](https://github.com/hilalhabeeb/commerce_bridge/actions/workflows/erpnext.yml)

Preview WooCommerce orders, stock and price differences inside ERPNext before enabling any writes.

**Alpha Â· ERPNext and Frappe v15 Â· One store per site.** Test with a disposable site and store before use. No payment, invoice submission or automatic credit note creation.

[Installation and operations](docs/operations.md) Â· [Design](docs/superpowers/specs/2026-12-19-commerce-bridge-design.md) Â· [Checks](https://github.com/hilalhabeeb/commerce_bridge/actions)

## How it works

1. Link existing simple products and variations by exact SKU and ERPNext Item Code.
2. Review WooCommerce orders against existing customers, discounts, shipping, fees and actual tax. An unexpected total blocks the import.
3. Choose whether to create drafts, publish available stock and selling prices, or synchronize simple product names. Scheduled sync is a separate opt-in.
4. Inspect held SKUs and resolve refunds manually. Replaying an order reuses its persistent Bridge Order reference.

## Try it on a test site

```sh
bench get-app --branch main https://github.com/hilalhabeeb/commerce_bridge.git
bench --site test.localhost install-app commerce_bridge
```

Open **Bridge Settings** as a System Manager. Start with read-only store credentials and both sync modes disabled. See the [setup guide](docs/operations.md) for account mappings and the two-warehouse example.

## Local checks

Run `python -m unittest discover -s tests -v` from a clone using Python 3.10 or later. The synthetic tests do not require a store, API keys or a bench. The separate ERPNext workflow installs the app on a disposable v15 site.

[Contribute](CONTRIBUTING.md) · [Release notes](CHANGELOG.md)

Distributed under [GPL-3.0-or-later](LICENSE). Independent community software.
