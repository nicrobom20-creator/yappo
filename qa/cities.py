"""Loopback-only city and fitting-room journeys on disposable demo profiles."""
from pathlib import Path
from shutil import which
from uuid import uuid4
import os

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:3033"
TRIPS = [
    ("en", "parrot", "edinburgh", "Эдинбург"),
    ("zh", "fox", "xian", "Сиань"),
    ("it", "cat", "venice", "Венеция"),
    ("es", "bear", "seville", "Севилья"),
    ("de", "bunny", "hamburg", "Гамбург"),
    ("fr", "parrot", "lyon", "Лион"),
]


def run(browser, code, mascot, city, name):
    context = browser.new_context(viewport={"width": 320 if code in ("zh","it") else 390, "height": 820})
    p = context.new_page()
    p.set_default_timeout(8000)
    errors, writes = [], []
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    p.on("request", lambda r: writes.append(r.url) if "/api/shop/" in r.url and r.method == "POST" else None)
    p.route("https://*/**", lambda r: r.abort())
    p.route("**/api/tts*", lambda r: r.fulfill(status=503, body=""))
    token = p.request.post(BASE + "/api/auth/demo", data={"device_id": uuid4().hex}).json()["token"]
    auth = {"Authorization": "Bearer " + token}
    assert p.request.post(BASE + "/api/onboarding", headers=auth, data=dict(
        language=code, mascot=mascot, daily_goal=10, timezone="UTC", age_band="teen", consent_terms=True)).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}")')

    def check(view):
        p.evaluate("document.fonts.ready")
        p.wait_for_timeout(300)
        if folder := os.getenv("YAPPO_SHOTS"):
            p.screenshot(path=str(Path(folder) / (city + "-" + view + ".png")))
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")

    p.goto(BASE + "/")
    p.get_by_label("Выбрать город").click()
    p.get_by_role("button", name=name, exact=True).click()
    p.locator("h1").get_by_text(name, exact=True).wait_for()
    p.wait_for_function("key=>document.querySelector('.nw-bg')?.src.includes('/'+key+'-720.webp') && document.querySelector('.nw-bg').naturalWidth===720", arg=city)
    check("city")
    p.reload()
    p.locator("h1").get_by_text(name, exact=True).wait_for()
    p.locator(".nw-local summary").click()
    p.get_by_text("Значок за раздел · посмотреть", exact=True).click()
    p.locator(".wr-name").first.wait_for()
    assert p.locator(".wr-name").first.inner_text() == name
    p.get_by_label("Примерить · " + name, exact=True).click()
    p.locator("dialog[open]").wait_for()
    check("pin")
    p.get_by_label("Закрыть примерку").click()
    p.locator(".wr-tabs").get_by_text("Вещи", exact=True).click()
    p.locator(".wr-name").first.wait_for()
    check("wardrobe")
    p.get_by_label("Примерить · Очки", exact=True).click()
    p.locator("dialog[open] [data-piece=glasses] image").first.wait_for(state="attached")
    p.wait_for_function("""() => {
        const dialog = document.querySelector("dialog[open]");
        const img = dialog.querySelector(".studio-motion .face");
        const gear = dialog.querySelector(".actor-head .studio-items");
        return img && gear && img.getBoundingClientRect().width > 0 &&
          Math.abs(img.getBoundingClientRect().left - gear.getBoundingClientRect().left) < 1;
    }""")
    check("glasses")
    assert not errors and not writes, (errors, writes)
    print("PASS", name, mascot, "reload, souvenir, preview without spending", flush=True)
    context.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        for trip in TRIPS:
            run(browser, *trip)
        browser.close()
