# Contributing

Use synthetic data. Include your Frappe, ERPNext and WooCommerce versions, the smallest example that reproduces the issue and what you expected to see in Preview. Never attach production exports, API responses, screenshots with customer details or API keys.

1. Fork the repository and branch from main.
2. Add a regression test to tests/ that fails before the fix.
3. Run `python -m unittest discover -s tests -v` and check changed JavaScript with `node --check`.
4. For document changes, use the disposable-site workflow and the [staging checklist](docs/operations.md). Never point CI at a customer site.
5. Open a pull request describing any change to permissions, write behavior, idempotency or supported versions.

Report suspected security issues privately through GitHub's security reporting option if enabled. Otherwise open an issue requesting a private contact without posting technical details.
