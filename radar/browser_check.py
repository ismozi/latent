import os
from playwright.sync_api import sync_playwright

base = os.getenv("DESK_URL", "http://127.0.0.1:3001/")
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/chromium")
    page = browser.new_page()
    page.set_default_timeout(4000)
    errors = []
    page.on("pageerror", lambda e: errors.append(e))
    page.goto(base)
    page.locator("nav").get_by_text("Markets").wait_for()
    print(page.locator("body").inner_text()[:320], flush=True)
    for w in (1340, 375, 320):
        page.set_viewport_size({"width": w, "height": 850})
        for i in range(5):
            page.locator("nav a").nth(i).click()
            page.wait_for_timeout(140)
            if os.environ.get("SHOTS"):
                page.screenshot(path=os.environ["SHOTS"] + "/page%d-%d.png" % (i, w))
            assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth"), (i, w)
            if i == 0:
                page.get_by_role("button", name="Fund discounts", exact=True).click()
                assert page.locator("button.grid").count() == 8
                page.get_by_role("button", name="All", exact=True).click()
            if i == 1:
                page.locator("button.event").filter(has_text="RXO").click()
                page.locator("#portion").fill("100")
                assert "$0.70" in page.locator("#scenario").inner_text()
                page.get_by_role("button", name="Fund tender", exact=True).click()
                page.locator("button.event").filter(has_text="BMEZ").click()
                for j, v in enumerate([15, 16, 0.1], 2):
                    page.locator("#fund" + str(j)).fill(str(v))
                assert "-$0.42" in page.locator("#fundNet").inner_text()
                page.get_by_role("button", name="Rights", exact=True).click()
                for j, v in enumerate([2, 1, 5, 10, 1]):
                    page.locator("#value" + str(j)).fill(str(v))
                assert "$2.00" in page.locator("#calc").inner_text()
                page.get_by_role("button", name="All", exact=True).click()
            if i == 2:
                page.get_by_role("button", name="Learned model", exact=True).click()
                page.locator("#fr").fill("0")
                assert "$60.93" in page.locator("#repriced").inner_text()
                page.get_by_role("button", name="Share classes", exact=True).click()
            if i == 4:
                assert "509" in page.locator("#main").inner_text()
            if i == 3:
                with page.expect_download() as e:
                    page.get_by_role("button", name="Export log", exact=False).click()
                assert not e.value.failure()
    page.goto(base + "tenders")
    page.locator("button.row").first.wait_for()
    print("UI verified", errors)
    assert not errors
    browser.close()
