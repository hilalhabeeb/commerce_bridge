# Reproduce the demo

[Download the 61-second dashboard replay](https://github.com/hilalhabeeb/commerce_bridge/releases/download/v0.1.1/commerce-bridge-demo.mp4) · [View the original test run](https://github.com/hilalhabeeb/commerce_bridge/actions/runs/50587093080)

The video uses the real Bridge Settings report renderer with sample data from a disposable store. The surrounding frame and draft summary are for the walkthrough. It is not a live Desk screen recording.

## Check the result

1. The order buys two CANVAS-BLUE units at USD 25 each. WooCommerce reduces stock from 12 to 10.
2. Preview proposes a draft, skips unmatched HOOK-03 and proposes zero for CORD-10M. No Sales Order exists yet.
3. Apply twice. The database contains one draft Sales Order and one draft Sales Invoice, each for USD 50. The held item stays at 10, the unrelated item updates to zero.
4. Changing the WooCommerce status to on-hold produces Waiting. Cancelling it produces Review. The bridge does not issue a payment or refund.

## Run it in your own fork

Enable GitHub Actions and run **Store sandbox** from the Actions tab. Use a disposable GitHub-hosted runner. The scripts create Docker containers, generate one-time test credentials and use a local TLS certificate. Do not run them on shared infrastructure. The job uploads only the synthetic report. Test IDs and software versions may vary.

The test uses the WooCommerce REST API and ERPNext v15 with MariaDB. Inside the test process it supplies fixture settings, replaces the public DNS check with the isolated container address and injects the sandbox client. It does not verify an external DNS configuration, live credentials, the scheduled worker or a production deployment.

[Share your own test results](https://github.com/hilalhabeeb/commerce_bridge/issues/new?template=store-feedback.yml). Use synthetic examples only.
