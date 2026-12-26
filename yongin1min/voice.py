"""Typecast 목소리 내레이션 (선택). TYPECAST_API_KEY·TYPECAST_VOICE_ID가 있으면 표지·사실·마무리를 한 줄씩 읽고,
장면 길이를 목소리 길이에 맞춘다. 키가 없거나 API가 실패하면 None → 기존처럼 배경음악만.

근거: 첫 화면 건너뛰기 98%·평균 시청 1초(12/9 인사이트). 글자만 있는 화면은 공지문처럼 보여 넘기므로
첫 1초에 말로 대상·이득을 들려 준다."""
import base64
import logging
import os
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg
import requests

log = logging.getLogger(__name__)
URL = "https://api.typecast.ai/v1/text-to-speech/with-timestamps"
MIN_COVER, MIN_FACT, MIN_END = 1.8, 2.0, 4.0   # 끝 장 4초: 댓글 질문을 읽을 시간
EMOJI = re.compile("[\U0001F000-\U0001FFFF☀-➿️‍]")


def speakable(t: str) -> str:
    """화면 글자를 읽기 좋은 말로 (뜻은 그대로, 기호만 바꿈)"""
    t = EMOJI.sub("", t)
    t = re.sub(r"['\"‘’“”*]", "", t)   # 화면 강조 표시('…')는 읽지 않음
    t = re.sub(r"(\d{1,2})/(\d{1,2})", r"\1월 \2일", t)
    t = t.replace("㎡", "제곱미터").replace("%", "퍼센트").replace("~", " 에서 ").replace("→", "에서 ").replace("㎞", "킬로미터").replace("km", "킬로미터")
    t = re.sub(r"[()\[\]「」『』]", " ", t).replace("·", ", ").replace("/", ", ")
    return re.sub(r"\s+", " ", t).strip(" ,")


def lines(post) -> list[str]:
    head = ". ".join(l.strip() for l in post.headline if l.strip())
    # 사실은 화면 값의 첫 마디만 읽음(쉼표·괄호 뒤 보충은 화면으로). 전체 12~16초 목표
    # ", "·괄호·" - "에서 자름 (5,000처럼 숫자 속 쉼표는 자르지 않음), 강조 따옴표는 먼저 제거
    first = lambda v: re.split(r",\s|\(|\s-\s", re.sub(r"['\"‘’“”]", "", v))[0].strip()
    # 이름표는 짧을 때만 같이 읽음 (길면 화면 칩으로 충분, 12/13 연금저축 릴스 22초 → 목표 12~18초)
    say = lambda f: f"{f.label}, {first(f.value)}" if f.label and f.label not in f.value and len(f.label + first(f.value)) <= 20 else first(f.value)
    facts = [say(f) for f in post.facts[:3]]   # 4번째부터는 화면 표로만 (12/26 사실 4개 글이 24초 → 끝까지 보기 떨어짐)
    head = post.bait.strip() or head   # 띠 질문만 읽음: 제목은 화면에 크게 있음 (띠+제목을 다 읽으면 표지가 5.5초 → 12/26 줄임)
    return [speakable(x) for x in [head, *facts]]


def _dur(path: Path) -> float:
    err = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", str(path)], capture_output=True, text=True, errors="ignore").stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def _tts(key, voice, text, out: Path):
    body = {"voice_id": voice, "text": text, "model": os.getenv("TYPECAST_MODEL", "ssfm-v31"), "language": "kor",
            "prompt": {"emotion_type": "preset", "emotion_preset": os.getenv("TYPECAST_EMOTION", "toneup"),
                       "emotion_intensity": float(os.getenv("TYPECAST_INTENSITY", "1.2"))},
            "output": {"audio_pitch": 0, "audio_tempo": float(os.getenv("TYPECAST_TEMPO", "1.35")), "audio_format": "mp3"}}
    r = requests.post(URL, params={"granularity": "word"}, headers={"X-API-KEY": key}, json=body, timeout=120)
    if r.status_code >= 400:
        raise RuntimeError(f"Typecast {r.status_code}: {r.text[:200]}")
    out.write_bytes(base64.b64decode(r.json()["audio"]))


EDGE_VOICE = os.getenv("EDGE_VOICE", "ko-KR-InJoonNeural")


def _edge(text, out: Path):
    """Typecast가 막히면(12/22~ 403) Microsoft 무료 신경망 음성으로 대신 읽음. 단어별 (시작초, 끝초, 단어) 반환 → 말자막"""
    import asyncio
    import edge_tts

    async def run():
        words = []
        with open(out, "wb") as f:
            async for c in edge_tts.Communicate(text, EDGE_VOICE, rate=os.getenv("EDGE_RATE", "+70%"), boundary="WordBoundary").stream():
                if c["type"] == "audio":
                    f.write(c["data"])
                elif c["type"] == "WordBoundary":
                    words.append((c["offset"] / 1e7, (c["offset"] + c["duration"]) / 1e7, c["text"]))
        return words
    return asyncio.run(run())


def timeline(n_facts: int, durs=None, end=None) -> dict:
    """장면 시작 시각. durs(목소리 길이)가 있으면 장면이 목소리보다 짧지 않게 늘림"""
    d = (durs or [0.0] * (n_facts + 1)) + [0.0]   # 마무리 장면은 목소리 없이 음악만
    t3 = max(MIN_COVER, d[0] + 0.35)
    fs, t = [], t3
    for i in range(n_facts):
        fs.append(round(t, 2))
        t += max(MIN_FACT, d[i + 1] + 0.35)
    t4 = round(t, 2)
    return {"t3": round(t3, 2), "fs": fs, "t4": t4, "dur": round(t4 + max(end or MIN_END, d[-1] + 0.9), 2)}


def narrate(post, out: Path, end=None):
    """(timeline, 내레이션 wav) 또는 (기본 timeline, None)"""
    if not os.getenv("NARRATION"):   # 12/26 사용자: "음성 넣지 마, AI스러워" → 기본은 목소리 없이 음악만 (NARRATION=1이면 다시 켬)
        return timeline(len(post.facts), end=end), None
    key, voice = os.getenv("TYPECAST_API_KEY"), os.getenv("TYPECAST_VOICE_ID")
    say = (lambda text, f: _tts(key, voice, text, f)) if key and voice else _edge
    try:
        segs, words = [], {}
        for i, text in enumerate(lines(post)):
            f = out / f"voice_{i}.mp3"
            try:
                words[i] = say(text, f) or []
            except Exception as e:   # 한 목소리로 통일: 첫 실패부터 끝까지 edge로, 이미 만든 줄도 다시
                if say is _edge:
                    raise
                log.warning("Typecast 실패 → edge-tts로 전환: %s", e)
                say = _edge
                for j, tx in enumerate(lines(post)[:i + 1]):
                    words[j] = _edge(tx, out / f"voice_{j}.mp3")
            segs.append(f)
        # edge 음성 뒤 빈 소리는 장면 길이에서 뺌(마지막 단어 끝 기준), 말 안 한 사실 칸은 0 → 최소 길이
        durs = [words[i][-1][1] + 0.1 if words.get(i) else _dur(f) for i, f in enumerate(segs)]
        durs += [0.0] * (len(post.facts) + 1 - len(durs))
        tl = timeline(len(post.facts), durs, end)
        starts = ([0.05] + [a + 0.15 for a in tl["fs"]])[:len(segs)]
        tl["words"] = [[round(s + a, 2), round(s + b, 2), w] for i, s in enumerate(starts) for a, b, w in words.get(i, [])]
        ff = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error"]
        for f in segs:
            ff += ["-i", str(f)]
        mix = "".join(f"[{i}:a]adelay={int(s * 1000)}:all=1[v{i}];" for i, s in enumerate(starts))
        mix += "".join(f"[v{i}]" for i in range(len(segs))) + f"amix=inputs={len(segs)}:normalize=0,apad=whole_dur={tl['dur']}[a]"
        wav = out / "voice.wav"
        subprocess.run(ff + ["-filter_complex", mix, "-map", "[a]", "-ar", "48000", "-t", str(tl["dur"]), str(wav)], check=True)
        (out / "narration.txt").write_text("\n".join(lines(post)), "utf8")
        log.info("내레이션 %d줄, %.1f초", len(segs), tl["dur"])
        return tl, wav
    except Exception as e:   # 목소리가 없어도 게시는 계속
        log.warning("내레이션 실패, 배경음악만 사용: %s", e)
        return timeline(len(post.facts), end=end), None
