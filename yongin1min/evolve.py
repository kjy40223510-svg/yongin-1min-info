"""주제 진화(유전 알고리즘식): 주제 = 종, 릴스 조회수 = 적합도.
잘 나온 종은 가산점(선택), 꼴찌 종은 감점(도태), 표본이 적은 종은 시험 기회(돌연변이·탐색).
조회수는 data/species.json 에 {"title", "views"}로 쌓는다(PC 감시가 릴스 탭을 보고 추가)."""
import json
import random
import re
from pathlib import Path

FILE = Path(__file__).resolve().parents[1] / "data/species.json"
# 앞에서부터 먼저 맞는 종 하나 (제목 또는 표지 문구 기준)
SPECIES = [
    ("스타공연", r"가수|배우|콘서트|단독|리사이틀|팬미팅"),
    ("교통개발", r"고속도로|고속화|GTX|지하철|경전철|역 신설|신설역|개통|착공|반도체|클러스터|국가산단|플랫폼시티|노선"),
    ("집값", r"집값|실거래|매매|전세|월세|분양|청약|재건축|재개발|아파트"),
    ("육아가족", r"보육|어린이집|유치원|육아|출산|임신|난임|산모|아동|아이|누리과정"),
    ("돈", r"\d[\d,]*\s*(만\s*)?원|최저임금|연금|연말정산|세금|환급|보험료|지원금|수당|바우처|감면|할인|무료"),
    ("나들이", r"공연|뮤지컬|축제|전시|눈썰매|스키|캠핑|맛집|카페|나들이|크리스마스"),
]
PRIOR_N = 2       # 새 종은 평균 조회수를 가진 가상 표본 2개로 시작 → 처음엔 중간 점수로 시험 기회
MAX_BONUS = 12


def species(text: str) -> str:
    return next((name for name, p in SPECIES if re.search(p, text or "")), "생활")


# 표지 노란 띠(bait) 유형도 종처럼 경쟁 (12/26)
BAITS = [
    ("대상호명", r"사는|분들|키우면|사장님|\d0대|보세요|엄마|아빠|직장인", "처인구 사는데 이거 몰라요?"),
    ("손해", r"놓치|손해|모르면|안 했|아직|늦기", "아직 신청 안 했어요?"),
    # 01/02 사용자가 준 '조회수 제목 무기 5개'(toonttogi): 비밀·권위·숫자 추가. 반전은 '모르는'을 먹으므로 그 앞에 둠
    ("비밀", r"비밀|만 모르는|안 알려|나만 빼고", "용인 사람만 모르는 0원 혜택"),
    ("권위", r"용인시가|시청이|공식|직접 밝힌|발표", "용인시가 직접 밝힌 1월 변경 3가지"),
    ("반전", r"다들|아무도|몰랐|모르는|진짜|사실", "다들 모르는 용인 혜택"),
    ("저장명령", r"무조건 저장|저장 필수|저장하세요|라면 저장", "용인 운전자라면 무조건 저장"),   # 12/28 벤치마킹(yongin_holic)
    ("숫자", r"\d+ ?(원|만|억|%|분|배|가지|곳)", "0원으로 한 달 빌리는 용인 ○○"),
    ("질문", r"\?", "난임 지원금 남았나요?"),
]


def bait_type(text: str) -> str:
    return next((name for name, p, _ in BAITS if re.search(p, text or "")), "기타")


def fitness(rows=None, kind=None) -> dict:
    """종별 적합도 = 최근 8개 조회수 평균을 전체 평균 쪽으로 당긴 값 (표본 적으면 평균 근처)"""
    rows = json.loads(FILE.read_text("utf8")) if rows is None and FILE.exists() else rows or []
    if kind:   # bait 유형별: bait를 기록한 글만
        rows = [r for r in rows if r.get("bait")]
    if not rows:
        return {}
    mean = sum(r["views"] for r in rows) / len(rows)
    by = {}
    for r in rows:
        by.setdefault(bait_type(r["bait"]) if kind else species(r["title"]), []).append(r["views"])
    return {s: (sum(v[-8:]) + mean * PRIOR_N) / (len(v[-8:]) + PRIOR_N) for s, v in by.items()} | {"_mean": mean}


def bonus(title: str, fit=None) -> float:
    """평균보다 잘 나온 종은 +, 못 나온 종은 - (±12). 기록 없는 종은 0 = 탐색 기회."""
    return species_bonus(species(title), fitness() if fit is None else fit)


def species_bonus(s: str, fit: dict) -> float:
    mean = fit.get("_mean")
    if not mean or s not in fit:
        return 0
    return max(-MAX_BONUS, min(MAX_BONUS, (fit[s] - mean) / mean * MAX_BONUS))


def bait_hint(rng=random) -> str:
    """copywriter 프롬프트에 붙일 한 줄: 1/3은 덜 써 본 유형(탐색), 나머지는 적합도 1등 유형(선택)"""
    fit = fitness(kind="bait")
    tried = {k: v for k, v in fit.items() if k != "_mean"}
    names = [b[0] for b in BAITS]
    untried = [b for b in names if b not in tried]
    pick = (rng.choice(untried or names) if rng.random() < (1 / 2 if untried else 1 / 3) or not tried   # 새 무기는 절반 확률로 먼저 시험
            else max(tried, key=tried.get))
    if pick not in names:   # '기타'가 1등이면 탐색으로
        pick = rng.choice(names)
    ex = next(e for n, _, e in BAITS if n == pick)
    return (f"\n\n이번 노란 띠(bait)는 '{pick}'형으로 쓰세요(조회수 실험). 예: \"{ex}\" — 원문에 맞게 새로 쓰고 사실만."
            f" 주의: {RULES.get(pick, RULES['공통'])}")


# 같은 출처의 주의 문구: 무기는 표현에만, 사실은 그대로
RULES = {"숫자": "숫자는 원문에 있는 것만, 작은 숫자(0원·3가지)로 시작해 큰 결과를 보여 주기",
         "반전": "뒤집는 건 표현만, 사실은 그대로",
         "손해": "겁만 주지 말고 해결책(신청 방법·마감일)을 같이",
         "비밀": "띠에서 감춘 답은 본문에서 반드시 밝히기",
         "권위": "근거는 공식 출처(용인시·정부 발표)로만, 가짜 경험담 금지",
         "공통": "과장·없는 숫자 금지"}


if __name__ == "__main__":   # 종별 순위 보기: python -m yongin1min.evolve
    f = fitness()
    for s, v in sorted(((k, v) for k, v in f.items() if k != "_mean"), key=lambda x: -x[1]):
        print(f"{s:6} 적합도 {v:6.1f}  가산점 {species_bonus(s, f):+.1f}")
    f = fitness(kind="bait")
    for s, v in sorted(((k, v) for k, v in f.items() if k != "_mean"), key=lambda x: -x[1]):
        print(f"띠 {s:6} 적합도 {v:6.1f}")
