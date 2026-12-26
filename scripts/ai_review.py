"""다른 AI의 의견: 같은 지표를 따로 보고 views.md에 제안을 덧붙인다 (metrics.yml, 매일 밤).
사용: python scripts/ai_review.py gemini|chatgpt. 마지막에 Claude가 모든 제안에 점수를 매겨 1등만 적용한다.
코드는 바꾸지 않고 의견만 적는다. 키가 없으면 조용히 건너뜀."""
import json
import os
import re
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


def _chatgpt(system, prompt):
    """OpenAI 키(OPENAI_API_KEY)로 JSON 의견. 모델은 OPENAI_MODEL 또는 쓸 수 있는 gpt-*-mini 중 최신"""
    import requests
    h = {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"}
    model = os.getenv("OPENAI_MODEL")
    if not model:
        ids = [m["id"] for m in requests.get("https://api.openai.com/v1/models", headers=h, timeout=30).json().get("data", [])]
        ok = [i for i in ids if re.fullmatch(r"gpt-[\d.]+-mini", i)]
        model = max(ok, key=lambda i: float(re.findall(r"[\d.]+", i)[0])) if ok else "gpt-4o-mini"
    schema = json.dumps(Review.model_json_schema(), ensure_ascii=False)
    r = requests.post("https://api.openai.com/v1/chat/completions", headers=h, timeout=120, json={
        "model": model, "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": f"{system}\n이 JSON 스키마로만 답한다: {schema}"}, {"role": "user", "content": prompt}]})
    if not r.ok:   # 429 insufficient_quota = 결제 크레딧 없음 (rate limit와 구분되게 본문 출력)
        raise SystemExit(f"OpenAI {r.status_code}: {r.text[:300]}")
    return Review.model_validate_json(r.json()["choices"][0]["message"]["content"]), model


def main():
    who = (sys.argv[1:] or ["gemini"])[0]
    if not os.getenv({"gemini": "GEMINI_API_KEY", "chatgpt": "OPENAI_API_KEY"}[who]):
        print(f"{who} 키 없음 → 건너뜀")
        return
    metrics = json.loads((ROOT / "data/ig_metrics.json").read_text("utf8"))[-3:]
    hist = [{k: r.get(k) for k in ("at", "uid", "status", "hook_angle", "visual", "post_url")}
            for r in json.loads((ROOT / "data/posted_history.json").read_text("utf8"))[-30:] if r.get("status") == "posted"]
    views = (ROOT / "benchmark/instagram/views.md").read_text("utf8")[-3000:]
    prompt = f"<metrics 최근 3일>\n{json.dumps(metrics, ensure_ascii=False)}\n</metrics>\n<게시 기록>\n{json.dumps(hist, ensure_ascii=False)}\n</게시 기록>\n<사람·Claude 메모(조회수 포함)>\n{views}\n</메모>"
    if who == "gemini":
        r, name = _ask_gemini(SYSTEM, prompt, Review), "제미나이"
    else:
        r, m = _chatgpt(SYSTEM, prompt)
        name = f"ChatGPT {m}"
    sec = (f"\n\n## {datetime.now():%m/%d} 밤 ({name} 의견)\n" + "".join(f"- {x}\n" for x in r.findings)
           + f"- 막힌 곳: {r.funnel}\n- 내일 할 것: {r.next_step}\n")
    with open(ROOT / "benchmark/instagram/views.md", "a", encoding="utf8") as f:
        f.write(sec)
    print(sec)


if __name__ == "__main__":
    main()
