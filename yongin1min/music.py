"""릴스 배경음악을 영상마다 새로 작곡합니다 (저작권 걱정 없는 자체 제작 로파이).
assets/music 폴더에 직접 고른 음원(mp3/wav)을 넣으면 그 중에서 골라 씁니다."""
import random
import wave
from pathlib import Path

import numpy as np

from .config import ROOT

SR = 44100
MOOD = {   # 주제별 템포·분위기
    "play": (98, 108, "bright"), "food": (92, 100, "bright"), "money": (90, 98, "bright"),
    "home": (80, 88, "calm"), "move": (86, 94, "calm"), "notice": (84, 92, "calm"),
}
PROGS = {"bright": [[0, 7, 9, 5], [5, 7, 4, 9], [0, 9, 5, 7]], "calm": [[9, 5, 0, 7], [2, 7, 0, 9], [5, 4, 9, 0]]}


def pick_file(seed):
    files = sorted(p for p in (ROOT / "assets/music").glob("*") if p.suffix.lower() in (".mp3", ".wav", ".m4a"))
    return random.Random(seed).choice(files) if files else None


def _chord(root, minor):
    return [root, root + (3 if minor else 4), root + 7, root + (10 if minor else 11)]


def _env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / d)


def _lowpass(x, cut):
    """한 극 저역통과 + 반복으로 부드럽게"""
    a = np.exp(-2 * np.pi * cut / SR)
    for _ in range(2):
        y = np.empty_like(x)
        acc = 0.0
        # 벡터화: 블록 단위 IIR 대신 간단 누적 (길이 1M 이하에서 충분히 빠름)
        for i in range(0, len(x), 4096):
            seg = x[i:i + 4096]
            out = np.empty_like(seg)
            for j, v in enumerate(seg):
                acc = (1 - a) * v + a * acc
                out[j] = acc
            y[i:i + 4096] = out
        x = y
    return x


def compose(seconds, topic, seed, path: Path):
    rnd = random.Random(seed)
    lo, hi, mood = MOOD.get(topic, MOOD["notice"])
    bpm = rnd.uniform(lo, hi)
    beat = 60 / bpm
    key = rnd.choice([0, 2, 3, 5, 7, 8, 10]) + 48          # C3 기준
    prog = rnd.choice(PROGS[mood])
    n = int((seconds + 1) * SR)
    L, R = np.zeros(n), np.zeros(n)
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)

    def put(sig, t, pan=0.0, gain=1.0):
        i = max(0, int(t * SR))
        if i >= n:
            return
        s = sig[: n - i] * gain
        L[i:i + len(s)] += s * (1 - pan) / 2 ** .5
        R[i:i + len(s)] += s * (1 + pan) / 2 ** .5

    bar, t, k = 4 * beat, 0.0, 0
    swing = rnd.uniform(0.04, 0.09) * beat
    while t < seconds:
        deg = prog[k % 4]
        minor = deg in (2, 4, 9)
        notes = _chord(key + deg, minor)
        # 전자피아노: 사인 + 배음, 음마다 살짝 늦게 (사람이 누르는 느낌)
        for m_i, m in enumerate(notes):
            for hit in (0, 2.5) if mood == "bright" else (0,):
                d = int(bar * SR * (0.6 if hit else 1.0))
                tt = np.arange(d) / SR
                f = hz(m + 12)
                tone = np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(4 * np.pi * f * tt) * np.exp(-tt * 3)
                tone *= _env(d, 0.01, 1.6) * (1 + 0.05 * np.sin(2 * np.pi * 4.5 * tt))
                put(tone, t + hit * beat + m_i * rnd.uniform(0.006, 0.018), pan=rnd.uniform(-.35, .35),
                    gain=0.09 * rnd.uniform(.8, 1.05))
        # 베이스
        for b, step in enumerate((0, 1.5, 2) if mood == "bright" else (0, 2)):
            d = int(beat * 1.4 * SR)
            tt = np.arange(d) / SR
            f = hz(key + deg - 12 + (7 if b == 2 else 0))
            put(np.sin(2 * np.pi * f * tt) * _env(d, 0.005, 0.5), t + step * beat, gain=0.22)
        # 드럼: 킥·스네어·하이햇, 박자와 세기를 조금씩 흔듦
        for s in range(8):
            when = t + s * beat / 2 + (swing if s % 2 else 0) + rnd.gauss(0, 0.004)
            if s in (0, 5) or (s == 3 and rnd.random() < .4):
                d = int(0.35 * SR)
                tt = np.arange(d) / SR
                put(np.sin(2 * np.pi * (48 + 90 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 9), when, gain=0.5 * rnd.uniform(.85, 1))
            if s in (2, 6):
                d = int(0.18 * SR)
                put(np.random.default_rng(rnd.randrange(1 << 30)).normal(0, 1, d) * np.exp(-np.arange(d) / SR * 22),
                    when, gain=0.10 * rnd.uniform(.8, 1))
            d = int(0.05 * SR)
            put(np.diff(np.random.default_rng(rnd.randrange(1 << 30)).normal(0, 1, d + 1)) * np.exp(-np.arange(d) / SR * 70),
                when, pan=0.3, gain=0.035 * rnd.uniform(.5, 1))
        t += bar
        k += 1
    mix = np.stack([L, R])
    mix = np.stack([_lowpass(c, rnd.uniform(3200, 4800)) for c in mix])
    hiss = np.random.default_rng(seed).normal(0, 1, mix.shape)
    mix += 0.0012 * np.stack([_lowpass(h, 2500) for h in hiss]) * np.abs(mix).max()   # 아주 옅은 테이프 질감
    fade = np.minimum(1, np.minimum(np.arange(n) / (0.8 * SR), (n - np.arange(n)) / (1.8 * SR)))
    mix *= fade
    mix = mix / (np.abs(mix).max() + 1e-9) * 0.5
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((mix.T * 32767).astype("<i2").tobytes())
    return path, round(bpm)
