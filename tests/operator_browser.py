"""Exercise the UI on a local server, or use --game for just the packaged edition."""

import json
import os
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
out = Path(os.environ.get("LATENT_SHOTS", root / "data" / "browser"))
out.mkdir(exist_ok=True, parents=True)


def game(page, url, r):
    if isinstance(url, Path):
        page.set_content(url.read_text())
    else:
        page.goto(url)
    page.locator("#how").click()
    page.locator("#close").click()
    page.locator("#hint").click()
    assert "Try" in page.locator("#status").inner_text()
    page.locator("#levels").click()
    page.locator("#map button").first.click()
    page.screenshot(path=out / "twinwake.png")
    page.locator('[data-d="' + r["proof"][0]["route"][0] + '"]').click()
    page.locator("#undo").click()
    assert page.locator("#moves").inner_text() == "0"
    for i, solution in enumerate(r["proof"]):
        if i == 24:
            page.set_viewport_size(dict(width=360, height=780))
            page.screenshot(path=out / "pocket.png")
        assert page.locator("#par").inner_text() == str(len(solution["route"]))
        for k in solution["route"]:
            page.keyboard.press(["ArrowUp", "ArrowRight", "ArrowDown", "ArrowLeft"][int(k)])
        assert page.locator(".won").count() == 1, i
        assert "Perfect" in page.locator("#status").inner_text()
        page.locator("#next").click()
    count = len(r["proof"])
    assert f"{count} / {count} solved" in page.locator("#progress").inner_text()
    print(f"All {count} routes replayed through keyboard input")


def dashboard(page, url):
    if isinstance(url, Path):
        page.set_content(url.read_text())
    else:
        page.goto(url)
    page.locator("button").filter(has_text="Tender replay").first.wait_for()
    for w in (1380, 940, 768, 375, 320):
        page.set_viewport_size(dict(width=w, height=910))
        for name in ("Tender replay", "Puzzle factory", "Prize test"):
            page.locator("button").filter(has_text=name).first.click()
            page.evaluate("window.scrollTo(0,0)")
            page.wait_for_timeout(100)
            page.screenshot(path=out / (name.split()[0] + str(w) + ".png"), full_page=True)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (name, w)
    page.set_viewport_size(dict(width=1320, height=920))
    page.locator("button").filter(has_text="Tender replay").first.click()
    page.get_by_label("Window").select_option("10")
    assert "$15.06" in page.locator(".op-replay").inner_text()
    page.locator(".op-trow").filter(has_text="UTMD").click()
    assert "Excluded from priority" in page.locator(".op-record").inner_text()
    page.get_by_label("Fee per tender").fill("100")
    assert "No qualifying offers" in page.locator(".op-replay").inner_text()
    page.locator("button").filter(has_text="Puzzle factory").first.click()
    page.get_by_role("button", name="Generate edition").click()
    page.locator('a[href*="/api/editions/"][href$="play.html"]').wait_for()
    play = page.locator('a[href*="/api/editions/"][href$="play.html"]').first.get_attribute("href")
    with page.expect_download() as event:
        page.locator('a[href*="/api/editions/"][href$=".zip"]').first.click()
    assert not event.value.failure()
    r = page.request.get(url + play.replace("play.html", "report.json")).json()
    game(page, url + play, r)
    print("Dashboard checks passed")


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=shutil.which("chromium"))
    page = b.new_page(viewport=dict(width=1260, height=860))
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda e: errors.append(e))
    if "--game" in sys.argv:
        game(
            page,
            (root / "public/operator/twinwake.html"),
            json.loads((root / "public/operator/levels.json").read_text()),
        )
        demo = json.loads((root / "public/operator/levels.json").read_text())
        demo["proof"] = demo["proof"][:6]
        sample = b.new_page(viewport=dict(width=375, height=800))
        sample.set_default_timeout(5000)
        sample.on("pageerror", lambda e: errors.append(e))
        game(sample, root / "public/operator/demo.html", demo)
    else:
        dashboard(page, os.getenv("LATENT_URL", "http://127.0.0.1:3000"))
    assert not errors, errors
    b.close()
