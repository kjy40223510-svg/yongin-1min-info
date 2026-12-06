"""카드 내용으로 20초 안팎 세로 릴스(1080x1920, 30fps, H.264, 무음 AAC)를 만듭니다."""
import subprocess
from pathlib import Path

import imageio_ffmpeg
from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import sync_playwright

from .config import HANDLE, ROOT
from .music import compose, pick_file

FPS = 30
NAMES = {'home': '집·청약', 'play': '놀거리', 'food': '먹거리', 'money': '혜택', 'move': '교통·개발', 'notice': '생활소식'}


def make_reel(post, notice, out: Path):
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True)
    html = env.get_template("reel.html").render(
        post=post, topic=post.topic, names=NAMES, source=notice.source, handle=HANDLE,
        css=(ROOT / "templates/themes.css").read_text("utf8"),
        font=(ROOT / "assets/fonts/PretendardVariable.woff2").as_uri())
    page_file = out / "reel.html"
    page_file.write_text(html, "utf8")
    mp4, cover = out / "reel.mp4", out / "reel_cover.jpg"
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1080, "height": 1920})
        page.goto(page_file.resolve().as_uri())
        page.evaluate("document.fonts.ready")
        page.evaluate("fit()")
        dur = page.evaluate("DUR")
        # 넘침 검사: 자막이 화면 밖(안전영역 밖)으로 나가면 실패
        for t in (2.5, 5.9, dur - 3.7, dur - 0.1):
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
               "-i", str(audio), "-map", "0:v", "-map", "1:a", "-shortest", "-af", f"afade=t=out:st={max(0, dur - 1.5):.2f}:d=1.5", "-ar", "48000", "-c:v", "libx264", "-preset", "medium",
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
