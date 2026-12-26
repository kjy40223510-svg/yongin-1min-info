"""제미나이 두 번째 의견: 같은 지표를 Claude와 따로 보고 views.md에 피드백을 덧붙인다 (metrics.yml, 매일 밤).
Claude 분석이 한도·오류로 실패한 날에도 이 기록은 남는다. 코드는 바꾸지 않고 의견만 적는다."""
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import List

from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from yongin1min.copywriter import _ask_gemini  # noqa: E402


class Review(BaseModel):
    findings: List[str] = Field(description="숫자 근거가 있는 관찰 2~4개. 표본이 작으면 그렇다고 적기")
    funnel: str = Field(description="조회→프로필 방문→팔로우, 좋아요·저장 중 가장 막힌 곳 한 문장")
    next_step: str = Field(description="내일 바로 바꿀 것 1개 (주제·표지 문구·끝 장 문구·게시 시간 중). 자동 좋아요·팔로우·스크래핑·낚시는 제안 금지")


SYSTEM = ("너는 지역 정보 인스타그램(@yongin_1min_info, 용인 20~40대 대상 릴스) 성장 코치다. 목표는 팔로워·좋아요·저장·알림 설정. "
          "주어진 숫자 밖의 사실은 지어내지 말고, 데이터가 없으면 없다고 말한다. 한국어 해요체로 짧게.")


def main():
    metrics = json.loads((ROOT / "data/ig_metrics.json").read_text("utf8"))[-3:]
    hist = [{k: r.get(k) for k in ("at", "uid", "status", "hook_angle", "visual", "post_url")}
            for r in json.loads((ROOT / "data/posted_history.json").read_text("utf8"))[-30:] if r.get("status") == "posted"]
    views = (ROOT / "benchmark/instagram/views.md").read_text("utf8")[-3000:]
    prompt = f"<metrics 최근 3일>\n{json.dumps(metrics, ensure_ascii=False)}\n</metrics>\n<게시 기록>\n{json.dumps(hist, ensure_ascii=False)}\n</게시 기록>\n<사람·Claude 메모(조회수 포함)>\n{views}\n</메모>"
    r = _ask_gemini(SYSTEM, prompt, Review)
    sec = (f"\n\n## {datetime.now():%m/%d} 밤 (제미나이 의견)\n" + "".join(f"- {x}\n" for x in r.findings)
           + f"- 막힌 곳: {r.funnel}\n- 내일 할 것: {r.next_step}\n")
    with open(ROOT / "benchmark/instagram/views.md", "a", encoding="utf8") as f:
        f.write(sec)
    print(sec)


if __name__ == "__main__":
    main()
