"""Loopback-only checks for the partner orbit, using software WebGL and a mock offer.

Run against the built app, e.g. YAPPO_PORTAL_TEST_PORT=3033 python qa/partner_motion.py.
"""
from shutil import which

from playwright.sync_api import expect, sync_playwright

from partner_portal import BASE, OFFER


def exercise(browser):
    context = browser.new_context(viewport={"width": 393, "height": 852}, device_scale_factor=3)
    page = context.new_page()
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(BASE + "/") else route.abort())
    page.route("**/api/partners/offer", lambda route: route.fulfill(json=OFFER))
    # Model slow frames deterministically. Don't assert a CI-specific minimum FPS.
    page.add_init_script("""
      window.framesDrawn = 0;
      const raf = window.requestAnimationFrame.bind(window);
      window.requestAnimationFrame = cb => raf(t => cb(t * 10));
      const proto = WebGL2RenderingContext.prototype;
      const draw = proto.drawElementsInstanced;
      proto.drawElementsInstanced = function(...args) {
        window.framesDrawn++;
        return draw.apply(this, args);
      };
      window.dragged = false;
      window.addEventListener('gotpointercapture', e => {
        if (e.target.tagName === 'CANVAS') window.dragged = true;
      });
    """)
    page.goto(BASE + "/partners")
    canvas = page.locator(".p-orb canvas")
    image = page.locator(".p-orb img")
    expect(page.locator(".p-live canvas")).to_be_visible()
    page.wait_for_function("""() => {
      const c = document.querySelector('.p-orb canvas');
      return framesDrawn > 0 && c.width === c.clientWidth;
    }""")
    page.mouse.move(188, 240)
    page.mouse.down()
    page.mouse.move(262, 256, steps=4)
    page.mouse.up()
    assert page.evaluate("dragged")

    page.locator("#calc").evaluate("el => el.scrollIntoView()")
    expect(canvas).not_to_be_in_viewport()
    page.wait_for_timeout(250)
    paused = page.evaluate("framesDrawn")
    page.wait_for_timeout(300)
    assert page.evaluate("framesDrawn") == paused
    page.evaluate("scrollTo(0, 0)")
    page.wait_for_function("previous => framesDrawn > previous", arg=paused)

    page.emulate_media(reduced_motion="reduce")
    expect(page.locator(".p-live")).to_have_count(0)
    expect(image).to_be_visible()
    page.locator("#how").evaluate("el => el.scrollIntoView()")
    expect(image).to_have_attribute("src", "/partners-art/phase-1.webp")
    page.emulate_media(reduced_motion="no-preference")
    expect(page.locator(".p-live canvas")).to_be_visible()

    canvas.evaluate("""el => {
      window.contextLoss = el.getContext('webgl2').getExtension('WEBGL_lose_context');
      contextLoss.loseContext();
    }""")
    expect(page.locator(".p-live")).to_have_count(0)
    expect(image).to_be_visible()
    page.locator("#terms").evaluate("el => el.scrollIntoView()")
    expect(image).to_have_attribute("src", "/partners-art/phase-2.webp")
    lost = page.evaluate("framesDrawn")
    page.evaluate("contextLoss.restoreContext()")
    page.wait_for_function("previous => framesDrawn > previous", arg=lost)
    expect(page.locator(".p-live canvas")).to_be_visible()
    assert not errors, errors
    context.close()
    print("PASS adaptive resolution, drag, visibility, reduced motion and context loss")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"),
                                     args=["--enable-unsafe-swiftshader"])
        exercise(browser)
        browser.close()
