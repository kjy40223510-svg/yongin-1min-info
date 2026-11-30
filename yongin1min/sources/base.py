import io
import re
import ssl
import time
from datetime import date
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36"



class OldTLS(HTTPAdapter):
    """용인시·처인구청 서버가 구형 암호군만 지원. 인증서 검증은 그대로 유지합니다."""

    def init_poolmanager(self, *a, **k):
        ctx = ssl.create_default_context()
        ctx.set_ciphers("DEFAULT:AES128-GCM-SHA256:AES256-GCM-SHA384:AES128-SHA256:AES256-SHA256:AES128-SHA:AES256-SHA")
        super().init_poolmanager(*a, ssl_context=ctx, **k)


def to_date(text: str) -> date:
    m = re.search(r"(20\d\d)[-.]\s*(\d{1,2})[-.]\s*(\d{1,2})", text or "")
    if not m:
        raise ValueError(f"날짜를 찾지 못함: {text[:60]!r}")
    return date(*map(int, m.groups()))


def clean(el) -> str:
    if el is None:
        raise ValueError("본문 영역 없음: 사이트 개편 여부 확인 필요")
    for t in el.select("script,style"):
        t.decompose()
    return re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t\xa0\r]+", " ", el.get_text("\n"))).strip()


class Source:
    """새 소스는 이 클래스를 상속해 list()/detail()만 구현하고 sources/__init__.py에 등록합니다."""
    name = ""
    label = ""       # 카드 푸터 출처명

    def __init__(self):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = UA
        self.s.mount("https://", HTTPAdapter(max_retries=1))
        self.s.mount("https://www.yongin.go.kr", OldTLS())
        self.s.mount("https://www.cheoingu.go.kr", OldTLS())

    def soup(self, url, encoding=None):
        r = self.s.get(url, timeout=(10, 30))
        r.raise_for_status()
        time.sleep(0.4)   # 공공 사이트 부담 최소화
        return BeautifulSoup(r.content, "html.parser", from_encoding=encoding)

    def pdf_text(self, url, pages=3) -> str:
        import pypdfium2 as pdfium
        try:
            r = self.s.get(url, timeout=30)
            if not r.content.startswith(b"%PDF") or len(r.content) > 20_000_000:
                return ""
            doc = pdfium.PdfDocument(io.BytesIO(r.content))
            return "\n".join(doc[i].get_textpage().get_text_range() for i in range(min(pages, len(doc))))
        except Exception:
            return ""

    def list(self):
        raise NotImplementedError

    def detail(self, n) -> str:
        raise NotImplementedError

    abs = staticmethod(urljoin)
