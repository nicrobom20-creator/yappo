"""Check the real mobile character rig on a loopback demo. No live speech service."""
import os
import uuid
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright
from voice import tone

BASE = "http://127.0.0.1:" + str(int(os.getenv("YAPPO_QA_PORT", "3033")))
CAST = ("parrot", "bunny", "bear", "fox", "cat", "lumi")


def blink(frame):
    # Seek the CSS animation to sample even the short lid crossover at low FPS.
    # A blink must preserve the line through both eyes from the Blender socket.
    result = frame.evaluate("""frame => {
        const eyes = frame.querySelector(".eyes"), lids = frame.querySelector(".lids");
        const [eye, lid] = [eyes, lids].map(el => el.getAnimations()[0]);
        const samples = 1000;
        const stepMs = eye.effect.getTiming().duration / samples;
        const theta = parseFloat(getComputedStyle(frame).getPropertyValue("--eye-line")) * Math.PI / 180;
        const x = Math.cos(theta), y = Math.sin(theta);
        const start = eye.currentTime;
        eye.pause();
        lid.pause();
        let minSum=2, closed=0, wasClosed=false, drift=0;
        const states = new Set();
        for(let i=0; i<samples; i++){
            eye.currentTime = lid.currentTime = stepMs*i;
            const open = getComputedStyle(eyes), shut = getComputedStyle(lids);
            const amount = +open.opacity, cover = +shut.opacity;
            minSum = Math.min(minSum, amount + cover);
            if (cover>.95 && !wasClosed) closed++;
            wasClosed = cover>.95;
            if (open.transform !== "none") {
                const m = new DOMMatrixReadOnly(open.transform);
                drift = Math.max(drift, Math.hypot((m.a-1)*x + m.c*y, m.b*x + (m.d-1)*y));
                states.add(m.d);
            }
        }
        eye.currentTime = lid.currentTime = start;
        eye.play();
        lid.play();
        return {minSum,closed,drift,states:states.size};
    }""")
    assert result["minSum"] >= .99 and result["closed"] == 2, result
    assert result["states"] >= 10 and result["drift"] < .002, result


def run(browser):
    page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page.set_default_timeout(7000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.route("https://*/**", lambda route: route.abort())
    sample = tone(2)
    page.route("**/api/tts*", lambda route: route.fulfill(content_type="audio/wav", body=sample))
    token = page.request.post(BASE + "/api/auth/demo", data={"device_id": uuid.uuid4().hex}).json()["token"]
    auth = {"Authorization": "Bearer " + token}
    profile = dict(language="en", mascot="parrot", daily_goal=10, timezone="UTC", consent_voice=False,
                   age_band="teen", consent_terms=True)
    assert page.request.post(BASE + "/api/onboarding", data=profile, headers=auth).ok
    page.add_init_script(f'localStorage.setItem("yappo_token", "{token}")')
    avatar = page.locator(".story-avatar")
    url = BASE + "/story/en-1-story"
    page.goto(url)
    expect(avatar.locator(".studio-motion")).to_be_visible()
    page.get_by_text("Начать диалог", exact=True).click()
    expect(avatar.locator(".studio-wave.studio-speak")).to_be_visible()
    # Speech can overlap an independent gesture. Neither audio playback nor
    # switching from greeting to joy should restart the head and breathing.
    avatar.evaluate("""el => {
        window.ongoing = el.getAnimations({subtree:true})
            .filter(a => ["look-around","inhale"].includes(a.animationName));
    }""")
    page.locator(".choice-btn").filter(has_text="A coffee to go").click()
    expect(avatar.locator(".studio-joy.studio-speak")).to_be_visible()
    assert avatar.evaluate("""el => {
        const active = el.getAnimations({subtree:true});
        const jaw = active.find(a => a.animationName==="syllables");
        const hop = active.find(a => a.animationName==="happy-hop");
        if (!jaw || !hop || window.ongoing.length !== 2 || !window.ongoing.every(a=>active.includes(a))) {
            return false;
        }
        const start = jaw.currentTime;
        jaw.pause();
        const heights = Array.from({length:20}, (_,i) => {
            jaw.currentTime = i*jaw.effect.getTiming().duration/20;
            const { transform } = getComputedStyle(jaw.effect.target);
            return new DOMMatrixReadOnly(transform).d;
        });
        jaw.currentTime = start;
        jaw.play();
        return Math.max(...heights) - Math.min(...heights) > .5;
    }""")
    if folder := os.getenv("YAPPO_SHOTS"):
        page.wait_for_timeout(300)
        page.screenshot(path=str(Path(folder) / "character-reaction.png"))
    expect(avatar.locator(".studio-speak")).to_have_count(0)
    expect(avatar.locator(".studio-joy")).to_have_count(0)
    assert not avatar.evaluate("""el=>el.getAnimations({subtree:true})
        .some(a=>["syllables","happy-hop"].includes(a.animationName))""")

    # Preview all heads with the same eyewear, including the unlockable Lumi,
    # without changing any inventory or account settings on the server.
    user = page.request.get(BASE + "/api/me", headers=auth).json()
    page.route("**/api/me", lambda route: route.fulfill(json=user))
    for i, mascot in enumerate(CAST):
        user.update(mascot=mascot, outfits=["glasses"])
        page.set_viewport_size({"width": 320, "height": 530} if i%2 else {"width": 390, "height": 844})
        page.goto(url)
        frame = avatar.locator(".studio-motion")
        expect(page.locator(f".story-avatar.rig-{mascot} .studio-motion")).to_be_visible()
        expect(frame.locator("[data-piece=glasses] image")).to_have_count(1)
        blink(frame)
        assert frame.evaluate("""el => {
            const bounds = selector => el.querySelector(".actor-head "+selector).getBoundingClientRect();
            const gear=bounds(".studio-items"), face=bounds(".face");
            return ["x","y","width","height"].every(k => Math.abs(gear[k]-face[k])<1);
        }"""), mascot
    page.emulate_media(reduced_motion="reduce")
    expect(avatar.locator(".studio-still")).to_be_visible()
    expect(avatar.locator(".studio-motion")).to_have_count(0)
    page.evaluate("localStorage.setItem('yappo_style', 'minimal')")
    page.reload()
    page.emulate_media(reduced_motion="no-preference")
    expect(avatar.locator(".studio-still")).to_be_visible()
    expect(avatar.locator(".studio-motion")).to_have_count(0)
    assert not errors, errors
    page.close()
    print("PASS voice + gesture, six projected blink lines, headwear, reduced motion and minimal style")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"),
                                     args=["--autoplay-policy=no-user-gesture-required"])
        run(browser)
        browser.close()
