from dataclasses import dataclass
from datetime import date
from typing import List, Optional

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
    theme: Optional[str] = None   # magazine / benefit / estate


class Pair(BaseModel):
    label: str = Field(description="짧은 항목명 (2~4자)")
    value: str = Field(description="값. 40자 이내")


class Stat(BaseModel):
    value: str = Field(description="크게 보여줄 숫자")
    unit: str = Field(description="단위. 없으면 빈 문자열")
    label: str = Field(description="무엇에 대한 숫자인지")


class Point(BaseModel):
    title: str = Field(description="16자 이내")
    body: str = Field(description="해요체 한두 문장, 60자 이내")


class Evidence(BaseModel):
    field: str = Field(description="headline, sub, hook, facts.0, stats.0, points.0, caption_body.0 등")
    quotes: List[str] = Field(description="원문에서 글자 그대로 복사한 구절들")


class Verdict(BaseModel):
    issues: List[str] = Field(description="원문이 뒷받침하지 않는 내용. 없으면 빈 목록")


class Post(BaseModel):
    skip_reason: str = Field(default="", description="이미 끝난 일정이거나, 시정 홍보라 주민에게 실익이 없거나, 선착순·인원 제한 모집이 이미 시작되어 마감 여부를 알 수 없거나, 본문만으로 정보가 부족하면 그 이유. 올릴 만하면 빈 문자열")
    usefulness: int = Field(default=5, description="인스타를 보는 용인의 20~40대에게 얼마나 유용하거나 흥미로운지 1~5. 5: 용인 청약·분양·임대 일정, 교통·개발 변화, 청년·신혼·육아 지원금, 주말에 갈 만한 축제·공연·전시·나들이·맛집. 4: 곧 신청·참여할 수 있는 무료·저가 프로그램. 3: 알아두면 좋은 정도. 2: 일부만 해당하거나 고령층 위주 소식. 1: 시정 홍보·캠페인. 후하게 주지 않기")
    badge: str = Field(description="예: 용인특례시 · 건강복지")
    headline: List[str] = Field(description="정확히 2줄, 줄당 12자 이내")
    highlight: str = Field(description="headline 한 줄 안에 그대로 들어있는 핵심 어구")
    sub: str = Field(description="커버 보조 문장. 해요체 45자 이내")
    facts: List[Pair] = Field(description="3~4개. 대상/일정/혜택/장소 등")
    stats: List[Stat] = Field(description="핵심 수치 0~3개. 원문에 있는 값만")
    point_heading: str = Field(description="포인트 장 제목. 16자 이내")
    points: List[Point] = Field(description="3~4개. 신청방법·유의사항 등")
    hook: str
    caption_body: List[str] = Field(description="3~5줄. '대상 | 내용' 형태")
    closing: str
    hashtags: List[str] = Field(description="8~12개, # 포함")
    evidence: List[Evidence] = Field(description="모든 항목의 원문 근거")
