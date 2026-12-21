import os

from playwright.sync_api import sync_playwright

base = os.getenv("DESK_URL", "http://127.0.0.1:3001/")
with sync_playwright() as driver:
    b = driver.chromium.launch(executable_path="/usr/bin/chromium")
    p = b.new_page()
    p.set_default_timeout(5500)
    errors = []
    p.on("pageerror", lambda err: errors.append(str(err)))
    p.goto(base + "contracts")
    p.wait_for_selector("#results .stats")
    for width in (1320, 375, 320):
        p.set_viewport_size(dict(width=width, height=930))
        p.locator("#tabs button").first.click()
        for symbol in ["RXO", "AXM", "UWMC", "RENT", "KLXE", "CLM", "CRF"]:
            p.locator("aside button").filter(has_text=symbol).first.click()
            p.wait_for_selector("#results .stats")
            if symbol == "RXO":
                assert "1.03651" in p.inner_text("#results")
                if os.getenv("SHOTS"):
                    p.screenshot(path=os.environ["SHOTS"] + "/lab" + str(width) + ".png")
                p.fill("#q", "5")
                p.locator("#experiment button").click()
                p.wait_for_selector("#results .stats")
                assert "0.02698" in p.inner_text("#results")
                with p.expect_download():
                    p.get_by_text("Save research memo").click()
            assert p.evaluate("document.documentElement.scrollWidth<=window.innerWidth"), (symbol, width)
        p.get_by_text("Open search", exact=False).first.click()
        p.wait_for_selector("blockquote")
        p.locator("#tabs button").last.click()
        assert "51.27" in p.inner_text("#focus")
    p.locator("#top button").click()
    p.locator("#ai").uncheck()
    p.fill(
        "#docs",
        "The subscription price per share will equal the greater of $4.00 and 70% of the average market price.\n---\nNo purchase after April 5.",
    )
    p.click("#analyze")
    p.wait_for_selector("#results .stats")
    assert "max(4.00, 0.7*x)" in p.input_value("#formula")
    p.locator("#experiment summary").click()
    p.fill("#formula", "open(x)")
    p.click("#experiment button")
    p.wait_for_selector('#results:text("Allowed variables")')
    assert not errors, errors
    print("Passed contract browser checks", flush=True)
    b.close()
