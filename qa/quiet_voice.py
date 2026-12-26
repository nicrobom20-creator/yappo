"""Loopback lesson and call. A real MediaRecorder captures signals from Web Audio."""
from shutil import which
from playwright.sync_api import sync_playwright, expect
from voice import BASE, onboard, tone


def voice_page(browser, duration):
    p = browser.new_page(viewport={"width": 375, "height": 720}, is_mobile=True, has_touch=True)
    p.set_default_timeout(7000)
    p.route("https://*/**", lambda r: r.abort())
    sound = tone(duration)
    p.route("**/api/tts*", lambda r: r.fulfill(content_type="audio/wav", body=sound))
    onboard(p)
    p.add_init_script("""
        Object.defineProperty(window, 'webkitSpeechRecognition', {value:undefined});
        Object.defineProperty(window, 'SpeechRecognition', {value:undefined});
    """)
    return p


def tail_level(p, start, end):
    return p.evaluate("""async ([start,end]) => {
        const ctx = new OfflineAudioContext(1,1,16000);
        const clip = await ctx.decodeAudioData(await firstClip.arrayBuffer());
        const data = clip.getChannelData(0).slice(start*clip.sampleRate, end*clip.sampleRate);
        return Math.sqrt(data.reduce((s,n)=>s+n*n,0) / data.length);
    }""", [start, end])


def check(browser):
    p = voice_page(browser, 5)
    uploads, errors = [], []
    p.on("pageerror", lambda error: errors.append(str(error)))

    def recognize(route):
        uploads.append(len(route.request.post_data_buffer))
        route.fulfill(json={"text": "Good morning"})

    p.route("**/api/speech", recognize)
    p.add_init_script("""
        navigator.mediaDevices.getUserMedia = async () => {
          const ctx = new AudioContext();
          await ctx.resume();
          const dest = ctx.createMediaStreamDestination();
          const osc = ctx.createOscillator(), gain = ctx.createGain();
          osc.connect(gain); gain.connect(dest);
          const now = ctx.currentTime;
          gain.gain.value = 0;
          // A prominent first syllable, half-second pause and a much softer
          // second syllable. The old gate stopped before the second one ended.
          for (const [t,v] of [[.12,.075],[.5,0],[1,.003],[1.85,0]])
            gain.gain.setValueAtTime(v,now+t);
          osc.start(); osc.stop(now + 1.85);
          window.track = dest.stream.getAudioTracks()[0];
          window.started = performance.now();
          return dest.stream;
        };
        const send = window.fetch;
        window.fetch = (...args) => {
          if (String(args[0]).endsWith('/api/speech')) {
            if (!window.uploadAt) window.firstClip = args[1].body.get('audio');
            window.uploadAt = performance.now();
          }
          return send(...args);
        };
    """)
    p.goto(BASE + "/story/en-1-story")
    p.locator(".story-avatar.rig-speaking").wait_for()
    p.get_by_text("Начать диалог", exact=True).click()
    p.get_by_text("Повторить за Оливером", exact=True).click()
    p.locator(".story-avatar.rig-point.rig-speaking").wait_for()
    p.get_by_label("Сказать вслух").click()
    expect(p.locator(".mic-stop")).to_be_visible()
    expect(p.locator(".rig-speaking")).to_have_count(0)
    p.wait_for_function("() => document.querySelector('.mic-level')?.style.transform !== 'scale(1)' && !!document.querySelector('.mic-level')")
    expect(p.locator('[role=status]').filter(has_text="Good morning")).to_be_visible()
    duration = p.evaluate("window.uploadAt - window.started")
    assert 2550 <= duration < 4400, duration
    # Inspect the actual encoded signal in the last 200 ms of the second
    # syllable. The mock transcript by itself cannot detect a cut-off clip.
    tail = tail_level(p, 1.6, 1.8)
    assert tail and tail > .0008, tail
    assert len(uploads) == 1 and uploads[0] > 600 and p.evaluate('track.readyState === "ended"')
    assert not errors, errors
    print("PASS interrupt TTS, soft signal, pause, auto-stop, release, upload after", round(duration), "ms")

    # WebViews that reject bitrate options. Continue recording with the
    # platform defaults and detect a pause even with steady background noise.
    p.evaluate("""() => {
      const Native = window.MediaRecorder;
      window.MediaRecorder = class extends Native {
        constructor(source, options) {
          if (options) throw new DOMException('bitrate', 'NotSupportedError');
          super(source);
        }
      };
      navigator.mediaDevices.getUserMedia = async () => {
        const ctx = new AudioContext();
        await ctx.resume();
        const dest = ctx.createMediaStreamDestination();
        const osc = ctx.createOscillator(), gain = ctx.createGain();
        osc.connect(gain); gain.connect(dest);
        const now = ctx.currentTime;
        gain.gain.setValueAtTime(.017,now);
        gain.gain.setValueAtTime(.058,now+.20);
        gain.gain.setValueAtTime(.017,now+.85);
        osc.start(); osc.stop(now + 4);
        window.track = dest.stream.getAudioTracks()[0];
        window.started = performance.now();
        return dest.stream;
      };
      window.uploadAt = 0;
    }""")
    p.get_by_label("Сказать вслух").click()
    p.wait_for_function("() => window.uploadAt > 0", timeout=3750)
    expect(p.locator("[role=status]").filter(has_text="Good morning")).to_be_visible()
    duration = p.evaluate("window.uploadAt - window.started")
    assert 1600 < duration < 3450, duration
    assert len(uploads) == 2 and uploads[1] > 600 and p.evaluate('track.readyState === "ended"')
    assert not errors, errors
    print("PASS background hum and recorder fallback, upload after", round(duration), "ms")

    p.goto(BASE + "/settings")
    p.get_by_text("Проверить микрофон", exact=True).click()
    expect(p.get_by_label("Уровень микрофона")).to_be_visible()
    sample = p.locator(".mic-test audio")
    expect(sample).to_be_visible()
    assert sample.evaluate("el => el.src.startsWith('blob:')")
    assert p.evaluate("track.readyState==='ended'")
    sample.evaluate("el => el.play()")
    p.get_by_text("Удалить запись", exact=True).click()
    expect(sample).to_have_count(0)
    p.get_by_text("Проверить микрофон", exact=True).click()
    expect(p.get_by_label("Уровень микрофона")).to_be_visible()
    p.evaluate("window.dispatchEvent(new Event('pagehide'))")
    assert p.evaluate("track.readyState==='ended'")
    expect(sample).to_have_count(0)
    assert len(uploads) == 2 and not errors
    print("PASS private microphone check, local playback, discard, pagehide and zero extra uploads")
    p.close()


def check_call_pause(browser):
    """Measure just the end-of-speech to request gap, excluding backend and TTS."""
    p = voice_page(browser, 3)
    p.add_init_script("""
        navigator.mediaDevices.getUserMedia = async () => {
          const ctx = new AudioContext();
          await ctx.resume();
          const dest = ctx.createMediaStreamDestination();
          const osc = ctx.createOscillator(), gain = ctx.createGain();
          osc.connect(gain); gain.connect(dest);
          const now = ctx.currentTime;
          gain.gain.value = 0;
          for (const [t,v] of [[.12,.07],[.56,.014],[.76,.05],[1.1,.07],[1.5,.008],[1.7,0]])
            gain.gain.setValueAtTime(v,now+t);
          osc.start(); osc.stop(now + 1.7);
          window.track = dest.stream.getAudioTracks()[0];
          window.endOfSound = performance.now() + 1700;
          return dest.stream;
        };
        const send = window.fetch;
        window.uploads = 0;
        window.fetch = (...args) => {
          if (String(args[0]).endsWith('/api/speech')) {
            const form = args[1].body;
            window.uploads++;
            window.pauseMs = performance.now() - endOfSound;
            window.firstClip = form.get('audio');
            window.mode = form.get('mode');
            return Promise.resolve(Response.json({text:'Good morning',turn:{
              reply:'Good morning!',call_limit:180,call_seconds:12,source:'demo'
            }}));
          }
          return send(...args);
        };
    """)
    p.goto(BASE + "/call?scene=practice-gate")
    p.locator(".rig-speaking").wait_for()
    p.get_by_label("Сказать вслух").click()
    p.wait_for_function("() => window.uploads > 0")
    pause = p.evaluate("window.pauseMs")
    assert 300 < pause < 1000, pause  # leave headroom for scheduling on a shared runner
    assert p.evaluate("uploads===1 && mode==='call' && track.readyState==='ended'")
    tail = tail_level(p, 1.55, 1.65)
    assert tail and tail > .001, tail
    print("PASS fluent call, soft ending retained, upload after", round(pause), "ms of silence")
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"),
                                     args=["--autoplay-policy=no-user-gesture-required"])
        check(browser)
        check_call_pause(browser)
        browser.close()
