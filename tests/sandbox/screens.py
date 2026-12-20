"""Render the installed app on the disposable loopback site only."""
from playwright.sync_api import sync_playwright

base = "http://test.localhost:8000"
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1540, "height": 1000})
    response = page.request.post(base + "/api/method/login", form={"usr":"Administrator", "pwd":"disposable"})
    assert response.ok, response.status
    failures = []
    for route, marker, name in [
        ("bridge-settings", "Stock on hold", "dashboard"),
        ("bridge-order/11", "Resolve review", "review"),
        ("sales-order/SAL-ORD-2026-00001", "CANVAS-BLUE", "draft"),
    ]:
        page.goto(base + "/app/" + route, wait_until="domcontentloaded")
        try:
            page.get_by_text(marker,exact=False).first.wait_for(timeout=30000)
            page.wait_for_timeout(1000)
        except Exception:
            failures.append(name)
        finally:
            page.screenshot(path="desk-"+name+".png")
    browser.close()
    assert not failures, failures
