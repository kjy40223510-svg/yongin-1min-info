"""카드 내용으로 10~15초 세로 릴스(1080x1920, 30fps, H.264, 무음 AAC)를 만듭니다."""
import json
import subprocess
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

from .music import compose, pick_file
from .render import _issue, context, env
from .voice import narrate

FPS = 30


def make_reel(post, notice, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    # A/B (12/13~): 짝수 회차는 짧은 버전(사실 2개, 마무리 1.6초). 평균 시청 시간이 1~2초라 끝까지 보는 비율·반복 재생을 노림.
    # visual.json의 style에 +short로 남겨 인사이트와 비교
    short = _issue() % 2 == 0 and len(post.facts) > 2
    if short:
        post = post.model_copy(update={"facts": post.facts[:2]})
    tl, voice = narrate(post, out, end=1.6 if short else None)
    ctx = context(post, notice, out, tl)
    html = env().get_template("reel.html").render(**ctx)
    (out / "visual.json").write_text(json.dumps({"style": ("photo-v3" if ctx["bgs"] else "type-v3") + ("+voice" if voice else "") + ("+short" if short else ""),
                                                 "photos": [b["file"] for b in ctx["bgs"] if b["file"]], "credit": ctx["credit"]}, ensure_ascii=False), "utf8")
    page_file = out / "reel.html"
    page_file.write_text(html, "utf8")
    mp4, cover = out / "reel.mp4", out / "reel_cover.jpg"
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1080, "height": 1920})
        page.goto(page_file.resolve().as_uri())
        page.evaluate("document.fonts.ready")
        page.wait_for_load_state("load")
        page.evaluate("fit()")
        dur = page.evaluate("DUR")
        # 넘침 검사: 자막이 화면 밖(안전영역 밖)으로 나가면 실패
        for t in (1.0, *(a + 1.0 for a in tl["fs"]), tl["t4"] + 1.6, dur - 0.1):
            page.evaluate(f"setT({t})")
            bad = page.evaluate("""() => [...document.querySelectorAll('.st')].filter(s => +getComputedStyle(s).opacity > .5)
                .some(s => s.scrollHeight > s.clientHeight + 2 || s.scrollWidth > s.clientWidth + 2)""")
            if bad:
                raise RuntimeError(f"릴스 자막이 화면을 넘침 (t={t:.1f}s)")
        page.evaluate("setT(1.2)")
        page.screenshot(path=str(cover), type="jpeg", quality=92)
        seed = abs(hash(post.headline[0] + notice.uid)) % (1 << 30)
        audio = pick_file(seed) or compose(dur, post.topic, seed, out / "music.wav")[0]
        cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-",
               "-i", str(audio), *(["-i", str(voice)] if voice else []), "-map", "0:v", "-shortest",
               "-filter_complex", (f"[1:a]volume=0.22,afade=t=out:st={max(0, dur - 1.5):.2f}:d=1.5[m];[2:a]volume=1.6[v];[m][v]amix=inputs=2:duration=first:normalize=0[a]"
                                   if voice else f"[1:a]afade=t=out:st={max(0, dur - 1.5):.2f}:d=1.5[a]"), "-map", "[a]", "-ar", "48000", "-c:v", "libx264", "-preset", "medium",
               "-crf", "20", "-vf", "scale=out_range=tv,format=yuv420p", "-color_range", "tv", "-profile:v", "high", "-r", str(FPS), "-c:a", "aac", "-b:a", "128k",
               "-movflags", "+faststart", str(mp4)]
        ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(int(dur * FPS)):
            page.evaluate(f"setT({i / FPS})")
            ff.stdin.write(page.screenshot(type="jpeg", quality=90))
        ff.stdin.close()
        if ff.wait():
            raise RuntimeError("영상 인코딩 실패")
        b.close()
    return mp4, cover, dur
