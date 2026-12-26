"""Loopback only. Synthetic recording, delayed STT and TTS, real local call service."""
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
import uuid

from playwright.sync_api import sync_playwright
from voice import BASE, tone

PROBE = """
const orig = window.fetch.bind(window);
window.turns = [];
window.localSpeech = [];
window.skipVoice = false;
window.slowAudio = false;
Object.defineProperty(window, 'webkitSpeechRecognition', {value:undefined});
Object.defineProperty(window, 'SpeechRecognition', {value:undefined});
Object.defineProperty(window, 'SpeechSynthesisUtterance', {value: class {}});
Object.defineProperty(window, 'speechSynthesis', {value:{
  getVoices:()=>window.skipVoice ? [] : [{lang:"en-US",localService:true}],
  speak(u){
    localSpeech.push(performance.now());
    u.onstart?.();
    this.end=setTimeout(()=>u.onend?.(),350);
  },
  cancel(){clearTimeout(this.end)}
}});
const delay=(ms,signal)=>new Promise((resolve,reject)=>{
  const t=setTimeout(resolve,ms);
  signal?.addEventListener('abort',()=>{clearTimeout(t);reject(new DOMException('abort','AbortError'))},{once:true});
});
window.fetch=async (url, opts={})=>{
  const t=turns.at(-1);
  if(url==='/api/speech'){
    t.upload=performance.now();
    t.bytes=opts.body.get('audio').size;
    t.callMode=opts.body.get('mode');
    t.scene=JSON.parse(opts.body.get('turn')).scene;
    await delay(350, opts.signal);
    return new Response(JSON.stringify({text:'I need a ticket.'}));
  }
  if(url==='/api/call'){
    if(window.stall)await delay(4000,opts.signal);
    t.call=performance.now();
    const response=await orig(url,opts);
    t.received=performance.now();
    return response;
  }
  if(url.startsWith('/api/tts?') && t){
    t.audio=performance.now();
    if(slowAudio)await delay(3200,opts.signal);
  }
  return orig(url,opts);
};
document.addEventListener('click',e=>{
  if(e.target.closest('[aria-label="Остановить запись"]'))turns.push({stop:performance.now()});
},true);
new MutationObserver(()=>{
  const t=turns.at(-1);
  if(t?.audio && !t.started && document.querySelector('.rig-speaking'))t.started=performance.now();
}).observe(document,{subtree:true,attributes:true,childList:true});
"""


def run(browser):
    p = browser.new_page(viewport={"width": 375, "height": 780})
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("https://*/**", lambda r: r.abort())
    p.route("**/api/tts*", lambda r: r.fulfill(content_type="audio/wav", body=tone(1)))
    token = p.request.post(BASE + "/api/auth/demo", data={"device_id": uuid.uuid4().hex}).json()["token"]
    data = dict(language="en", mascot="parrot", daily_goal=10, timezone="UTC", consent_voice=True,
                age_band="teen", consent_terms=True)
    assert p.request.post(BASE + "/api/onboarding", data=data, headers={"Authorization": "Bearer " + token}).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}");' + PROBE)
    p.goto(BASE + "/call?scene=practice-gate")
    p.locator(".rig-speaking").wait_for(timeout=6000)
    for slow, native in [(False, True), (True, True), (True, False)]:
        p.evaluate("value=>window.skipVoice=!value", native)
        p.evaluate("value=>window.slowAudio=value", slow)
        p.get_by_label("Сказать вслух").click()
        stop = p.get_by_label("Остановить запись")
        stop.wait_for(timeout=5000)
        p.wait_for_timeout(800)
        stop.click()
        p.wait_for_function("turns.at(-1)?.started", timeout=7000)
        t = p.evaluate("turns.at(-1)")
        assert t["bytes"] > 500
        times = [round(t[b]-t[a]) for a, b in (("stop","upload"), ("upload","call"),
                   ("call","received"), ("received","started"), ("stop","started"))]
        print("slow" if slow else "fast", "device" if native else "network only", "stop/upload, STT, API, audio start, total (ms)", times, flush=True)
        assert t["callMode"] == "call" and t["scene"] == "practice-gate"
        if slow and native:
            assert p.evaluate("localSpeech.length===1")
            assert 350 <= times[3] < 1100, times
        else:
            assert p.evaluate("localSpeech.length")==int(slow)
    p.evaluate("window.stall=true")
    p.fill("#call-line", "Keep this draft")
    p.get_by_text("Ответить", exact=True).click()
    p.get_by_text("Остановить ожидание", exact=True).click()
    assert p.input_value("#call-line") == "Keep this draft"
    assert p.get_by_text("Ответить", exact=True).is_enabled()
    p.evaluate("window.stall=false;window.skipVoice=false;window.slowAudio=true")
    p.get_by_text("медленно", exact=True).click()
    p.evaluate("window.dispatchEvent(new Event('pagehide'))")
    p.wait_for_timeout(1450)
    assert p.evaluate("localSpeech.length===1")
    assert not errors, errors
    p.close()


if __name__ == "__main__":
    with TemporaryDirectory() as folder, sync_playwright() as pw:
        path = Path(folder) / "probe.wav"
        path.write_bytes(tone(12))
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"), args=[
            "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
            "--autoplay-policy=no-user-gesture-required", "--use-file-for-fake-audio-capture=" + str(path)])
        run(browser)
        browser.close()
