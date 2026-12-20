# HANDOFF — 인스타 @yongin_1min_info (용인시1분정보)

## 지금 상태 (2026-12-20)
- 12/20 사용자 결정: 서울 실거래 전환 취소, 용인 정보로 복귀. 코드는 56e69ab 상태로 되돌림. 12/18~20 서울 시도 중 게시 0건(국토부 API가 Actions에서 시간 초과).
- 프로필(아이디 seoul_apt_today·이름·소개·사진)은 용인으로 되돌려야 함 — 아래 다음 할 일 1.

## (지난 기록) 12/18
- 사용자 결정(12/18): 용인 계정을 서울 아파트 실거래 계정으로 바꿈. 기존 게시물은 삭제 말고 **보관**(사용자가 앱에서 직접). 아이디도 사용자가 바꿈.
- 코드: ../seoul-apt-1min에서 만든 서울 전환을 이 저장소로 옮김. 소스=국토부 실거래 서울 25개 구만(구별 지난달 매매·전세 + 주간 84㎡ 단지별 + 단지 1년 상승). 게시 07:30·18:00.
- **post.yml 워크플로를 꺼 둠**(`gh workflow disable post.yml`). 사용자가 보관·아이디 변경 끝내면 켤 것.
- 토큰·IG_USER_ID·Secrets는 그대로(같은 계정이라 그대로 작동). Claude 막히면 제미나이 대체.

## 다음 할 일
0. 프로필 복구 확인: 아이디 yongin_1min_info, 이름 용인시1분정보, 소개·사진 용인. config.py HANDLE은 이미 @yongin_1min_info.
1. 사용자가 새 아이디 알려 주면: yongin1min/config.py HANDLE 변경 → 커밋.
2. `gh workflow enable post.yml` → `gh workflow run post.yml`(dry run) → 로그·화면 확인 → `gh workflow run post.yml -f dry_run=false`로 첫 글.
3. 프로필 이름·소개를 서울 실거래로 바꾸라고 사용자에게 안내(초안 제공).
4. 1~2주 뒤 조회수 점검 → benchmark/instagram/views.md 맨 아래 '전환' 섹션에 상위/하위 줄 추가.
5. 나중: 매일 '이번 주 신고가' 소스(12개월 최고가 비교, 캐시 필요).

## 절대 깨면 안 되는 것
- .env, GitHub Secrets(IG 토큰, CLAUDE_CODE_OAUTH_TOKEN, GEMINI_API_KEY, TYPECAST_*, DATA_GO_KR_SERVICE_KEY) — 커밋·수정 금지.
- 공식 Graph API만. 자동 좋아요·댓글·팔로우·DM·스크래핑 금지. 사실만(실거래 API 숫자 그대로), 투자 권유·전망·근거 없는 "신고가" 금지.
- 게시물 영구 삭제 금지(사용자가 보관을 고름).
- Threads 일시정지 유지(data/THREADS_PAUSED.txt).

## 참고
- 상태: `gh run list --workflow post.yml -L 10` / data/posted_history.json 마지막 줄.
- 후보 확인: `python -X utf8 -c "from dotenv import load_dotenv;load_dotenv('.env');from yongin1min.sources.public_api import Apt;print(len(Apt().list()))"`
- 운영법: .claude/skills/instagram-agent/SKILL.md (용인 기준이라 일부 낡음).
