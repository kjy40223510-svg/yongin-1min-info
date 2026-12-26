from yongin1min import evolve


def test_selection_and_extinction():
    rows = [{"title": "가수 이은미 콘서트", "views": 120}, {"title": "고속도로 개통", "views": 100},
            {"title": "보험료 지원", "views": 5}, {"title": "최저임금 1만 700원", "views": 5}]
    fit = evolve.fitness(rows)
    assert evolve.bonus("가수 거미 공연", fit) > 0 > evolve.bonus("난방비 지원금 10만원", fit)
    assert evolve.bonus("동네 도서관 안내", fit) == 0   # 기록 없는 종 = 탐색 기회
    assert abs(evolve.bonus("고속도로", {"_mean": 1, "교통개발": 99})) <= evolve.MAX_BONUS
    assert evolve.fitness([]) == {}
