"""업로드 전 검수: 톤 규칙 + 원문에 없는 숫자(잘못된 정보) 차단"""
import re

BANNED = ["알아보겠습니다", "대방출", "놓치면 후회", "하시기 바랍니다", "지금 바로 확인", "필독", "!!", "놓치지 마세요", "축사", "이상일", "시장은 ", "밝혔", "도모", "제공할 계획", "많은 관심", "매진 임박", "역대급", "핵심만 쏙", "꿀팁", "옆으로 넘겨", "총정리",
          # korean-humanizer S1 (AI 티): 번역체·이중피동·결산 피벗·hype 어휘·결말 공식
          "되어지", "보여지", "에 있어서", "결론적으로", "시사하는", "주목할 만", "다채로운", "자리매김", "발돋움",
          "향연", "획기적", "압도적", "아우르", "녹여낸", "담아낸", "할 때입니다", "지금이야말로", "의미를 가", "통해 ",
          # 12/13 사람 글처럼: 빈 공감·예고 멘트
          "🤔", "슬슬", "다가오면", "궁금하셨", "궁금하시죠", "알아볼까요", "정리해 봤", "정리해봤", "챙겨 보세요", "체크해 보세요"]
CONNECTIVE_COMMA = re.compile(r"(?:고|며|지만|면서|아서|어서|는데),")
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
    walk(p.model_dump(exclude={"skip_reason", "usefulness", "evidence", "hook_options", "hook_pick", "hook_reason"}))
    return "\n".join(out)


def _flat(t):
    return re.sub(r"\s+", "", t)


def fields(p):
    out = {"headline": " ".join(p.headline), "sub": p.sub, "hook": p.hook}
    for name in ("facts", "stats", "points"):
        for i, x in enumerate(getattr(p, name)):
            out[f"{name}.{i}"] = " ".join(v for k, v in x.model_dump().items() if k != "emoji")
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
    for name, t in (("lead", p.lead), ("fact_heading", p.fact_heading), ("point_heading", p.point_heading), ("closing", p.closing)):
        t = re.sub(r"\(출처:[^)]*\)", "", t)   # 필수 출처 표기('정부24 보조금24' 등) 속 숫자는 제외
        if nums(t):   # 어느 칸의 어떤 숫자인지 알려 줘야 재작성 때 고쳐짐 (막연한 반려로 3번 연속 실패한 적 있음)
            err.append(f"{name}에 숫자 {sorted(nums(t))}가 있어요: {t!r} → 숫자·나이·주수·횟수를 모두 빼고 말로 다시 쓰세요(lead/fact_heading/point_heading/closing은 숫자 금지)")
    return err


def caption(p):
    tags = " ".join(t if t.startswith("#") else "#" + t for t in p.hashtags)
    # 01/02 벤치마킹(zer0_act 98댓글): 첫 줄 [저장] 말머리 + 끝에 팔로우 이유(문구는 글마다 바꿔 비교)
    follow = FOLLOW[sum(map(ord, p.hook)) % len(FOLLOW)]
    return (f"[저장] {p.hook}\n" + (f"{p.lead}\n" if p.lead.strip() else "") + "\n" + "\n".join(p.caption_body)
            + f"\n\n{p.closing}\n\n{follow}\n\n{tags}")


FOLLOW = ("피드에서 다시 찾기 어려우니 팔로우해 두세요", "용인 사람만 챙길 소식, 팔로우하면 매일 받아요",
          "이런 거 또 놓치기 싫으면 팔로우", "다음 용인 소식도 팔로우로 먼저 받아 보세요")


def check(p, source_text, source_label):
    """치명적 문제 목록 (비어 있으면 통과)"""
    err = []
    t = all_text(p)
    err += [f"금지 표현: {b}" for b in BANNED if b in t]
    n_emo = len(EMOJI.findall(caption(p)))
    if n_emo > 5:   # 12/13: 줄마다 이모지 = 자동 생성 티 → 캡션 전체 5개 이하
        err.append(f"캡션 이모지 {n_emo}개: 5개 이하로 줄이고 줄 앞 이모지는 빼세요")
    if chr(0x20E3) in t:
        err.append("숫자 이모지 금지")
    if len(CONNECTIVE_COMMA.findall(t)) >= 2:
        err.append("연결어미 뒤 쉼표(~고, ~며, ~지만,)를 빼세요 (AI 티)")
    if p.highlight and len(re.sub(r"\s", "", p.highlight)) > 8:
        err.append("highlight는 공백 빼고 8자 이내 (썸네일 핵심어)")
    if FORMAL_END.search(t):
        err.append("공문서체 종결 사용")
    err += grounding(p, source_text)
    if len(p.headline) != 2 or any(len(h) > 15 for h in p.headline):
        err.append("헤드라인은 2줄, 줄당 15자 이내")
    if p.hook_options and (len(p.hook_options) != 3 or not 0 <= p.hook_pick < len(p.hook_options) or p.hook_options[p.hook_pick].lines != p.headline):
        err.append("hook_options는 3개, headline은 hook_pick 번 후보와 똑같아야 함")
    if p.bait and (len(p.bait) > 18 or nums(p.bait) - nums(source_text)):   # 01/02 숫자형 띠 허용: 원문 숫자만
        err.append("bait는 18자 이내, 숫자는 원문에 있는 것만")
    if not p.highlight or not any(p.highlight in h for h in p.headline):
        err.append("highlight가 헤드라인 안에 없음")
    if not 2 <= len(p.facts) <= 6 or not 1 <= len(p.points) <= 3:
        err.append("facts 2~6개, points 1~3개여야 함")
    if any(not x.emoji for x in p.facts + p.points) or not p.cover_emoji:
        err.append("facts/points/cover 이모지 누락")
    if len(p.stats) > 3 or not 2 <= len(p.caption_body) <= 5:
        err.append("stats 0~3개, caption_body 2~5줄이어야 함")
    if not 3 <= len(p.hashtags) <= 5:
        err.append("해시태그는 3~5개여야 함")
    if f"(출처: {source_label})" not in p.closing:
        err.append(f"마무리에 '(출처: {source_label})' 없음")
    if len(caption(p)) > 2200:
        err.append("캡션 2200자 초과")
    return err
