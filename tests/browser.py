"""Run manually after building. Uses an isolated temporary workspace and headless Chromium."""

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
out.mkdir(parents=True, exist_ok=True)
url = "http://127.0.0.1:3411"
tmp = tempfile.TemporaryDirectory(dir=out)
server = subprocess.Popen(
    [sys.executable, "server.py"],
    cwd=base,
    env=dict(
        os.environ,
        LATENT_DB=tmp.name + "/test.db",
        HOST="127.0.0.1",
        PORT="3411",
        LATENT_SKIP_SUITE="1",
    ),
)
try:
    for i in range(80):
        try:
            with urlopen(url, timeout=2) as response:
                assert response.status == 200
            break
        except OSError:
            time.sleep(0.2)
    with sync_playwright() as playwright:
        b = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        p = b.new_page(viewport={"width": 1280, "height": 875})
        p.set_default_timeout(8000)
        errors = []
        p.on("pageerror", lambda error: errors.append(error))
        p.on("console", lambda msg: print(msg.text) if msg.type == "error" else None)

        def click(text):
            p.get_by_role("button", name=text, exact=True).click()

        def nav(text):
            p.locator("nav").get_by_text(text, exact=True).click()

        def snap(name):
            p.wait_for_timeout(180)
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            assert p.evaluate(
                "Array.from(document.querySelectorAll('dialog')).every(e=>e.scrollWidth<=e.clientWidth)"
            )
            p.screenshot(path=out / (name + ".png"), full_page=True)

        close = lambda: click("Close dialog")
        p.goto(url + "?lab=signals")
        click("Resume engine")
        click("Pause engine")
        click("Resume engine")
        click("Engine settings")
        p.locator("dialog select").select_option("15")
        click("Save settings")
        click("New experiment")
        snap("new")
        click("Run experiment")
        click("Blind trials")
        p.locator("audio").wait_for()
        p.wait_for_function('document.querySelector("audio").duration>0')
        click("Reveal answer")
        click("Next trial")
        snap("trials")
        click("Methods")
        snap("methods")
        with p.expect_download() as download:
            p.get_by_text("Export CSV").click()
        assert "prediction,answer" in download.value.path().read_text()
        click("Try WAV")
        with p.expect_download() as wave:
            p.get_by_text("Download an example").click()
        p.locator("input[type=file]").set_input_files(wave.value.path())
        click("Analyze recording")
        p.get_by_text("Prediction ·", exact=False).wait_for()
        snap("wav")
        close()
        click("Activity")
        close()
        click("Lab guide")
        close()
        nav("Opportunities")
        p.locator(".box").first.click()
        click("Buyer research")
        p.locator(".award").first.wait_for()
        snap("research")
        click("Save opportunity")
        p.locator("dialog").get_by_role("button", name="Saved", exact=True).click()
        click("Edit market")
        p.locator("input[name=price]").fill("830")
        click("Save market")
        p.get_by_text("$830 USD", exact=False).wait_for()
        close()
        nav("Library")
        snap("library")
        p.locator(".box").nth(1).click()
        click("New experiment")
        click("Run experiment")
        click("Blind trials")
        p.locator(".evidence img").wait_for()
        p.wait_for_function('document.querySelector(".evidence img").naturalWidth>0')
        snap("touch")
        close()
        nav("Experiments")
        p.get_by_placeholder("Search experiments").fill("touch")
        assert p.locator(".t-row").count() == 1
        snap("runs")
        nav("Library")
        click("Import dataset")
        p.get_by_label("Experiment name").fill("Motor wear")
        p.get_by_label("Blind question").fill("How worn is the motor?")
        p.get_by_label("Market keywords").fill("motor vibration industrial")
        p.locator("input[type=file]").set_input_files(base / "public" / "example.csv")
        click("Run experiment")
        click("Try data")
        p.locator("[name=evidence]").fill("2,34,.5")
        click("Analyze row")
        p.get_by_text("Prediction ·", exact=False).wait_for()
        snap("custom")
        close()
        for size in (320, 390, 768, 960, 1440):
            p.set_viewport_size({"width": size, "height": 820})
            for page in ["Overview", "Experiments", "Opportunities", "Library"]:
                nav(page)
                snap(page + str(size))
            nav("Overview")
            p.locator(".t-row").last.click()
            p.get_by_text("Inspect trial evidence").wait_for()
            snap("result" + str(size))
            close()
        assert not errors, errors
        print("Passed browser checks")
        b.close()
finally:
    server.terminate()
    server.wait(timeout=20)
    tmp.cleanup()
