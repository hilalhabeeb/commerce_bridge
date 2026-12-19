# ERPNext Commerce Bridge

Build an independently installable open-source Frappe app for merchants who need to catch stock discrepancies and import WooCommerce orders reliably. Publish original code, synthetic examples, an installation guide, tests and a troubleshooting guide under hilalhabeeb/commerce_bridge. Use GPL-3.0-or-later. Keep company code, history, identities, credentials and data out of the release. No live deployment or store changes.

## Approaches

Prefer a native ERPNext app because it can use ERPNext permissions, transactions, scheduled jobs and Desk without another server. A separate API worker supports restricted hosting but needs another runtime and more credentials. A WordPress plugin would put ERP access and retry processing on the storefront.

## Operator workflow

Target Frappe and ERPNext v15 first. A System Manager configures one HTTPS store, encrypted WooCommerce REST credentials, company, customer mapping, warehouses, price list, currency and accounting defaults. A connection test and read-only preview show proposed actions, mismatched totals and unlinked SKUs. Manual application and scheduled writes are separate opt-ins, off by default. Desk shows last run, pending reviews, discrepancies and retry controls.

## Rules

For the first release, link and update existing items only. Flag missing products and variations for review. Exclude bundles and backorder-enabled products from automatic stock writes. These defaults avoid creating incomplete catalog records or overstating availability.

- Match unique SKUs including variations. Preview product links in both directions. Allow explicit field ownership for catalog updates. ERP controls selling prices and available stock summed across selected warehouses after reservations. Skip ambiguous matches, negative availability becomes zero. Never silently replace inventory based on storefront quantities.
- Import Woo orders into draft Sales Orders once per store and order ID. Map existing customers or an explicitly configured guest customer. Validate discounts, fees, shipping, VAT and totals with decimal arithmetic including three-place currencies. Use configured exchange rates for foreign currency. Block missing mappings or unexplained rounding differences. Offer opt-in draft invoices. Never post ledger entries or initiate payment.
- Track cancellations and partial or full refunds by remote ID. Mark affected drafts for review and propose reversals for submitted documents. Do not automatically cancel posted documents or issue money. Hold stock updates for affected SKUs until reservations or review resolve outstanding orders.
- Use paginated polling with overlapping windows, durable unique references, per-store locking, bounded backoff for transient failures and manual replay. Verify uncertain writes before retrying. Keep secrets and raw customer payloads out of logs. Restrict actions to authorized users and validate destinations before sending credentials.

## Release checks

Test mapping, variants, totals, duplicate delivery, retry limits, permissions, preview safety, stock holds, cancellation and refund handling against synthetic fixtures. Provide automated checks on GitHub plus a disposable-site test procedure. Label unverified compatibility clearly and distinguish simulated tests from actual installed-site tests. Leave field names, module layout and packaging details to the implementer.
