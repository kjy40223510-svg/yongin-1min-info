"""주민 관점의 유용도 점수와 테마 자동 매칭"""
import re
from datetime import date, datetime, timedelta

from . import evolve, performer
from .history import similar

DROP = re.compile(r"공시송달|입찰|용역|식단표|당첨자|표창|감사패|회의록|임원|사칭|반송|과태료|낙찰|수의계약|간담회|유공자|"
                  r"이상일|우수 자치단체|업무협약|평가회|통장회의|주민등록증 발급|직권말소|지형도면|도로명주소 고시|기간제|강사|"
                  r"결과 공고|휴면회원|선정 결과|수행단체|의견 ?청취|열람|도로지정|공사완료|수용재결|실시계획|사용허가|신조|도시계획시설|제공기관|자율안전점검|합동점검|훈련|수료|사례집|"
                  r"소하천|노선 지정|농어촌도로|공법|제안서|일시 ?중단|서버 점검|시설물 지정|도로명 부여|지적기준점|구제역|고장|대관|정비종합계획|행정 서비스 구축|고향사랑")
ESTATE = re.compile(r"청약|분양|특별공급|행복주택|입주자|임대주택|GTX|플랫폼시티|반도체|클러스터|지구단위|도시개발|재건축|재개발|역세권")
BENEFIT = re.compile(r"지원|무료|모집|신청|접종|축제|공연|행사|교육|강좌|체험|일자리|바우처|할인|혜택|상담|보건|문화|캠페인")
WEIGHTS = [(r"무료|지원금|할인|환급|바우처|감면", 5), (r"지원|접종", 3), (r"신청|모집|접수", 2),
           (r"버스|노선|도로 개통|교통|주차|철도|지하철|경전철|GTX|복선", 4), (r"분양|청약|GTX|플랫폼시티", 4), (r"축제|공연|행사|체험|문화", 2),
           (r"변경|인상|중단|통제|폐쇄|단수|수수료|요금|세금|납부|마감", 4), (r"안내", 1), (r"어린이|청소년|학부모|아동|소상공인", 2)]
SENIOR = re.compile(r"노인|어르신|65세|60세|기초연금|경로당|요양|치매|장기요양")
YOUNG = [(r"청약|분양|행복주택|입주자|임대주택|GTX|플랫폼시티", 14), (r"청년|신혼|육아|출산|돌봄|어린이집|유치원|아이|가족", 5),
         (r"축제|공연|전시|콘서트|뮤지컬|마켓|플리마켓|야간|크리스마스|빛축제|체험|카페|맛집|시장|먹거리|핫플", 5),
         (r"스키|눈썰매|캠핑|반려|러닝|클래스|원데이", 4), (r"버스|지하철|경전철|도로 개통|광역", 5)]
# 12/22 사용자: "책 읽고 완주하면 기념품 이런 거 올리지 마, 돈 되고 어그로 끌릴 걸로". 참여형 행사는 돈 얘기가 없으면 크게 감점
EVENT = re.compile(r"독서|마라톤|대회|백일장|공모전|강연|강좌|특강|교육생|체험|캠페인|기념품|완주|발대식|봉사|동아리|서포터즈|챌린지|전시회")
MONEY = re.compile(r"\d[\d,]*\s*(만\s*)?원|요금|인상|인하|환급|세금|세액|과태료|보험료|지원금|수당|바우처|할인|감면|무료|분양가|전세|매매|집값|실거래|연금|월급|최저임금")
# 12/25 사용자: "주제도 좀 좋은 걸로". 용인 사람이 단톡방에 퍼 나르는 건 집값·교통 호재 → 큰 가산점, 행정 공고 말투는 감점
BIG = re.compile(r"고속도로|고속화도로|민투심|착공|개통|반도체|클러스터|국가산단|GTX|지하철|신설역|역 신설|플랫폼시티|분양가|집값|재건축|재개발")
DULL = re.compile(r"지적재조사|마을기업|세입|세출|추가경정|경력자 취업|개발부담금|위반건축물|에너지위원회|자전거·보행자|명세서|공시송달|산업동향|카드뉴스|북서울|생활대책|실증화|장비 사용료")
# 12/28 인사이트: 100회 넘은 글은 용인 사람 대부분이 해당(마을버스 요금 116·심리상담 바우처 152·임신지원금 확대 112·연금저축 114),
# 5~27회 글은 대상이 좁음(1인 소상공인 5·난임부부 27·학교 밖 청소년 11·가족뮤지컬 8). 대상 폭이 조회수를 가름
# 12/30: 출퇴근 버스(P6900) 47로 최근 2위 → 버스·노선·출퇴근도 넓은 대상
NARROW = re.compile(r"난임|학교 ?밖|1인 소상공인|소상공인|장애|한부모|다문화|보훈|농업인|어업인|북한이탈|저소득|기초생활|차상위|수급자|예술인|청소년 자립")
WIDE = re.compile(r"버스|노선|출퇴근|요금|인상|인하|모든|전 ?시민|누구나|전국민|세액공제|연말정산|환급|교통비|K-패스|집값|아파트|고속도로|지하철|개통")
MIN_SCORE = 5   # 제목에서 실익 신호가 약한 소식은 제외
OUTSIDE = re.compile(r"성남|시흥|수원|고덕|평택|화성|안양")


def theme_for(n) -> str:
    if n.theme:
        return n.theme
    if ESTATE.search(n.title):
        return "estate"
    return "benefit" if BENEFIT.search(n.title) else "magazine"


def remind(n, history):
    """유명 가수 공연은 한 번 올렸어도, 7일 넘게 지났고 공연이 7일 안이면 한 번 더 (12/22: 이은미 12/4 게시 → 12/25 공연)"""
    if n.adapter != "culture" or not n.start or not 0 <= (n.start - date.today()).days <= 7:
        return False
    rows = [r for r in history.rows if r["uid"] == n.uid and r["status"] == "posted"]
    week = (datetime.now() - timedelta(days=7)).isoformat()
    return len(rows) == 1 and rows[0]["at"] < week and bool(performer.find(n))


def rank(notices, history, theme=None, max_age=12):
    picked = []
    # 연속 감점은 최근 20시간 안에 올린 글만 기준 (못 올린 날 같은 감점이 계속 남아 후보가 바닥나는 것 방지)
    since = (datetime.now() - timedelta(hours=20)).isoformat()
    recent_all = [r["uid"] for r in history.rows if r["status"] == "posted" and r["at"] >= since]
    recent = recent_all[-2:]
    fit = evolve.fitness()   # 주제 진화: 조회수 잘 나온 종 가산, 꼴찌 종 감점 (data/species.json)
    last = next((r.get("theme") for r in reversed(history.rows) if r["status"] == "uploading"), None)
    for n in notices:
        age = (date.today() - n.posted).days
        if not 0 <= age <= max_age or DROP.search(n.title) or OUTSIDE.search(n.title) or (history.seen(n) and not remind(n, history)):
            continue
        n.theme = theme_for(n)
        if theme and n.theme != theme:
            continue
        n.score = sum(w for p, w in WEIGHTS if re.search(p, n.title)) * 2 + max(0, 6 - age)
        n.score += sum(w for p, w in YOUNG if re.search(p, n.title))
        n.score -= 14 if SENIOR.search(n.title) else 0
        if DULL.search(n.title):
            continue
        n.score += 14 if BIG.search(n.title) else 0
        n.score += (8 if WIDE.search(n.title) else 0) - (12 if NARROW.search(n.title) else 0)
        n.score -= 8 if n.adapter == "gosi" and not (BIG.search(n.title) or MONEY.search(n.title)) else 0   # 고시 제목은 행정 말투라 조회수가 안 나옴
        money = bool(MONEY.search(n.title))
        n.score += 6 if money else 0
        if EVENT.search(n.title) and not money:
            continue   # 돈 얘기 없는 참여형 행사는 후보에서 뺌
        star = n.adapter == "culture" and performer.find(n)
        if star:   # 12/22 사용자: 유명 가수 공연은 꼭 올려 줘 → 위키백과에 문서 있는 가수·배우면 최우선
            n.performer = f"{star['role']} {star['name']}"
            n.score += 40
        elif n.adapter == "culture":   # 공연은 많으니 최근에 올렸으면 뒤로, 인기 장르는 앞으로
            n.score += (4 if re.search(r"뮤지컬|연극|콘서트|발레|호두까기|만원|크리스마스|매직|마술|전시", n.title) else 0)
            n.score -= 6 if recent[-1:] and recent[-1].startswith(("culture:", "roundup:")) else 0
            n.score -= 12   # 조회수: 단일 공연 24~57 vs 돈·혜택 91~152 (benchmark/instagram/views.md)
        if n.uid.startswith("roundup:"):
            n.score += 12
        if n.adapter == "tour":
            n.score += 6
            n.score -= 8 if recent[-1:] and recent[-1].startswith("tour:") else 0
        if n.adapter == "money":   # 전국 돈 정보는 20시간에 2개까지
            if sum(u.startswith("money:") for u in recent_all) >= 2:   # 12/22 사용자: 돈 되는 글 위주 → 하루 2개까지
                continue
            n.score += 12   # 12/14 조회수 상위(연금저축 114, 연말정산 91)라 8 → 12
        if n.adapter == "apt":   # 실거래 글은 40시간에 1개 (구·매매/전세를 돌아가며)
            since40 = (datetime.now() - timedelta(hours=40)).isoformat()
            if any(r["uid"].startswith("apt:") for r in history.rows if r["status"] == "posted" and r["at"] >= since40):
                continue
            n.score += 10 - (12 if n.uid.startswith(("apt:week:", "apt:jump:")) else 0) + (9 if n.uid.startswith("apt:compare:") else 0)   # 12/28 구 비교 가산. 12/21 조회수: 단지별 19·19 vs 구 전체 63·108 → 가산점을 감점으로
        if n.adapter == "gov24":   # 용인·경기 혜택은 하루 1개
            if any(u.startswith("gov24:") for u in recent_all):
                continue
            n.score += 7 + (5 if re.search(r"청년|신혼|출산|임신|육아|아동|안전보험|교통|주거|월세|전세", n.title) else 0)
        n.score += round(evolve.bonus(n.title, fit))   # 점수는 정수 (main --list 출력 형식)
        if last and n.theme == last:   # 같은 분야가 연달아 나오지 않게
            n.score -= 5
        # 맛집·나들이·공연은 늘 쓸 만한 글감이라 점수는 순서에만 반영하고 후보에서 빼지 않음
        if n.score >= MIN_SCORE or n.adapter in ("tour", "culture", "money", "apt", "gov24") or n.uid.startswith("roundup:"):
            picked.append(n)
    picked.sort(key=lambda x: (-x.score, -x.posted.toordinal()))
    out = []
    for n in picked:
        if not any(similar(n.title, o.title) for o in out):
            out.append(n)
    return out
