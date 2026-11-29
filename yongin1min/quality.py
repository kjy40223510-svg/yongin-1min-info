"""업로드 전 검수: 톤 규칙 + 원문에 없는 숫자(잘못된 정보) 차단"""
import re

BANNED = ["알아보겠습니다", "하시기 바랍니다", "지금 바로 확인", "필독", "!!", "놓치지 마세요"]
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")
FORMAL_END = re.compile(r"(?:함|됨|바람|의 건)\.?\s*$", re.M)


def nums(t):
    return {int(m.replace(",", "")) for m in re.findall(r"\d[\d,]*", t)}


def all_text(p):
    out = []

    def walk(v):
        if isinstance(v, str):
            out.append(v)
        elif isinstance(v, dict):
            walk(list(v.values()))
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk(p.model_dump(exclude={"skip_reason", "usefulness", "evidence"}))
    return "\n".join(out)


def _flat(t):
    return re.sub(r"\s+", "", t)


def fields(p):
    out = {"headline": " ".join(p.headline), "sub": p.sub, "hook": p.hook}
    for name in ("facts", "stats", "points"):
        for i, x in enumerate(getattr(p, name)):
            out[f"{name}.{i}"] = " ".join(x.model_dump().values())
    out.update({f"caption_body.{i}": x for i, x in enumerate(p.caption_body)})
    return out


def grounding(p, source_text):
    """모든 항목에 원문 그대로의 인용이 있고, 항목 속 숫자가 그 인용 안에 있어야 통과"""
    src, ev, err = _flat(source_text), {}, []
    for e in p.evidence:
        ev.setdefault(re.sub(r"^(headline|sub|hook)\.\d+$", r"\1", e.field), []).extend(e.quotes)
    for name, text in fields(p).items():
        qs = [q for q in ev.get(name, []) if len(_flat(q)) >= 2]   # '처인홀' 같은 짧은 장소명 허용
        if not qs:
            err.append(f"{name}: 원문 근거 없음")
            continue
        fake = [q for q in qs if _flat(q) not in src]
        if fake:
            err.append(f"{name}: 원문에 없는 인용 {fake[0][:40]!r}")
        miss = nums(text) - nums("\n".join(qs))
        if miss:
            err.append(f"{name}: 인용에 없는 숫자 {sorted(miss)} (그 숫자가 든 원문 줄을 quotes에 추가하거나 숫자를 빼세요)")
    for t in (p.badge, p.point_heading, p.closing):
        if nums(t):
            err.append("badge/point_heading/closing에는 숫자를 쓰지 않음")
    return err


def caption(p):
    tags = " ".join(t if t.startswith("#") else "#" + t for t in p.hashtags)
    return f"{p.hook}\n\n" + "\n".join(p.caption_body) + f"\n\n{p.closing}\n\n{tags}"


def check(p, source_text, source_label):
    """치명적 문제 목록 (비어 있으면 통과)"""
    err = []
    t = all_text(p)
    err += [f"금지 표현: {b}" for b in BANNED if b in t]
    if len(EMOJI.findall(t)) > 3:
        err.append("이모지 3개 초과")
    if FORMAL_END.search(t):
        err.append("공문서체 종결 사용")
    err += grounding(p, source_text)
    if len(p.headline) != 2 or any(len(h) > 15 for h in p.headline):
        err.append("헤드라인은 2줄, 줄당 15자 이내")
    if not p.highlight or not any(p.highlight in h for h in p.headline):
        err.append("highlight가 헤드라인 안에 없음")
    if not 3 <= len(p.facts) <= 4 or not 3 <= len(p.points) <= 4:
        err.append("facts/points는 3~4개여야 함")
    if len(p.stats) > 3 or not 3 <= len(p.caption_body) <= 5:
        err.append("stats 0~3개, caption_body 3~5줄이어야 함")
    if not 8 <= len(p.hashtags) <= 12:
        err.append("해시태그는 8~12개여야 함")
    if f"(출처: {source_label})" not in p.closing:
        err.append(f"마무리에 '(출처: {source_label})' 없음")
    if len(caption(p)) > 2200:
        err.append("캡션 2200자 초과")
    return err
