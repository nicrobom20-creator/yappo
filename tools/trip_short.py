"""Render a 12 s vertical quiz locally, using Yappo's fonts, score and 3D footage.
Run from repo root after installing frontend dependencies. Needs ffmpeg and Playwright.
"""
from pathlib import Path
from base64 import b64encode
from shutil import which
from subprocess import run
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright


WEB = Path("frontend")
ART = WEB / "public"
FONT = WEB / "node_modules/@fontsource-variable"


def url(path):
    kind = "font/woff2" if path.suffix==".woff2" else "image/webp"
    return f"data:{kind};base64," + b64encode(path.read_bytes()).decode()


def panel(page, index, dst):
    css = ""
    for family in ("onest","unbounded"):
        for subset,code in (("latin","U+0000-00FF"),("cyrillic","U+0400-052F,U+2010-205F")):
            src = url(FONT/family/"files"/f"{family}-{subset}-wght-normal.woff2")
            css += f"@font-face{{font-family:{family};src:url({src});font-weight:100 900;unicode-range:{code}}}"
    content = (
        ("В автобусе", "Как спросить,<br>где выйти?", "Where should I get <i>___</i>?",
         "<div class='pair'><b>A &nbsp; on</b><b>B &nbsp; off</b></div>"),
        ("Правильный ответ · B", "Where should<br>I get <i>off</i>?", "Где мне выйти?",
         "<p><i>Get off</i> — выйти из автобуса.<br><i>Get on</i> — сесть в него.</p>"),
        ("Английский в Telegram", "Первый день<br>в Лондоне", "Сыграем ещё?",
         "<p>Аэропорт, автобус и отель.<br>Пройди три сцены с Яппо.</p>"),
    )[index]
    pose = ["idle","celebrate","point"][index]
    mascot = url(ART/"mascots"/f"parrot-{pose}.webp")
    page.set_content("""<!doctype html><meta charset="utf-8"><style>""" +css+ """
    *{box-sizing:border-box}body{margin:0;color:white;font:550 32px onest;text-align:center}
    header{height:380px;background:radial-gradient(ellipse at 30% 0%,#2a416b,#0d193c 82%);padding:62px 20px 0}
    strong{font:800 40px unbounded;letter-spacing:-2px;color:#91f5c2}
    h1{font:760 66px/1.09 unbounded;margin:36px 0 0;letter-spacing:-3px}
    main{margin-top:396px;position:relative;height:504px;background:linear-gradient(180deg,#121f44,#080e26);
    padding:33px 28px 20px}
    img{position:absolute;width:187px;top:-162px;right:13px;filter:drop-shadow(0 10px 12px #03041460)}
    small{color:#ffdc91;letter-spacing:2px;text-transform:uppercase;font:750 22px onest}
    h2{font:720 48px/1.21 onest;margin:17px 0 30px;letter-spacing:-1px}
    .pair{display:flex;justify-content:center;gap:22px}
    b{border-radius:24px;width:232px;padding:21px 0;font:700 40px onest;background:#20335a;border:2px solid #8092b694}
    p{margin:0;line-height:1.45;color:#e3ebff}
    i{font-style:normal;color:#82f6c6}footer{position:absolute;bottom:100px;left:0;right:0;font:670 27px onest;color:#9eb4d8}
    </style>""" +f"""<header><strong>Yappo</strong><h1>{content[1]}</h1></header>
    <main><img src="{mascot}"><small>{content[0]}</small><h2>{content[2]}</h2>
    {content[3]}<footer>@YappoLang_Bot</footer></main>""")
    page.evaluate("document.fonts.ready")
    page.screenshot(path=str(dst),omit_background=True)


def render(stage):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        page = browser.new_page(viewport={"width":720,"height":1280})
        for i in range(3):
            panel(page,i,stage/f"{i}.png")
        browser.close()
    run(["ffmpeg","-v","error","-y","-stream_loop","2","-i",str(ART/"journey/london-trip.mp4"),
         "-framerate","1/4","-i",str(stage/"%d.png"),"-i",str(ART/"music/night-walk.mp3"),
         "-filter_complex","[0:v]scale=720:396,pad=720:1280:0:380:color=0x101c3f[bg];"
         "[bg][1:v]overlay=0:0,drawbox=x=0:y=774:w=720:h=5:c=0x71edbb:t=fill,"
         "fade=t=out:st=11.7:d=0.3[v];[2:a]atrim=0:12,afade=t=in:d=0.3,afade=t=out:st=10.6:d=1.4[a]",
         "-map","[v]","-map","[a]","-t","12","-threads","2","-codec:v","libx264","-preset","fast",
         "-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","112k","-movflags","+faststart",
         str(ART/"partners-art/london-quiz.mp4")],check=True)
    run(["ffmpeg","-v","error","-y","-ss","2","-i",str(ART/"partners-art/london-quiz.mp4"),
         "-vf","scale=360:640","-frames:v","1","-quality","91",
         str(ART/"partners-art/london-quiz.webp")],check=True)


if __name__=="__main__":
    with TemporaryDirectory() as folder:
        render(Path(folder))
