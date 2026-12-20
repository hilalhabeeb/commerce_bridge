# Changes

## 0.1.1 — stock holds after order status changes

- Keep stock on hold when an imported WooCommerce order returns to pending payment, goes on hold or enters an unknown status. Refund and cancellation reviews still take priority.
- Reuse the original ERP documents when processing resumes. Added unit and ERPNext regression checks for this transition.

## 0.1.0 — first public alpha

- Preview published WooCommerce products, variations and orders in ERPNext Desk.
- Match existing SKUs, compare warehouse availability and update prices with explicit permission.
- Import draft Sales Orders and optional draft Sales Invoices. Check discounts, shipping, fees and actual VAT against the store total.
- Hold stock for unresolved orders. Track refunds by ID and require manual review.
- Verify ambiguous writes by reading the product again. Stop when the value differs.
- Target a single store and company on ERPNext v15 with MariaDB. Review the [operating limits](docs/operations.md) before testing.
