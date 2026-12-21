"""Exercise the complete digital workflow against an isolated database."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

base = Path(__file__).resolve().parents[1]
out = Path(os.environ.get("LATENT_SHOTS", base / "data" / "browser"))
out.mkdir(exist_ok=True, parents=True)
url = "http://127.0.0.1:3412"
with tempfile.TemporaryDirectory(dir=out) as tmp:
    env = dict(
        os.environ,
        LATENT_DB=tmp + "/tmp.db",
        PORT="3412",
        HOST="127.0.0.1",
        LATENT_AUTO_MODEL="0",
        LATENT_MODEL="",
    )
    env.pop("LATENT_SKIP_SUITE", None)
    server = subprocess.Popen([sys.executable, "server.py"], env=env, cwd=base)
    try:
        for _ in range(80):
            try:
                with urlopen(url, timeout=2) as r:
                    assert r.status == 200
                break
            except OSError:
                time.sleep(0.2)
        with sync_playwright() as w:
            b = w.chromium.launch(executable_path=shutil.which("chromium"))
            page = b.new_page(viewport={"width": 1350, "height": 930})
            page.set_default_timeout(6000)
            errors = []
            page.on("pageerror", lambda e: errors.append(e))
            page.on("console", lambda m: print(m.text) if m.type == "error" else None)

            def click(text):
                root = page.locator("dialog") if page.locator("dialog").count() else page
                root.get_by_role("button", name=text, exact=True).click()

            def snap(name):
                page.wait_for_timeout(180)
                page.screenshot(path=out / (name + ".png"), full_page=True)
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                assert page.evaluate(
                    "Array.from(document.querySelectorAll('dialog')).every(e=>e.scrollWidth<=e.clientWidth)"
                )

            def close():
                click("Close dialog")

            page.goto(url + "?lab=digital")
            page.get_by_text("Reuse solved support tickets").first.click()
            snap("business")
            click("Evidence")
            page.get_by_label("Misses", exact=False).check()
            snap("evid")
            click("Next case")
            click("Previous case")
            click("Save")
            page.locator("dialog").get_by_role("button", name="Saved").wait_for()
            click("Economics")
            page.get_by_label("Pilot price ($)").fill("430")
            page.get_by_placeholder("What did the buyer", exact=False).fill(
                "Reviewed on 3 case sample."
            )
            click("Save assumptions")
            page.locator("dialog .end").get_by_text("Saved").wait_for()
            snap("money")
            close()
            page.locator("nav").get_by_text("Saved").click()
            page.wait_for_function("document.querySelectorAll('.finding').length===1")
            page.locator(".finding").click()
            click("Economics")
            assert page.get_by_label("Pilot price ($)").input_value() == "430"
            close()
            page.locator("nav").get_by_text("Discover").click()
            click("Test a model")
            page.locator("select[name=domain]").select_option("studio")
            page.locator("input[name=count]").fill("4")
            click("Create blind test")
            page.get_by_label("Prompt", exact=True).wait_for()
            snap("blind")
            page.get_by_label("Model name").fill("Test model")
            page.locator("textarea[name=answers]").fill('["NONE","?","A","B"]')
            click("Grade answers")
            page.get_by_text("Case 1 of 4", exact=True).wait_for(state="attached")
            close()
            click("New hypothesis")
            click("Build discovery prompt")
            page.get_by_label("Prompt", exact=True).wait_for()
            snap("proposal")
            click("Import JSON")
            with page.expect_download() as download:
                click("Example JSON")
            obj = json.loads(download.value.path().read_text())
            page.locator("textarea[name=proposal]").fill(json.dumps(obj))
            click("Import and test")
            page.get_by_label("Model name").fill("Manual check")
            page.locator("textarea[name=answers]").fill(
                json.dumps([c["answer"] for c in obj["cases"]])
            )
            click("Grade answers")
            page.get_by_text("4/4", exact=True).wait_for()
            close()
            click("New hypothesis")
            click("Ticket CSV")
            page.locator("input[name=ticket]").set_input_files(base / "public" / "tickets.csv")
            click("Build ticket test")
            page.get_by_label("Prompt", exact=True).wait_for()
            assert "TICKETS" in page.get_by_label("Prompt", exact=True).input_value()
            close()
            click("Explore another market")
            page.get_by_text("Ready for a blind test").wait_for()
            close()
            click("Discovery settings")
            page.locator("dialog select").select_option("15")
            click("Save settings")
            page.locator("dialog").wait_for(state="detached")
            for width in [320, 390, 768, 1024, 1440]:
                page.set_viewport_size({"width": width, "height": 850})
                snap("browse" + str(width))
                page.locator(".finding").first.click()
                click("Evidence")
                snap("case" + str(width))
                close()
            assert not errors, errors
            print("Digital browser checks passed.")
            b.close()
    finally:
        server.terminate()
        server.wait(timeout=20)
