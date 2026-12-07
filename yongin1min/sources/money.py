"""전국 돈 정보(연말정산·세금·지원금): 유튜브 '30초 돈꿀팁'(shorts2040)에서 출처를 확인해 정리한 facts만 가져옵니다.
대본(반말·말투)은 쓰지 않고 facts + 출처 링크만 원문으로 사용 → 기존 사실 검수(인용·숫자 대조 + 독립 확인)를 그대로 통과해야 게시."""
from datetime import date, timedelta
from urllib.parse import urlparse

from ..models import Notice
from .base import Source

URL = "https://raw.githubusercontent.com/kjy40223510-svg/shorts2040/main/topics.json"
MAX_AGE = 45   # 확인한 지 오래된 제도 정보는 바뀌었을 수 있어 제외
NAMES = {"hankyung.com": "한국경제", "wikitree.co.kr": "위키트리", "korea.kr": "대한민국 정책브리핑",
         "gonggam.korea.kr": "대한민국 정책브리핑", "nts.go.kr": "국세청", "bokjiro.go.kr": "복지로", "kinfa.or.kr": "서민금융진흥원",
         "fss.or.kr": "금융감독원", "molit.go.kr": "국토교통부", "moef.go.kr": "기획재정부"}


def _name(url):
    host = urlparse(url).netloc.removeprefix("www.")
    return NAMES.get(host) or next((v for k, v in NAMES.items() if host.endswith(k)), host)


class Money(Source):
    name, label = "money", "전국 돈 정보"

    def list(self):
        r = self.s.get(URL, timeout=(10, 30))
        r.raise_for_status()
        out, today = [], date.today()
        for t in r.json().get("queue", []):
            facts, srcs = t.get("facts") or [], t.get("sources") or []
            try:
                checked = date.fromisoformat(t.get("verified_at", ""))
            except ValueError:
                continue
            if len(facts) < 2 or not srcs or today - checked > timedelta(days=MAX_AGE):
                continue
            label = "·".join(dict.fromkeys(_name(u) for u in srcs[:2]))
            body = (f"[전국 공통 제도 · 용인 시민도 조건이 맞으면 해당] 분야: {t.get('theme', '')}\n주제: {t.get('topic', '')}\n확인일: {checked}\n\n"
                    + "\n".join(f"- {f}" for f in facts) + "\n\n출처: " + " / ".join(srcs))
            out.append(Notice(f"money:{t['id']}", f"[돈 정보] {t.get('topic') or t['id']}", srcs[0], today, label,
                              self.name, body=body, theme="benefit"))
        return out

    def detail(self, n):
        return n.body
