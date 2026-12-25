from dataclasses import dataclass, field
from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


@dataclass
class Notice:
    uid: str
    title: str
    url: str
    posted: date
    source: str            # 푸터 출처 표기
    adapter: str
    dept: str = ""
    body: str = ""
    score: int = 0
    theme: Optional[str] = None
    start: Optional[date] = None
    end: Optional[date] = None   # magazine / benefit / estate
    performer: str = ''                  # "가수 거미" (performer.py가 확인한 공연 출연자)
    performer_photo: Optional[dict] = None
    images: list = field(default_factory=list)   # [{name, url, license}] 한국관광공사 사진 (공공누리 유형 포함)


class Pair(BaseModel):
    emoji: str = Field(default="", description="항목에 어울리는 이모지 1개 (숫자 이모지 금지)")
    label: str = Field(description="짧은 항목명 (2~4자)")
    value: str = Field(description="값. 40자 이내")


class Stat(BaseModel):
    value: str = Field(description="크게 보여줄 숫자")
    unit: str = Field(description="단위. 없으면 빈 문자열")
    label: str = Field(description="무엇에 대한 숫자인지")


class Point(BaseModel):
    emoji: str = Field(default="", description="이모지 1개 (숫자 이모지 금지)")
    title: str = Field(description="16자 이내")
    body: str = Field(description="해요체 한두 문장, 60자 이내")


class HookOption(BaseModel):
    angle: Literal["숫자", "반전", "질문", "손해회피", "지역호명", "계절·시기"] = Field(description="후킹 방식")
    lines: List[str] = Field(description="표지 2줄 후보, 줄당 10자 안팎. 원문 사실만")


class Evidence(BaseModel):
    field: str = Field(description="headline, sub, hook, facts.0, stats.0, points.0, caption_body.0 등")
    quotes: List[str] = Field(description="원문에서 글자 그대로 복사한 구절들")


class Verdict(BaseModel):
    issues: List[str] = Field(description="원문이 뒷받침하지 않는 내용. 없으면 빈 목록")


class Post(BaseModel):
    skip_reason: str = Field(default="", description="이미 끝난 일정이거나, 시정 홍보라 주민에게 실익이 없거나, 선착순·인원 제한 모집이 이미 시작되어 마감 여부를 알 수 없거나, 본문만으로 정보가 부족하면 그 이유. 올릴 만하면 빈 문자열")
    usefulness: int = Field(default=5, description="인스타를 보는 용인의 20~40대에게 얼마나 유용하거나 흥미로운지 1~5. 5: 용인 청약·분양·임대 일정, 교통·개발 변화, 청년·신혼·육아 지원금, 주말에 갈 만한 축제·공연·전시·나들이·맛집. 4: 곧 신청·참여할 수 있는 무료·저가 프로그램, 정원 수십 명 이하 강좌·모집, 특정 소수(자립준비청년 등)만 해당하는 지원. 3: 알아두면 좋은 정도. 2: 일부만 해당하거나 고령층 위주 소식. 1: 시정 홍보·캠페인, 돈 얘기 없는 참여형 행사(독서·마라톤·대회·강연·체험, 완주 기념품). 후하게 주지 않기")
    topic: Literal["home", "play", "food", "money", "move", "notice"] = Field(description="home 집·청약·분양 / play 공연·축제·나들이 / food 맛집·카페·먹거리 / money 지원금·혜택·무료 / move 교통·개발 / notice 그 밖의 생활소식")
    cover_emoji: str = Field(description="표지에 크게 들어갈 이모지 1~2개 (숫자 이모지 금지)")
    hook_options: List[HookOption] = Field(default_factory=list, description="표지 후킹 후보 정확히 3개. 서로 다른 angle로")
    hook_pick: int = Field(default=0, description="hook_options 중 고른 번호(0부터). headline은 이 후보와 같아야 함")
    hook_reason: str = Field(default="", description="이 후보를 고른 이유 한 문장 (이 테마·주제에서 왜 스크롤이 멈추는지)")
    headline: List[str] = Field(description="정확히 2줄, 줄당 10자 안팎. 고른 hook_options 후보 그대로. 원문 사실만 사용")
    bait: str = Field(default="", description="표지 맨 위 노란 띠에 크게 들어갈 질문 한 줄. 공백 포함 18자 이내, 숫자 금지. 보는 사람이 놓치면 손해 볼까 봐 멈추게(예: 용인 사는데 이거 몰라요?, 이거 모르면 손해예요, 아직 신청 안 했어요?). 원문과 어긋나는 약속·과장 금지")
    highlight: str = Field(description="릴스 썸네일에 화면 폭만큼 크게 들어갈 핵심어. 공백 빼고 8자 이내(0~4단어), 숫자·금액·개수·날짜 우선(예: 661세대, 30% 환급, 4개). headline 한 줄 안에 글자 그대로 들어 있어야 함")
    sub: str = Field(description="커버 보조 문장. 해요체 45자 이내")
    fact_heading: str = Field(description="2번 카드 제목. 12자 이내의 추임새 있는 말. 예: 그래서 언제 어디서?")
    facts: List[Pair] = Field(description="2~4개(구간표는 최대 6개). 당장 필요한 것만: 언제/어디서/누가/얼마/어떻게")
    stats: List[Stat] = Field(description="핵심 수치 0~3개. 원문에 있는 값만")
    point_heading: str = Field(description="3번 카드 제목. 12자 이내의 추임새 있는 말. 예: 이건 알고 가세요")
    points: List[Point] = Field(description="1~3개. 가거나 신청할 사람에게 실제로 쓸모 있는 것만. 없으면 1개만")
    hook: str = Field(description="캡션 첫 문장. 이모지 1~2개")
    lead: str = Field(default="", description="캡션 둘째 줄. 보통 빈 문자열. 꼭 필요할 때만 이 글 대상이 실제로 겪는 구체 상황 한 문장(숫자 금지, 이모지 없음). '연말이 다가오면 슬슬 따져보게 되죠 🤔'처럼 아무 글에나 붙는 공감 문장은 금지")
    caption_body: List[str] = Field(description="2~5줄. '📍 어디서? 내용' 처럼 이모지로 시작")
    closing: str
    hashtags: List[str] = Field(description="3~5개, # 포함. 지역+주제 검색어 위주. 첫 번째는 사람들이 인스타 검색창에 가장 많이 칠 '지역+주제' 키워드(예: #용인청약 #수지카페 #K패스환급)로, 릴스 썸네일에도 표시됨")
    evidence: List[Evidence] = Field(description="모든 항목의 원문 근거")


class Critique(BaseModel):
    cover_stop: int = Field(description="첫 장 시선강탈력 0~25: 첫 2줄만 보고 멈추는가, 구체적 숫자·장소·반전이 있는가")
    theme_fit: int = Field(description="테마 일관성·세련미 0~25: 지정 레이아웃(edition/lineup/guide)에 맞는 문법인가, 제목·소제목이 매거진처럼 짧고 정확한가")
    save_follow: int = Field(description="저장·공유·팔로우 유도력 0~25: 나중에 다시 볼 이유(일정·가격·주의점)가 분명한가, 태그·댓글 유도가 자연스러운가")
    natural: int = Field(description="AI 티 제거 자연스러움 0~25: 사람 에디터가 쓴 것처럼 리듬이 있고 상투어·과장·반복이 없는가")
    best_hook: int = Field(description="hook_options 중 가장 강한 후보 번호(0부터)")
    fixes: List[str] = Field(description="점수를 올릴 구체적 수정 지시 1~4개. 원문에 없는 사실·순위·희소성을 더하라는 지시는 금지")

    @property
    def total(self) -> int:
        return sum(max(0, min(25, v)) for v in (self.cover_stop, self.theme_fit, self.save_follow, self.natural))
