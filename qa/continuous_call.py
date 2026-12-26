"""Loopback Chrome. Real Web Audio input and playback, simulated speech service."""
from shutil import which

from playwright.sync_api import expect, sync_playwright
from quiet_voice import voice_page
from voice import BASE


PROBE = """
const probe = window.probe = {opens:0, uploads:[], extraCalls:0};
navigator.mediaDevices.getUserMedia = async () => {
  probe.opens++;
  const ctx = new AudioContext();
  await ctx.resume();
  const dest = ctx.createMediaStreamDestination();
  const osc = ctx.createOscillator(), gain = ctx.createGain();
  osc.frequency.value = 220;
  osc.connect(gain); gain.connect(dest);
  gain.gain.value = 0;
  osc.start();
  probe.track = dest.stream.getAudioTracks()[0];
  probe.track.addEventListener("ended", () => ctx.close(), {once:true});
  probe.say = () => {
    const now = ctx.currentTime;
    // The first syllable is louder than all the others. If capture starts
    // only after the interruption is detected, that syllable is lost.
    for (const [t,v] of [[.06,.14],[.19,.047],[.31,.075],[.4,0],
                         [.57,.062],[.71,.031],[.82,.076],[.99,0]])
      gain.gain.setValueAtTime(v,now+t);
  };
  return dest.stream;
};
const play = HTMLMediaElement.prototype.play;
HTMLMediaElement.prototype.play = function(...args) {
  probe.player = this;
  return play.apply(this,args);
};
const send = window.fetch;
window.fetch = async (url,options) => {
  if (String(url).endsWith('/api/call')) {
    probe.extraCalls++;
    return Response.json({}, {status:409});
  }
  if (!String(url).endsWith('/api/speech')) return send(url,options);
  const form = options.body, file = form.get('audio');
  const data = await file.arrayBuffer();
  const pcm = await new OfflineAudioContext(1,1,16000).decodeAudioData(data);
  const samples = pcm.getChannelData(0);
  let first = -1, last = -1, loud = 0;
  for (let i=0; i<samples.length; ++i) {
    if (Math.abs(samples[i]) > .014) {
      if (first < 0) first = i;
      last = i;
    }
    if (Math.abs(samples[i]) > .1) loud++;
  }
  probe.uploads.push({type:file.type, mode:form.get("mode"), turn:JSON.parse(form.get("turn")),
                      span:(last-first)/pcm.sampleRate, loud});
  const n = probe.uploads.length;
  if (probe.offline) throw new TypeError("offline");
  if (probe.delay) await new Promise(resolve=>{ probe.release = resolve; });
  return Response.json({text:'Question '+n,turn:{
    reply:'Reply '+n,call_limit:180,call_seconds:n*12,source:'demo'
  }});
};
"""


def run(browser):
    p = voice_page(browser, 3)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.add_init_script(PROBE)
    p.goto(BASE + "/call?scene=practice-gate")
    menu = p.get_by_role("button", name="Без нажатий", exact=True)
    select = p.get_by_role("button", name="Непрерывный разговор", exact=True)
    accept = p.get_by_role("button", name="Включить микрофон", exact=True)
    stop = p.get_by_role("button", name="Выключить непрерывный разговор", exact=True)
    speaking = p.locator(".rig-speaking")

    def start(previous):
        menu.click()
        select.click()
        assert p.evaluate("probe.opens") == previous
        accept.click()
        stop.wait_for()
        p.wait_for_function("() => probe.track?.enabled && probe.track.readyState==='live'")
        assert p.evaluate("probe.opens") == previous + 1
        expect(speaking).to_have_count(0)
        p.wait_for_timeout(450)  # allow the audio graph to settle in silence

    speaking.wait_for()
    start(0)
    assert p.evaluate("probe.uploads.length===0")
    p.evaluate("probe.say()")
    p.get_by_text("Reply 1", exact=True).wait_for()
    speaking.wait_for()
    p.wait_for_function("probe.player.currentTime > .4 && !probe.player.paused")
    assert p.evaluate("probe.track.enabled && probe.track.readyState==='live'")
    # No tap. Require a real interruption, well before the three-second EOF.
    p.evaluate("probe.say()")
    expect(speaking).to_have_count(0, timeout=1400)
    assert p.evaluate("probe.player.paused && !probe.player.ended")
    p.get_by_text("Reply 2", exact=True).wait_for()
    speaking.wait_for()
    uploads = p.evaluate("probe.uploads")
    assert len(uploads) == 2 and p.evaluate("probe.opens===1")
    for clip in uploads:
        assert clip["type"] == "audio/wav" and clip["mode"] == "call"
        assert clip["span"] > .82 and clip["loud"] > 350, clip
        assert clip["turn"]["scene"] == "practice-gate"
    assert uploads[1]["turn"]["history"][-2:] == [
        {"role": "user", "text": "Question 1"}, {"role": "assistant", "text": "Reply 1"}]
    print("PASS one stream, two WAVs with opening syllables, voice interruption and updated history")

    # Interrupted playback must not restart listening when the app returns.
    p.evaluate("window.dispatchEvent(new Event('pagehide'))")
    menu.wait_for()
    expect(speaking).to_have_count(0)
    p.evaluate("window.dispatchEvent(new Event('pageshow'))")
    assert p.evaluate("probe.track.readyState==='ended' && probe.player.paused")
    start(1)
    pause = p.get_by_role("button", name="Поставить микрофон на паузу", exact=True)
    resume = p.get_by_role("button", name="Возобновить микрофон", exact=True)
    pause.click()
    assert p.evaluate("!probe.track.enabled")
    p.evaluate("probe.say()")
    p.wait_for_timeout(1200)
    resume.click()
    assert p.evaluate("probe.track.enabled && probe.opens===2")
    p.evaluate("probe.say()")
    p.wait_for_timeout(350)
    stop.click()
    menu.wait_for()
    assert p.evaluate("probe.track.readyState==='ended'")
    start(2)
    p.evaluate("probe.say()")
    p.wait_for_timeout(350)
    p.get_by_role("button", name="Назад в разговор", exact=True).click()
    p.wait_for_url(BASE + "/chat?scene=practice-gate")
    p.wait_for_timeout(1500)  # beyond the normal end-of-phrase upload time
    assert p.evaluate("probe.opens===3 && probe.track.readyState==='ended'")
    assert p.evaluate("probe.uploads.length===2 && probe.extraCalls===0")
    assert not errors, errors
    print("PASS pagehide, explicit stop and exit without extra requests")
    p.close()


def delayed(browser):
    p = voice_page(browser, 3)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.add_init_script(PROBE + """
        // Simulate a WebView without AudioWorklet. Confirm a response
        // delayed beyond the next utterance cannot speak over the learner.
        Object.defineProperty(window,"AudioWorkletNode",{value:undefined});
        probe.delay=true;
    """)
    p.goto(BASE + "/call?scene=practice-gate")
    menu = p.get_by_role("button", name="Без нажатий", exact=True)
    menu.click()
    p.get_by_role("button", name="Непрерывный разговор", exact=True).click()
    p.get_by_role("button", name="Включить микрофон", exact=True).click()
    p.get_by_text("Микрофон включён. Можешь говорить", exact=True).wait_for()
    p.evaluate("probe.say()")
    p.wait_for_function("!!probe.release")
    p.evaluate("probe.say()")
    p.get_by_text("Сначала отвечу на предыдущую фразу", exact=True).wait_for()
    assert p.evaluate("probe.uploads.length===1")
    p.evaluate("probe.delay=false; probe.release()")
    p.get_by_text("Reply 2", exact=True).wait_for()
    p.locator(".rig-speaking").wait_for()
    assert p.evaluate("probe.uploads.length===2 && probe.uploads[1].turn.history.at(-1).text==='Reply 1'")
    p.evaluate("probe.offline=true; probe.say()")
    menu.wait_for()
    expect(p.locator(".call-meter")).to_contain_text("Связь прервалась")
    assert p.evaluate("probe.track.readyState==='ended' && probe.uploads.length===3")
    assert not errors, errors
    print("PASS fallback WebView, delayed response, sequential requests and offline shutdown")
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"),
                                     args=["--autoplay-policy=no-user-gesture-required"])
        run(browser)
        delayed(browser)
        browser.close()
