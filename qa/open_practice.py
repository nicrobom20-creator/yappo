"""One local free conversation, continued by call, independent of fixed roleplay."""
from shutil import which

from playwright.sync_api import expect, sync_playwright
from voice import BASE, onboard, tone


def run(browser, style):
    p = browser.new_page(viewport={"width": 320, "height": 530}, is_mobile=True, has_touch=True)
    p.set_default_timeout(10000)
    p.route("https://*/**", lambda r: r.abort())
    p.route("**/api/tts*", lambda r: r.fulfill(body=tone(1), content_type="audio/wav"))
    errors = []
    p.on("pageerror", lambda error: errors.append(str(error)))
    onboard(p)
    p.add_init_script(f'localStorage.setItem("yappo_style","{style}")')
    p.goto(BASE + "/call")
    expect(p.locator(".voice-header h1")).to_contain_text("Свободная тема")
    expect(p.locator(".voice-room")).to_contain_text("Без ИИ")
    p.get_by_label("Назад в разговор").click()
    p.wait_for_url("**/chat?scene=free")
    expect(p.locator(".topic")).to_contain_text("Свободная тема")
    expect(p.locator(".offline-practice")).to_be_visible()
    field = p.get_by_label("Твой ответ")
    field.fill("I love music.")
    with p.expect_response("**/api/chat") as chat:
        field.press("Enter")
    assert chat.value.ok and chat.value.request.post_data_json["scene"] == "free"
    first = chat.value.json()
    assert first["source"] == "demo" and first["correction"] is None
    expect(p.locator(".theirs").last).to_contain_text(first["reply"])
    expect(p.locator(".dialogue-translate")).to_contain_text(first["translation"])
    field.fill("private draft")
    p.locator(".dial").tap()
    expect(p.locator(".voice-replay")).to_contain_text(first["reply"])
    p.locator("#call-line").fill("Let's talk about movies instead.")
    with p.expect_response("**/api/call") as call:
        p.get_by_text("Ответить", exact=True).tap()
    payload = call.value.request.post_data_json
    assert payload["scene"] == "free" and payload["history"][-1]["text"] == first["reply"]
    assert "private draft" not in str(payload)
    second = call.value.json()
    assert call.value.ok and second["reply"] != first["reply"] and second["source"] == "demo"
    expect(p.locator(".voice-replay")).to_contain_text(second["reply"])
    p.locator(".voice-header h1 button").tap()
    p.locator(".voice-options [data-topic=cafe]").tap()
    expect(p.locator(".voice-header h1")).to_contain_text("Кафе")
    p.locator(".voice-header h1 button").tap()
    p.locator(".voice-options [data-topic=free]").tap()
    expect(p.locator(".voice-replay")).to_contain_text(second["reply"])
    p.locator(".voice-header h1 button").tap()
    p.locator(".voice-new").tap()
    p.get_by_label("Назад в разговор").tap()
    expect(p.locator(".theirs")).to_have_count(1)
    expect(field).to_have_value("private draft")
    assert not errors, errors
    p.close()
    print("PASS", style, "free chat, call, roleplay, topic return, new conversation and private draft")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        for mode in ("minimal", "world"):
            run(browser, mode)
        browser.close()
