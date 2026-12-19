# Installation and operations

## Start on a disposable site

Use a Frappe v15 bench with ERPNext v15 installed and MariaDB. Take backups before installing on any existing site. Replace test.localhost with the intended staging site.

```sh
bench get-app --branch main https://github.com/hilalhabeeb/commerce_bridge.git
bench --site test.localhost install-app commerce_bridge
bench --site test.localhost migrate
bench build --app commerce_bridge
```

Search Desk for **Bridge Settings** as a System Manager. Only use one store and company per site. The URL is fixed after saving to prevent sending existing credentials to another destination. Use a fresh test site to switch stores.

1. In WooCommerce → Settings → Advanced → REST API create a dedicated read-only key for preview. Enter the public HTTPS store root without a query string and both credentials in the Password fields. Use pretty permalinks and a valid TLS certificate. Redirects and nonpublic destinations are refused.
2. Choose the company, store currency, matching selling price list, cost center, order warehouse and optional additional warehouse names, one per line. Select the first UTC date of orders to import. Every run scans from that day inclusive. Use a small test window and include all outstanding orders before enabling stock.
3. Create existing ERP customers and map Woo IDs to exact ERP customer names, for example `{"42":"CUST-00042"}`. Choose an existing guest customer for anonymous checkout. No billing profiles are copied. Leave unmapped orders on hold.
4. Choose the company's shipping income, fee income and VAT accounts when those charges apply. For a USD company selling in BHD, an illustrative rate map is `{"BHD":"2.65"}`. Supply the actual approved rate yourself. The app uses one configured store currency and price list, with conversion to the company currency. It does not fetch historical rates. Set ERP currency precision to accommodate three decimals for BHD, KWD or OMR.
5. Set relevant field options, keeping both sync modes off. Save, **Test connection**, then **Preview**. Preview reads both systems and computes proposals. ERPNext validations at insertion may still reject a draft.
6. For outbound changes replace the test credentials with a dedicated read/write pair. Enable manual sync, save and use **Sync / retry**. This runs a fresh scan. Inspect **Bridge Order** and the last report. Enable the separate scheduled option only after testing. It needs the bench scheduler and workers and runs every 15 minutes.

## Interpret the report

| Indicator | Operator action |
| --- | --- |
| Unlinked or duplicate | Align the published product or variation SKU exactly with an enabled sales Item Code. Resolve duplicates. The bridge does not create products. |
| Waiting | Check payment and store status. Processing and completed orders are eligible. |
| Draft | Check totals and warehouse before submitting a Sales Order yourself. Optional Sales Invoices are separate drafts referenced on Bridge Order. Do not also invoice the same sale through another workflow. |
| Review | Compare refund IDs and amounts with WooCommerce. Correct drafts or prepare any needed return, cancellation or credit note manually. Only then choose Resolve review. New remote changes can reopen the hold. |
| Blocked | Check customer, product identity, currency, charge accounts, tax and totals. Correct the underlying data and rerun. Previously imported changed orders require manual reconciliation. |
| Stock hold | Draft, unpaid, blocked or unreviewed orders prevent affected SKU updates. An unknown SKU marked with an asterisk holds the whole catalog. |

## Stock, prices and recovery

The bridge sums actual quantity less sales reservations across selected warehouses, floors positive quantities to whole units and clips negatives to zero. Only individually stock-managed items with backorders disabled qualify. Bundles and inherited variation stock are excluded. Use only when each Woo quantity equals one ERP stock unit. Use a single applicable, positive, general selling price per stock UOM. Customer-specific, bulk and batch prices are excluded. Name ownership applies only to simple products.

The app uses a full scan suitable for small catalogs. Long requests can time out. It checks storefront values again before writing, but WooCommerce and ERPNext do not share a transaction. Concurrent checkouts can still race stock writes. Disable competing sync jobs. If a request fails, inspect the store and ERP before replaying. A local rollback cannot undo a remote update. Disable both modes to pause future writes. Rotate compromised keys at the store. Never post keys, order payloads or unredacted logs in an issue.

## Disposable-store acceptance test

Create a simple product and one variation with distinct SKUs, matching ERP items, a guest customer and two warehouses. Use stock 10 and 2 with reservations 4 and 5. Expect a proposal of 3. Preview twice and verify no document or Woo product changes. Import a processing order for one SKU, rerun and verify a single draft, a hold on that SKU and independent updates for the other. Compare each charge and total. Change one total by 0.001 BHD in a fixture and expect a block. Issue a test refund in the sandbox, verify review and reconcile manually. Disable both modes and confirm scheduled runs leave the store untouched.

This workflow needs separate sandbox credentials. The hosted installation check does not contact a real WooCommerce store.
