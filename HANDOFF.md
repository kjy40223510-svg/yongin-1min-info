# HANDOFF — 인스타 @yongin_1min_info (용인시1분정보)

## 지금 상태 (2026-12-15 23:30 KST)
- GitHub Actions(post.yml + gate.py)가 매일 12:00·20:30 KST 릴스 자동 게시. PC 꺼져도 됨. 로컬 스케줄 만들지 말 것(이중 게시).
- 12/15 게시 2건 정상: 월세 세액공제(Dg9Go8mBiPF), 마을버스 요금(Dg99f4vzBjN).
- 적용 중: Typecast 내레이션, 짝수 회차 짧은 릴스 A/B(`+short`), 아파트 주간(apt:week)·단지 1년 상승(apt:jump) 시리즈, 약한 후보면 slot을 `passed`로 비움(유용성<4 또는 critic<65).
- Threads 일시정지(data/THREADS_PAUSED.txt) — 사용자 셀카 인증 끝나면 삭제.
- Claude 한도로 막히면 제미나이 무료 API(gemini-2.5-flash)로 대체 — GitHub Secret `GEMINI_API_KEY` 등록 완료(12/15 23:16). 실제 대체는 아직 한 번도 안 일어남. 커밋 50f518d.

- 12/16부터 캡션 끝이 저장 유도 문구(v4.1). 저장 수 변화는 주간 조회수 점검 때 같이 볼 것.

- 12/17 v4.2: 릴스 사실 장면 숫자 크게(150px)·숫자+단위 줄바꿈 방지.

## 다음 할 일
0. benchmark/instagram/refs.jsonl이 오래됨(14개) → Chrome 읽기 전용으로 용인 상위 릴스 새로 모으기(SKILL.md 11번).
1. 주 1회: 웹 대시보드(instagram.com/accounts/insights/content/?metric=views&timeframe=30)에서 게시물별 조회수 읽기(읽기 전용) → benchmark/instagram/views.md에 `- 상위:`/`- 하위:` 줄로 추가(카피 프롬프트가 최신 줄을 자동으로 읽음) → 가중치·형식 하나만 바꾸기 → CHANGELOG_IG_THEME.md 기록.
2. 짧은/긴 릴스 각각 3편 이상 쌓이면 비교(평균 시청시간·건너뛰기율은 사용자에게 앱 화면 받기).
3. 첫 apt:jump 릴스 렌더·게시 확인.
4. 게시 로그에 '제미나이로 대체'가 처음 찍힌 회차가 정상 게시됐는지 확인(`gh run view <id> --log | grep 제미나이`).
5. 나중: 댓글 키워드 → 공식 private replies API로 자료 보내기(instagram_manage_messages 권한 필요).

- 서울 실거래 새 계정 시도(12/17)는 사용자가 취소함. 코드는 로컬 ../seoul-apt-1min에만 있음(원격·게시 없음). 다시 하자고 할 때만 이어서.

## 절대 깨면 안 되는 것
- .env, GitHub Secrets(IG 토큰, CLAUDE_CODE_OAUTH_TOKEN, TYPECAST_*) — 커밋·수정 금지, 비밀번호·키 입력 금지.
- 공식 Graph API만(graph.facebook.com v27). 남의 계정 자동 좋아요·댓글·팔로우·DM 금지, 스크래핑 금지.
- 사실만(출처 인용·숫자 검증 fail-closed). 유료 서비스 금지.
- 12:00·20:30 근처엔 무거운 로컬 작업 금지(Claude 5시간 한도 공유 → 게시 누락).

## 참고
- 상태: `gh run list --workflow post.yml -L 10` / posted_history.json 마지막 줄.
- 지금 한 편: `gh workflow run post.yml -f dry_run=false` (기본은 dry run).
- 상세 운영법: .claude/skills/instagram-agent/SKILL.md.
