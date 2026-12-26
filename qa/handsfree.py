"""Loopback Chrome. Real MediaRecorder, synthetic mic, local-only replies."""
from shutil import which

from playwright.sync_api import expect, sync_playwright
from voice import BASE, onboard, tone


PROBE = """
const probe = window.probe = {opens:0, starts:0, uploads:[], hum:false};
navigator.mediaDevices.getUserMedia = async () => {
  probe.opens++;
  const ctx = new AudioContext();
  await ctx.resume();
  const dest = ctx.createMediaStreamDestination();
  const osc = ctx.createOscillator(), gain = ctx.createGain();
  osc.connect(gain); gain.connect(dest);
  gain.gain.value = probe.hum ? .022 : 0;
  osc.start();
  probe.say = () => {
    const now = ctx.currentTime;
    for (const [t,v] of [[.06,.08],[.34,.023],[.52,.05],[.75,0]])
      gain.gain.setValueAtTime(v,now+t);
  };
  probe.track = dest.stream.getAudioTracks()[0];
  return dest.stream;
};
const start = MediaRecorder.prototype.start;
MediaRecorder.prototype.start = function(...args) {
  start.apply(this,args);
  probe.starts++;
};
// Only advance the idle deadline of the final mic test. The audio and
// silence detector use the real Web Audio clock throughout.
const timer = window.setTimeout.bind(window);
window.setTimeout = (cb,delay,...args) => timer(cb,
  probe.hum && probe.track?.enabled && delay===10000 ? 900 : delay,...args);
const send = window.fetch;
window.fetch = (...args) => {
  if (!String(args[0]).endsWith('/api/speech')) return send(...args);
  const form = args[1].body;
  probe.uploads.push({enabled:probe.track.enabled, state:probe.track.readyState,
    bytes:form.get('audio').size,mode:form.get('mode'),turn:JSON.parse(form.get('turn'))});
  const n = probe.uploads.length;
  return Promise.resolve(Response.json({text:'Question '+n,turn:{
    reply:'Reply '+n,call_limit:180,call_seconds:n*12,source:'demo'
  }}));
};
"""


def run(browser):
    p = browser.new_page(viewport={"width": 375, "height": 720}, is_mobile=True, has_touch=True)
    p.set_default_timeout(7000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("https://*/**", lambda r: r.abort())
    sound = tone(2)
    p.route("**/api/tts*", lambda r: r.fulfill(content_type="audio/wav", body=sound))
    onboard(p)
    p.add_init_script(PROBE)
    p.goto(BASE + "/call?scene=practice-gate")
    button = p.get_by_role("button", name="Без нажатий", exact=True)
    accept = p.get_by_role("button", name="Включить микрофон", exact=True)
    cancel = p.get_by_role("button", name="Выключить режим без нажатий", exact=True)
    speaking = p.locator(".rig-speaking")
    speaking.wait_for()
    button.click()
    accept.wait_for()
    assert p.evaluate("probe.opens===0")
    accept.click()
    for n in (1, 2):
        p.wait_for_function("n=>probe.starts===n && probe.track.enabled", arg=n)
        assert p.evaluate("probe.opens===1 && probe.track.readyState==='live'")
        expect(speaking).to_have_count(0)
        p.evaluate("probe.say()")
        p.get_by_text(f"Reply {n}", exact=True).wait_for()
        speaking.wait_for()
        assert p.evaluate("!probe.track.enabled && probe.track.readyState==='live'")
    uploads = p.evaluate("probe.uploads")
    assert len(uploads) == 2
    for upload in uploads:
        assert upload["mode"] == "call" and upload["bytes"] > 500 and not upload["enabled"]
        assert upload["state"] == "live" and upload["turn"]["scene"] == "practice-gate"
    assert uploads[1]["turn"]["history"][-2:] == [
        {"role": "user", "text": "Question 1"}, {"role": "assistant", "text": "Reply 1"}]
    # Interrupt the second reply, then explicitly disable the microphone.
    p.get_by_label("Сказать вслух").click()
    p.wait_for_function("probe.starts===3 && probe.track.enabled")
    expect(speaking).to_have_count(0)
    cancel.click()
    button.wait_for()
    assert p.evaluate("probe.opens===1 && probe.track.readyState==='ended'")
    print("PASS opt-in, two turns, one stream, muted playback, updated history, interruption and stop")

    button.click()
    accept.click()
    p.wait_for_function("probe.starts===4 && probe.track.enabled")
    p.evaluate("window.dispatchEvent(new Event('pagehide'))")
    button.wait_for()
    assert p.evaluate("probe.opens===2 && probe.track.readyState==='ended'")
    p.evaluate("probe.hum=true")
    button.click()
    accept.click()
    p.wait_for_function("probe.starts===5")
    button.wait_for()
    assert p.evaluate("probe.opens===3 && probe.track.readyState==='ended' && probe.uploads.length===2")
    assert not errors, errors
    print("PASS pagehide and no upload on a steady hum at the idle deadline")
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"),
                                     args=["--autoplay-policy=no-user-gesture-required"])
        run(browser)
        browser.close()
