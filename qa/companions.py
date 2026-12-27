"""Artwork, voice and feedback checks. Only the local demo and a generated test tone."""
import os
import uuid
from pathlib import Path
from shutil import which

from playwright.sync_api import sync_playwright, expect
from voice import BASE, tone


def run(browser):
    p = browser.new_page(viewport={"width": 392, "height": 724}, has_touch=True, is_mobile=True,
                         reduced_motion="no-preference")
    errors = []
    p.set_default_timeout(10000)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("https://*/**", lambda r: r.abort())
    sound = tone(1)
    p.route("**/api/tts*", lambda r: r.fulfill(content_type="audio/wav", body=sound))
    token = p.request.post(BASE + "/api/auth/demo", data={"device_id": uuid.uuid4().hex}).json()["token"]
    auth = {"Authorization": "Bearer " + token}
    data = dict(language="en", mascot="parrot", daily_goal=10, timezone="UTC", consent_voice=True,
                age_band="teen", consent_terms=True)
    assert p.request.post(BASE + "/api/onboarding", data=data, headers=auth).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}")')
    p.add_init_script("""
        // Observe actual decoded audio and scheduled notes, including on mobile.
        window.loops = []; window.hits = [];
        const start = AudioBufferSourceNode.prototype.start;
        AudioBufferSourceNode.prototype.start = function(...args) {
            if (this.loop) loops.push(this);
            return start.apply(this, args);
        };
        const note = OscillatorNode.prototype.start;
        OscillatorNode.prototype.start = function(...args) {
            hits.push(this);
            return note.apply(this, args);
        };
    """)
    p.goto(BASE + "/story/en-1-story")
    expect(p.locator(".story-avatar.rig-speaking")).to_be_visible()
    p.get_by_text("Начать диалог", exact=True).click()
    p.get_by_text("Повторить за Оливером", exact=True).click()
    expect(p.locator(".story-avatar.rig-point.rig-speaking")).to_be_visible()
    expect(p.locator(".mic")).to_be_enabled()
    expect(p.locator(".studio-speak")).to_be_visible()
    expect(p.locator(".story-avatar.rig-speaking")).to_have_count(0)
    p.wait_for_function("() => loops.length === 1 && loops[0].context.state === 'running'")
    assert p.evaluate("Math.abs(loops[0].buffer.duration - 72) < .1")
    assert p.evaluate("loops[0].buffer.getChannelData(0).some(sample => Math.abs(sample) > .1)")
    p.get_by_text("▶ ещё раз", exact=True).click()
    expect(p.locator(".story-avatar.rig-speaking")).to_be_visible()
    p.wait_for_function("() => loops[0].context.state === 'suspended'")
    p.wait_for_function("() => loops[0].context.state === 'running'")
    expect(p.locator(".story-card")).to_contain_text("Hello! What can I get you?")
    assert p.locator(".studio-motion").evaluate("""el => {
        const animations = el.getAnimations({subtree:true});
        return animations.some(a => a.animationName === 'inhale' && a.playState === 'running') &&
               animations.every(a => !a.effect.getKeyframes().some(k => k.easing.includes('steps')));
    }""")
    for width, height in ((320, 530), (375, 640), (390, 844), (392, 724)):
        p.set_viewport_size({"width": width, "height": height})
        p.evaluate("() => document.fonts.ready")
        p.wait_for_timeout(150)
        header, bird, card, mic = [p.locator(css).bounding_box() for css in
                                   ("header", ".story-avatar .studio-frame", ".story-card", ".mic")]
        assert header["y"] + header["height"] <= bird["y"], (width, header, bird)
        assert bird["height"] >= 75 and bird["y"] + bird["height"] <= card["y"], (width, bird, card)
        assert mic["y"] + mic["height"] <= height, (height, mic)
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if folder := os.getenv("YAPPO_SHOTS"):
        p.screenshot(path=str(Path(folder) / "Story.png"))
    p.emulate_media(reduced_motion="reduce")
    assert not p.locator(".story-avatar").evaluate("e => e.getAnimations({subtree:true}).length")
    p.get_by_text("Повторить позже", exact=True).click()
    expect(p.locator(".cafe-question")).to_be_visible()
    p.get_by_text("A coffee for here, please.", exact=True).click()
    expect(p.locator(".story-avatar.rig-sad")).to_be_visible()
    assert not p.locator(".story-avatar").evaluate("e => e.getAnimations({subtree:true}).length")
    expect(p.locator(".coffee-serving.cup")).to_be_visible()
    assert not p.locator(".coffee-serving").evaluate("e => e.getAnimations().length")
    p.get_by_text("К вопросу Оливера", exact=True).click()
    expect(p.locator(".coffee-serving")).to_have_count(0)
    expect(p.locator(".cafe-question h2")).to_have_text("Hello! What can I get you?")
    p.get_by_text("A coffee to go, please.", exact=True).click()
    expect(p.locator(".story-avatar.rig-celebrate")).to_be_visible()
    p.get_by_text("Произнести ответ", exact=True).click()
    expect(p.locator(".mic")).to_be_enabled()
    expect(p.locator(".story-line")).to_have_text("A coffee to go, please.")
    expect(p.locator(".coffee-serving.takeaway")).to_be_visible()
    p.goto(BASE + "/story/en-1-story")
    expect(p.locator(".london-doorway img")).to_be_visible()
    expect(p.locator(".london-doorway video")).to_have_count(0)
    p.emulate_media(reduced_motion="no-preference")
    p.route("**/journey/doorway*.webp", lambda r: r.abort())
    p.reload()
    expect(p.locator(".coffee-welcome")).to_be_visible()
    expect(p.locator(".london-doorway")).to_have_count(0)
    expect(p.locator(".london-counter")).to_have_css("opacity", "1")
    p.get_by_text("Начать диалог", exact=True).click()
    expect(p.locator(".cafe-question")).to_be_visible()
    steps = [dict(type="choice", prompt=word, options=["Tea", "Coffee", "Water"], answer=answer)
             for word, answer in (("Чай", 0), ("Вода", 2))]
    p.route("**/api/lessons/en-life-1", lambda r: r.fulfill(json=dict(
        id="en-life-1", title="В кафе", city="london", xp=20, tts="en-US", steps=steps)))
    p.goto(BASE + "/trial/en-life-1")
    expect(p.locator(".lesson-actor.rig-wave")).to_be_visible()
    # Seek the CSS animation itself. 24 samples must produce different joint
    # rotations even if the CI host is too busy to capture video at frame rate.
    assert p.locator(".lesson-actor .paw-right").evaluate("""el => {
        const wave = el.getAnimations().find(a => a.animationName === "salute");
        const matrices = new Set();
        wave.pause();
        for (let i=0; i<24; i++) {
            wave.currentTime = 400+i*14;
            matrices.add(getComputedStyle(el).transform);
        }
        wave.play();
        return matrices.size;
    }""") >= 23
    p.locator("button.choice-btn").filter(has_text="Tea").first.click()
    expect(p.locator(".lesson-actor.rig-listen")).to_be_visible()
    p.get_by_text("Проверить", exact=True).click()
    expect(p.locator(".lesson-actor.rig-celebrate")).to_be_visible()
    expect(p.locator(".choice-good")).to_contain_text("Tea")
    expect(p.locator(".studio-joy")).to_be_visible()
    assert p.evaluate("hits.length > 0 && hits.every(n => n.context === hits[0].context)")
    positive = p.evaluate("hits[0].frequency.value")
    p.evaluate("window.hits.length = 0")
    if folder := os.getenv("YAPPO_SHOTS"):
        p.wait_for_timeout(450)
        p.screenshot(path=str(Path(folder) / "Feedback.png"))
    p.get_by_text("Дальше", exact=True).click()
    expect(p.locator(".lesson-actor.rig-idle")).to_be_visible()
    p.locator("button.choice-btn").filter(has_text="Coffee").first.click()
    p.get_by_text("Проверить", exact=True).click()
    expect(p.locator(".lesson-actor.rig-sad .studio-sad")).to_be_visible()
    assert p.evaluate("hits[0].frequency.value") < positive
    if folder := os.getenv("YAPPO_SHOTS"):
        p.wait_for_timeout(270)
        p.screenshot(path=str(Path(folder) / "Retry.png"))
    expect(p.locator(".choice-bad")).to_contain_text("Coffee")
    expect(p.locator(".choice-good")).to_contain_text("Water")
    expect(p.locator(".lesson-actor.rig-idle")).to_be_visible()
    p.get_by_label("Выключить звук", exact=True).click()
    p.wait_for_function("() => hits[0].context.state === 'closed' && loops.every(n => n.context.state === 'closed')")
    p.reload()
    p.locator("button.choice-btn").filter(has_text="Tea").first.click()
    p.get_by_text("Проверить", exact=True).click()
    expect(p.locator(".lesson-actor.rig-celebrate")).to_be_visible()
    assert p.evaluate("hits.length === 0 && loops.length === 0")
    p.get_by_label("Включить звук", exact=True).click()
    p.goto(BASE + "/settings")
    toggle = p.get_by_label("Меньше движения")
    toggle.check()
    p.reload()
    expect(toggle).to_be_checked()
    p.goto(BASE + "/trial/en-life-1")
    expect(p.locator(".lesson-actor .studio-still")).to_be_visible()
    expect(p.locator(".studio-motion")).to_have_count(0)
    assert not p.locator(".learn-bubble").evaluate("el => el.getAnimations().length")
    p.goto(BASE + "/settings")
    p.emulate_media(reduced_motion="reduce")
    expect(toggle).to_be_disabled()
    p.emulate_media(reduced_motion="no-preference")
    toggle.uncheck()
    p.goto(BASE + "/trial/en-life-1")
    expect(p.locator(".lesson-actor .studio-motion")).to_be_visible()
    p.route("**/mascots/yappo-joints.webp*", lambda route: route.abort())
    p.goto(BASE + "/story/en-1-story")
    expect(p.locator(".story-avatar .studio-still img")).to_be_visible()
    expect(p.locator(".story-avatar .studio-motion")).to_have_count(0)
    p.route("**/mascots/parrot-*.webp*", lambda route: route.abort())
    p.goto(BASE + "/story/en-1-story")
    expect(p.locator(".story-avatar svg")).to_be_visible()
    assert not errors, errors
    print("PASS story character, lesson music, speech priority, mute, four sizes, reduced motion and answer cues")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"),
                                     args=["--autoplay-policy=no-user-gesture-required"])
        run(browser)
        browser.close()
