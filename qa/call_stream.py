"""Loopback Chrome. Supply only the first part of an MP3 and withhold the rest."""
from shutil import which
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect
from voice import BASE


def run(browser):
    p = browser.new_page(viewport={"width":375,"height":812})
    p.set_default_timeout(10000)
    p.route("https://*/**", lambda r:r.abort())
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    token = p.request.post(BASE+"/api/auth/demo",data={"device_id":uuid4().hex}).json()["token"]
    data = dict(language="en",mascot="parrot",daily_goal=10,timezone="UTC",consent_voice=True,
                age_band="teen",consent_terms=True)
    assert p.request.post(BASE+"/api/onboarding",data=data,headers={"Authorization":"Bearer "+token}).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}")')
    p.add_init_script("""
        localStorage.setItem("yappo_speaker","male");
        const get=window.fetch.bind(window);
        window.testStream={};
        const stream=testStream;
        window.fetch=async (url,options)=>{
          if(!url.startsWith("/api/tts")) return get(url,options);
          stream.method=options.method;
          stream.voice=JSON.parse(options.body).voice;
          stream.url=url;
          const part=await get("/music/night-walk.mp3",{headers:{Range:"bytes=0-65535"}});
          const bytes=new Uint8Array(await part.arrayBuffer()).slice(0,65536);
          return new Response(new ReadableStream({
            start(controller) {
              controller.enqueue(bytes);
              // Leave it open. A consumer awaiting the whole file cannot play it.
              stream.enqueued=performance.now();
            },
            cancel() { stream.cancelled=true; }
          }),{headers:{"Content-Type":"audio/mpeg"}});
        };
        Object.defineProperty(window,"speechSynthesis",{value:{getVoices:()=>[],cancel(){}}});
    """)
    p.goto(BASE+"/call?scene=practice-gate")
    assert p.evaluate("MediaSource.isTypeSupported('audio/mpeg')")
    expect(p.locator(".rig-speaking")).to_be_visible(timeout=9000)
    assert p.evaluate("testStream.url==='/api/tts?stream=1' && testStream.method==='POST' && testStream.voice==='male' && !testStream.cancelled")
    p.get_by_text("Остановить голос",exact=False).click()
    p.wait_for_function("testStream.cancelled")
    expect(p.locator(".rig-speaking")).to_have_count(0)
    # For Web Speech-capable browsers, provisional text stays on device.
    p.evaluate("""() => {
      Object.defineProperty(window,"SpeechRecognition",{value:class {
        start(){
          this.onstart();
          this.onresult({results:[Object.assign([{transcript:"Where is a draft"}],{isFinal:false})]});
        }
        stop(){this.onend?.();}
        abort(){}
      }});
    }""")
    submitted = []
    p.on("request", lambda r:submitted.append(r.method) if r.url.endswith("/api/call") else None)
    p.get_by_label("Сказать вслух").click()
    expect(p.get_by_text("Where is a draft",exact=True)).to_be_visible()
    p.get_by_label("Остановить запись").click()
    expect(p.locator(".call-meter [role=status]")).to_have_text("Не разобрал. Скажи ещё раз.")
    assert not submitted
    assert not errors,errors
    print("PASS progressive MP3 before EOF, private POST, cancellation and unsent interim transcript",flush=True)
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"),
                                     args=["--autoplay-policy=no-user-gesture-required"])
        run(browser)
        browser.close()
