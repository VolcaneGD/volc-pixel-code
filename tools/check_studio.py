"""Optional Windows acceptance suite. Requires Playwright and installed Edge."""

import io
import json
import shutil
import tempfile
import threading
from pathlib import Path

from PIL import Image
from playwright.sync_api import expect, sync_playwright

from vpc.cli import artwork_image, load_artwork
from vpc.formats import palette_file
from vpc.studio import create_server

ROOT = Path(__file__).resolve().parents[1]


def check(page, root, source, url):
    def pixels():
        return bytes(
            page.locator("#art").evaluate(
                "c => Array.from(c.getContext('2d').getImageData(0,0,c.width,c.height).data)"
            )
        )

    def cli(path, variant=None):
        doc, colors = load_artwork(root, path, set())
        if variant:
            colors, _ = palette_file(root / variant)
        return artwork_image(doc, colors).tobytes()

    def paint():
        page.locator('#colors button[data-id="3"]').click()
        page.locator("#art").click(position={"x": 4, "y": 4})
        expect(page.locator("#state")).to_have_text("未保存")

    def external(name):
        changed = json.loads(source.read_text(encoding="utf8"))
        changed["layers"][0]["name"] = name
        source.write_text(json.dumps(changed), encoding="utf8")

    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    icon = page.locator(".brand img")
    expect(icon).to_have_css("image-rendering", "pixelated")
    assert icon.evaluate("i => [i.naturalWidth,i.naturalHeight,i.width,i.height]") == [
        16,
        16,
        32,
        32,
    ]
    expect(page.locator("#file")).to_have_text("dew.pasc")
    assert "VOLC Pixel Code" in page.title()
    with Image.open(ROOT / "vpc/web/flame.png") as art:
        expected = Image.new("RGB", (16, 16), "#1e2026")
        expected.paste(art, mask=art.getchannel("A"))
        actual = Image.open(io.BytesIO(icon.screenshot())).convert("RGB")
        assert actual.tobytes() == expected.resize((32, 32), Image.Resampling.NEAREST).tobytes()
    assert pixels() == cli(source)
    evidence = ROOT / "build"
    evidence.mkdir(exist_ok=True)
    page.screenshot(path=evidence / "studio-wide.png")
    language = page.locator("html")
    expect(language).to_have_attribute("lang", "ja")
    page.locator("#en").click()
    expect(language).to_have_attribute("lang", "en")
    expect(page.locator("#state")).to_have_text("Saved")
    expect(page.locator("#count")).to_have_text("7 colors")
    expect(page.locator("#undo")).to_have_accessible_name("Undo")
    expect(page.locator("#palette option").first).to_have_text("Original palette")
    page.screenshot(path=evidence / "studio-english.png")
    page.reload()
    expect(page.locator("#state")).to_have_text("Saved")
    page.locator("#saveAs").click()
    for name, message in [
        ("wrong.png", "Enter a file name ending in .pasc."),
        ("dew.pasc", "Choose an unused file name in the same folder."),
    ]:
        page.locator("#newName").fill(name)
        page.locator("#form .primary").click()
        expect(page.locator("#nameError")).to_have_text(message)
    page.locator("#cancel").click()
    for width in (320, 390, 650, 651, 850, 851):
        page.set_viewport_size({"width": width, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
    page.set_viewport_size({"width": 390, "height": 844})
    page.screenshot(path=evidence / "studio-english-narrow.png", full_page=True)
    page.locator("#ja").click()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.screenshot(path=evidence / "studio-narrow.png", full_page=True)
    page.set_viewport_size({"width": 1280, "height": 800})
    page.locator("#more").click()
    page.locator("#scale").click()
    page.locator("#palette").select_option("ember.pasp")
    expect(page.locator("#state")).to_have_text("未保存")
    page.wait_for_function(
        "document.querySelector('#colors [data-id=\"3\"]').title.includes("
        + json.dumps(palette_file(root / "ember.pasp")[0]["3"])
        + ")"
    )
    assert pixels() == cli(source, "ember.pasp")
    page.locator("#en").click()
    expect(page.locator("#palette")).to_have_value("ember.pasp")
    expect(page.locator("#state")).to_have_text("Unsaved")
    assert pixels() == cli(source, "ember.pasp")
    page.locator("#ja").click()
    page.locator("#palette").select_option("")
    expect(page.locator("#state")).to_have_text("保存済み")
    external("auto")
    expect(page.locator("#layers button")).to_have_text("auto")
    paint()
    page.locator("#en").click()
    expect(page.locator("#state")).to_have_text("Unsaved")
    page.locator("#ja").click()
    page.locator("#undo").click()
    expect(page.locator("#state")).to_have_text("保存済み")
    page.locator("#redo").click()
    expect(page.locator("#state")).to_have_text("未保存")
    page.locator("#save").click()
    expect(page.locator("#state")).to_have_text("保存済み")
    assert pixels() == cli(source) and pixels()[3] == 255
    page.locator("#erase").click()
    page.locator("#art").click(position={"x": 4, "y": 4})
    expect(page.locator("#state")).to_have_text("未保存")
    external("external")
    expect(page.locator("#conflict")).to_be_visible()
    page.screenshot(path=evidence / "studio-conflict.png")
    page.locator("#hold").click()
    expect(page.locator("#state")).to_have_text("外部変更あり")
    page.locator("#en").click()
    expect(page.locator("#state")).to_have_text("Changed externally")
    assert pixels()[3] == 0
    page.locator("#save").click()
    expect(page.locator("#conflict h2")).to_have_text("File changed externally")
    page.locator("#reload").click()
    page.locator("#ja").click()
    expect(page.locator("#layers button")).to_have_text("external")
    assert pixels() == cli(source)
    page.locator("#erase").click()
    page.locator("#art").click(position={"x": 4, "y": 4})
    expect(page.locator("#state")).to_have_text("未保存")
    external("preserve")
    original = source.read_bytes()
    page.locator("#copy").click()
    page.locator("#newName").fill("copy.pasc")
    page.locator("#form .primary").click()
    expect(page.locator("#file")).to_have_text("copy.pasc")
    assert source.read_bytes() == original
    assert pixels() == cli(root / "copy.pasc") and pixels()[3] == 0
    assert not errors, errors
    print(
        "PASS: RGBA, variant, zoom, edit, save, undo/redo, auto reload, hold/reload/saveAs, responsive"
    )


def main():
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as driver:
        root = Path(temp).resolve()
        for name in ("dew.pasc", "ember.pasp"):
            shutil.copy(ROOT / "examples" / name, root)
        source = root / "dew.pasc"
        with create_server(root, source) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                browser = driver.chromium.launch(channel="msedge", headless=True)
                print("Edge", browser.version)
                english = browser.new_page(locale="en-US")
                english.goto(server.url)
                expect(english.locator("#state")).to_have_text("Saved")
                english.close()
                page = browser.new_page(locale="ja-JP", viewport={"width": 1280, "height": 800})
                page.set_default_timeout(7500)
                try:
                    check(page, root, source, server.url)
                finally:
                    browser.close()
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    main()
