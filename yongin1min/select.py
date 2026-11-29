"""주민 관점의 유용도 점수와 테마 자동 매칭"""
import re
from datetime import date

from .history import similar

DROP = re.compile(r"공시송달|입찰|용역|식단표|당첨자|표창|감사패|회의록|임원|사칭|반송|과태료|낙찰|수의계약|간담회|유공자|"
                  r"이상일|우수 자치단체|업무협약|평가회|통장회의|주민등록증 발급|직권말소|지형도면|도로명주소 고시|기간제|강사|"
                  r"결과 공고|휴면회원|선정 결과|수행단체|의견 ?청취|열람|도로지정|공사완료|수용재결|실시계획|사용허가|신조|도시계획시설|제공기관|자율안전점검|합동점검|훈련|수료|사례집")
ESTATE = re.compile(r"청약|분양|특별공급|행복주택|입주자|임대주택|GTX|플랫폼시티|반도체|클러스터|지구단위|도시개발|재건축|재개발|역세권")
BENEFIT = re.compile(r"지원|무료|모집|신청|접종|축제|공연|행사|교육|강좌|체험|일자리|바우처|할인|혜택|상담|보건|문화|캠페인")
WEIGHTS = [(r"무료|지원금|할인|환급|바우처|감면", 5), (r"지원|접종", 3), (r"신청|모집|접수", 2),
           (r"버스|노선|도로 개통|교통|주차", 4), (r"분양|청약|GTX|플랫폼시티", 4), (r"축제|공연|행사|체험|문화", 2),
           (r"변경|인상|중단|통제|폐쇄|단수|수수료|요금|세금|납부|마감", 4), (r"안내", 1), (r"어린이|청소년|학부모|아동|소상공인", 2)]
MIN_SCORE = 5   # 제목에서 실익 신호가 약한 소식은 제외
OUTSIDE = re.compile(r"성남|시흥|수원|고덕|평택|화성|안양")


def theme_for(n) -> str:
    if n.theme:
        return n.theme
    if ESTATE.search(n.title):
        return "estate"
    return "benefit" if BENEFIT.search(n.title) else "magazine"


def rank(notices, history, theme=None, max_age=12):
    picked = []
    for n in notices:
        age = (date.today() - n.posted).days
        if not 0 <= age <= max_age or DROP.search(n.title) or OUTSIDE.search(n.title) or history.seen(n):
            continue
        n.theme = theme_for(n)
        if theme and n.theme != theme:
            continue
        n.score = sum(w for p, w in WEIGHTS if re.search(p, n.title)) * 2 + max(0, 6 - age)
        if n.score >= MIN_SCORE:
            picked.append(n)
    picked.sort(key=lambda x: (-x.score, -x.posted.toordinal()))
    out = []
    for n in picked:
        if not any(similar(n.title, o.title) for o in out):
            out.append(n)
    return out
