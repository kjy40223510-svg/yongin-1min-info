from yongin1min import evolve


def test_selection_and_extinction():
    rows = [{"title": "가수 이은미 콘서트", "views": 120}, {"title": "고속도로 개통", "views": 100},
            {"title": "보험료 지원", "views": 5}, {"title": "최저임금 1만 700원", "views": 5}]
    fit = evolve.fitness(rows)
    assert evolve.bonus("가수 거미 공연", fit) > 0 > evolve.bonus("난방비 지원금 10만원", fit)
    assert evolve.bonus("동네 도서관 안내", fit) == 0   # 기록 없는 종 = 탐색 기회
    assert abs(evolve.bonus("고속도로", {"_mean": 1, "교통개발": 99})) <= evolve.MAX_BONUS
    assert evolve.fitness([]) == {}


def test_bait_hint(monkeypatch):
    import random
    rows = [{"title": "a", "bait": "처인구 사는데 이거 몰라요?", "views": 109}, {"title": "b", "bait": "난임 지원금 남았나요?", "views": 11}]
    real = evolve.fitness
    monkeypatch.setattr(evolve, "fitness", lambda rows_=None, kind=None: real(rows, kind))
    assert evolve.fitness(kind="bait")["대상호명"] > evolve.fitness(kind="bait")["질문"]
    assert evolve.bait_type("아직 신청 안 했어요?") == "손해"
    h = evolve.bait_hint(random.Random(0))
    assert "형으로" in h and any(n in h for n, _, _ in evolve.BAITS)


def test_narrow_audience_penalty():
    from yongin1min.select import NARROW, WIDE
    assert NARROW.search("[용인 혜택] 학교 밖 청소년 자립지원수당") and NARROW.search("1인 소상공인 고용보험료 지원")
    assert WIDE.search("용인시 마을버스 요금 조정 안내") and not NARROW.search("용인시 임신지원금 지급")


def test_apt_monthly_series_not_blocked_by_similar_title(tmp_path):
    from types import SimpleNamespace as N
    from yongin1min.history import History
    h = History(tmp_path / "h.json")
    h.add(N(uid="apt:compare:202611", title="[실거래 비교] 수지·기흥·처인 11월 84㎡ 중간값 · 수지구 10억 7,000만원", url=""), "posted")
    assert not h.seen(N(uid="apt:compare:202612", title="[실거래 비교] 수지·기흥·처인 12월 84㎡ 중간값 · 수지구 10억 7,500만원"))
    assert h.seen(N(uid="apt:compare:202611", title="x"))
