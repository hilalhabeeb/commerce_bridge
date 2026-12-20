# ERPNext Commerce Bridge

[![Python checks](https://github.com/hilalhabeeb/commerce_bridge/actions/workflows/check.yml/badge.svg)](https://github.com/hilalhabeeb/commerce_bridge/actions/workflows/check.yml)
[![ERPNext installation](https://github.com/hilalhabeeb/commerce_bridge/actions/workflows/erpnext.yml/badge.svg)](https://github.com/hilalhabeeb/commerce_bridge/actions/workflows/erpnext.yml)

Preview WooCommerce orders, stock and price differences inside ERPNext before enabling any writes.

**Alpha · ERPNext and Frappe v15 · One store per site.** Test with a disposable site and store before use. No payment, invoice submission or automatic credit note creation.

[Installation and operations](docs/operations.md) · [Design](docs/superpowers/specs/2026-12-19-commerce-bridge-design.md) · [Checks](https://github.com/hilalhabeeb/commerce_bridge/actions)

[![Preview showing a held SKU and an unrelated stock correction](docs/demo.png)](https://github.com/hilalhabeeb/commerce_bridge/releases/download/v0.1.1/commerce-bridge-demo.mp4)

[Watch the 61-second demo (MP4)](https://github.com/hilalhabeeb/commerce_bridge/releases/download/v0.1.1/commerce-bridge-demo.mp4) | [Reproduce the sandbox test](docs/sandbox.md) | [Give feedback](https://github.com/hilalhabeeb/commerce_bridge/issues/new?template=store-feedback.yml)

The dashboard replay uses data from a disposable WooCommerce store and ERPNext v15. On the main branch, v16 installation and draft imports are also tested with synthetic responses. The published v0.1.1 package targets v15.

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

Run `python -m unittest discover -s tests -v` from a clone using Python 3.10 or later. The synthetic tests do not require a store, API keys or a bench. The ERPNext workflows install the app on disposable sites. The Store sandbox workflow exercises a real WooCommerce installation.

[Contribute](CONTRIBUTING.md) · [Release notes](CHANGELOG.md)

Distributed under [GPL-3.0-or-later](LICENSE). Independent community software.
