"""Simulate WebViews that pan the visible area when a software keyboard opens."""
from shutil import which
from playwright.sync_api import sync_playwright, expect
from voice import BASE, onboard


def run(browser, style):
    p = browser.new_page(viewport={"width":390, "height":844}, has_touch=True, is_mobile=True)
    p.set_default_timeout(6500)
    p.route("https://*/**", lambda r:r.abort())
    p.route("**/api/tts*",lambda r:r.abort())
    onboard(p)
    p.add_init_script(f'localStorage.setItem("yappo_style","{style}")')

    def visible(selector):
        assert p.locator(selector).evaluate("""el=>{
          const rect = el.getBoundingClientRect();
          const top = visualViewport.offsetTop;
          return rect.top >= top-1 && rect.bottom <= top+visualViewport.height+1 &&
            rect.left >= 0 && rect.right <= innerWidth+1 &&
            el.contains(document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2));
        }"""), (selector, style, p.locator(selector).bounding_box())

    for scene, field, controls in [
        ("call", "#call-line", [".voice-header button:first-child[aria-label]",".voice-replay","#call-line",".voice-text button"]),
        ("chat", ".compose textarea", [".topic",".dial",".compose textarea",".compose button"]),
    ]:
        p.goto(BASE + "/" + scene + "?scene=cafe")
        p.locator(field).fill("A coffee, please.")
        for event, y in (("resize",258),("scroll",154),("scroll",183)):
            p.evaluate("""([event,y]) => {
                Object.defineProperty(visualViewport,'height',{value:310,configurable:true});
                Object.defineProperty(visualViewport,'offsetTop',{value:y,configurable:true});
                visualViewport.dispatchEvent(new Event(event));
            }""",[event,y])
            for selector in controls:
                visible(selector)
        p.evaluate("""() => {
            delete visualViewport.height;
            delete visualViewport.offsetTop;
            document.activeElement.blur();
            visualViewport.dispatchEvent(new Event("resize"));
        }""")
        expect(p.locator(field)).to_have_value("A coffee, please.")
        for selector in controls + ([".voice-end",".voice-mic"] if scene=="call" else [".dictate"]):
            visible(selector)
    p.close()
    print("PASS",style,"chat and call controls in a panned 310px visual viewport")


if __name__=="__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        for mode in ("minimal","world"):
            run(browser, mode)
        browser.close()
