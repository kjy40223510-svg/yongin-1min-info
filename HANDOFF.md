# HANDOFF — 인스타 @yongin_1min_info (용인시1분정보)

## 지금 상태 (2026-12-20)
- 사용자 방침: 시키기 전에 능동적으로 운영(팔로워 증가 목표). 매주 릴스 탭 조회수를 Chrome으로 읽어 views.md에 '- 상위:'/'- 하위:' 줄 추가 → 다음 글에 자동 반영.

- 12/22 사용자: '독서마라톤 완주 기념품 같은 거 올리지 마, 돈 되고 어그로 끌릴 걸로'. select.py EVENT(돈 얘기 없는 참여형 행사 제외)·MONEY(+6)·행정 공지 DROP 확장, 돈 정보 하루 2개까지, editor에 '어그로=사실 그대로 놀라거나 화낼 돈 얘기' 기준. 과장·낚시는 여전히 금지.

- 12/22 사용자: '유명 가수 공연하면 올려줘'. 위키백과에 문서 있는 가수·배우 공연 +40점, 공연 목록 60일 앞까지, 동명이인 문서 따라감, 예전에 올린 유명 공연은 7일 넘었고 공연 7일 전이면 1번 더 알림(select.remind). 12/23 12시 1순위 = 이은미 콘서트(12/25 포은아트홀, 사진 CC BY 2.0 kr). 확인: `gh run list --workflow post.yml -L 3`.

- 12/25 인사이트: 12/22 이후 조회 급감(최저임금 5, 이은미 3). 원인 ① GitHub 예약이 3~4시간 간격으로 밀림 → PC 작업 YonginPostTrigger(trigger_post.ps1, gated 디스패치, 절전 깨우기) 추가 ② 삭제·재게시 뒤 추천 제한 의심 → 사용자가 앱 계정 상태 확인, 앞으로 삭제·재게시 금지. 12/28 views.md 비교.

- 12/25 '어그로' 개편(사용자: 접을까 고민 → 1/10까지 평균 조회 100·팔로워 20 못 넘으면 접기): 표지 맨 위 노란 질문 띠(Post.bait, 18자·숫자 금지, 내레이션도 띠부터 읽음). 주제 점수: 고속도로·착공·반도체·분양가 등 BIG +14, 행정 공고(DULL: 지적재조사·마을기업·세입세출 등) 제외, 고시 일반 -8. 첫 적용 글: 고속도로 민투심 DhXgpdaRFkU (12/25 18:59, 강제 게시, 띠 "처인구 사는데 이거 몰라요?").

- 12/25 밤: PC 게시 기록 미push로 클라우드가 고속도로 글 중복 게시(DhXsIZNxXzN, 20:39) → main.py가 PC 게시 후 바로 push(1327415). 소개 글 교체('용인 살면 놓치면 손해인 것만 올려요…'). 고정은 웹에 메뉴 없음 → 사용자가 앱에서. shorts2040 교차 게시: crosspost.py + data/crosspost/<이름>.mp4/.jpg/.txt(git 제외), 12/26 21:09 게시(DhaUTyhhVFp)됐으나 사용자가 "유튜브 옛날 글"이라 싫어해 직접 삭제 → 교차 게시 중단, 작업 삭제함. 다시 하지 말 것.

- 12/26 밤 피드백: 게시 시간 19:00·22:00(gate.SLOTS, cron '2 10,13', PC 트리거 19/20/22/23:02). 목소리는 끔(사용자: "AI스러워", NARRATION 환경변수 없으면 음악만). edge-tts·말자막 코드는 NARRATION=1일 때만. 스킬 추가: hyperframes·hyperframes-cli·media-use·remotion-create/render·gemini-api-dev·video-editing·short-form-video-script. 인스타 스크래핑·자동 좋아요/팔로우는 계속 금지.

- 12/26 자동 감시: PC 작업 YonginMonitor(매일 23:40, 깨우기) → monitor.ps1이 `claude -p --chrome`으로 monitor_prompt.md 실행: 게시 수 확인(부족하면 gated 재실행), 릴스 조회수·인사이트 읽기, views.md 기록, select/copywriter/editor 안전 개선 1개(테스트 통과 시만 커밋), HANDOFF 한 줄. 로그 logs/monitor_YYYYMMDD.log.

- 12/26 클라우드 감시(PC 꺼져도): metrics.yml 매일 23:52 KST → scripts/ig_metrics.py(공식 API: 팔로워·좋아요·댓글, 인사이트는 권한 #10 없음 → 생기면 자동 기록) → Claude(monitor_cloud.md) 분석·개선 1개 ; 순서 Gemini·ChatGPT(크레딧 없음)·DeepSeek·Qwen 자리(OpenRouter 무료, OPENROUTER_API_KEY; 무료 DeepSeek·Qwen이 없어 GLM·Nemotron·Gemma 등 무료 후보를 차례로 시도, 무료라 429로 빠지는 날 있음) 의견(scripts/ai_review.py, 키 없으면 건너뜀) → Claude가 세 안 채점(근거·효과·안전·쉬움) 후 1등만 적용 → views.md·data/ig_metrics.json 커밋. PC 감시(YonginMonitor 23:40)는 켜져 있을 때 릴스 조회수까지.

- 12/26 클라우드 감시 결과: 팔로워 4, 상위 이은미 124·고속도로 109, 코드 변경 없음. ⚠ ig_metrics.py의 인사이트 권한 오류(#10)가 data/PAUSED.txt를 만듦 → PC에서 실행했다면 이 파일 때문에 게시가 멈춤. 읽기 전용 호출로 고칠 것.
- 12/26 23:4x PC 감시: 팔로워 4, 상위 이은미 124(30일은 심리상담 바우처 152), species.json에 30일 상위 6개 추가 → 돈 종 감점 -5.7→0. PAUSED.txt 없음.
- 12/28 21:3x PC 감시: 팔로워 6, 상위 이은미 125·고속도로 109, 바꾼 것 없음. 12/28 정규 게시 0건(19시 예약 안 돎, 21:28 수동 실행 진행 중).
- 12/28 22:10 클라우드 감시: 팔로워 6(12/27 대비 +2), 상위 이은미 125(PC 확인분), 바꾼 것 없음. 12/28 정규 게시 1건(21:34 P6900), 22시 몫은 확인 시점 미게시.
- 12/29 08:59 클라우드 감시: 팔로워 6(12/28 대비 0), 상위 이은미 125(12/28 확인분), 바꾼 것 없음. 12/28 정규 1건 + 22:48 비교 글(forced) 1건.
- 12/30 06:40 클라우드 감시: 팔로워 6(12/29 대비 0), 상위 이은미 125(12/28 확인분), 바꾼 것 없음. ⚠ 12/29 정규 게시 0건 → post.yml 실행 기록 확인 필요.
- 12/30 20:3x PC 감시: 팔로워 7, 최근 상위 구 비교 53·P6900 47, select.WIDE에 버스·노선·출퇴근 추가. 오늘 게시 0건(20:22 수동 실행 진행 중).
- 12/31 05:56 클라우드 감시: 팔로워 7(12/30 아침 대비 +1), 상위 이은미 125·최근 글은 구 비교 53(PC 확인분), 바꾼 것 없음. 12/30 실제 게시 1건(22시 몫 누락).
- 12/31 10:5x PC 감시: 팔로워 7, 상위 고속도로 109·구 비교 53(전세임대 14), 바꾼 것 없음(새 글 없음). 띠 단 글 평균 39 vs 띠 없던 돈 글 104~152 → 1/1에 12/31 글 2건 확인, 50 아래면 띠 없는 표지 비교 검토.
- 01/01 06:06 클라우드 감시: 팔로워 7(±0), 상위 고속도로 109·구 비교 53(PC 확인분), select.DULL에 생활대책·실증화·장비 사용료 추가. 12/31 22시 몫은 후보가 약해 누락.
- 01/01 22:4x PC 감시: 팔로워 7(±0), 상위 고속도로 109·유축기 86(띠 있어도 86 → 띠 없는 표지 비교 보류), 바꾼 것 없음. 1/1 게시 0건: 15시 pass(약한 gov24 3건), 22시는 유일 후보 임신지원금이 '본문이 짧아' 빠짐 → 사람 확인 필요.
- 01/01 23:4x PC 감시: 팔로워 7(±0), 상위 유축기 86·새 12월 구 비교 1시간 35, select.DULL에 센터 운영·통합교육·이동지원센터 추가. 1/1 게시 1건(gate가 15시 pass를 한 칸으로 세서 2/2 처리 → 사람 확인).

## 다음 할 일
1. 12/20 22:27 복귀 첫 글 게시 OK: https://www.instagram.com/reel/DhLAepPsXqu/ (출산 지역화폐). 단, 이 실행에서 suji·giheung·yuc·yongin.go.kr·apis.data.go.kr 전부 Actions에서 접속 시간 초과 → 남은 소스는 돈 정보뿐. 원인: 시청·구청·data.go.kr가 일부 해외(GitHub) IP를 연결 단계에서 막음(PC에선 정상). 대책: main.should_defer — 용인 소스 절반 넘게 막히면 시간대 시작 45분 안에는 미루고 다음 정시 실행(새 IP)에서 재시도. 로그 `용인 소스 접속 막힘` 이 자주 보이면 다음 단계: 마지막 성공 수집 캐시 또는 PC 수집.
4. 1~2주 뒤 조회수 점검 → benchmark/instagram/views.md 맨 아래 '전환' 섹션에 상위/하위 줄 추가.
5. 나중: 매일 '이번 주 신고가' 소스(12개월 최고가 비교, 캐시 필요).
6. 12/28쯤: 12/22 이후 글 조회·댓글을 이전(최고 152, 댓글 0)과 비교. 댓글이 여전히 0이면 끝 장 질문을 첫 장으로 옮겨 시험.

## 절대 깨면 안 되는 것
- .env, GitHub Secrets(IG 토큰, CLAUDE_CODE_OAUTH_TOKEN, GEMINI_API_KEY, TYPECAST_*, DATA_GO_KR_SERVICE_KEY) — 커밋·수정 금지.
- 공식 Graph API만. 자동 좋아요·댓글·팔로우·DM·스크래핑 금지. 사실만(실거래 API 숫자 그대로), 투자 권유·전망·근거 없는 "신고가" 금지.
- 게시물 영구 삭제 금지(사용자가 보관을 고름).
- Threads 일시정지 유지(data/THREADS_PAUSED.txt).

## 참고
- 상태: `gh run list --workflow post.yml -L 10` / data/posted_history.json 마지막 줄.
- 후보 확인: `python -X utf8 -c "from dotenv import load_dotenv;load_dotenv('.env');from yongin1min.sources.public_api import Apt;print(len(Apt().list()))"`
- 운영법: .claude/skills/instagram-agent/SKILL.md (용인 기준이라 일부 낡음).
- 12/26 주제 진화(유전 알고리즘식): yongin1min/evolve.py — 주제=종 6+생활, data/species.json(표지 문구·조회수) 평균 대비 ±12점을 select.rank에 더함(잘된 종 선택, 꼴찌 도태, 기록 없는 종 0점=탐색). PC 감시가 릴스 탭 조회수를 species.json에 추가. 순위: python -X utf8 -m yongin1min.evolve
- 12/26 노란 띠도 진화: evolve.BAITS(대상호명·손해·반전·질문) → copywriter 프롬프트에 evolve.bait_hint() 한 줄(1/3 탐색, 2/3 적합도 1등). species.json 행에 bait 기록.
- 12/28 인사이트: 최근 조회 5~27은 '대상 좁은 글' 탓으로 판단 → select.py NARROW -12 / WIDE +8. 12/31에 이후 글이 50+ 나오는지 확인, 안 되면 돈 정보(전국) 비중 확대 검토.
- 12/28 토큰 소동: 새 토큰(287자, 페이지 0개)은 IG 계정 접근 불가(100/33). Secret을 .env 토큰(264자)으로 되돌림 → 클라우드 수집 OK. 인사이트 권한은 앱 이용 사례에 추가됨(instagram_manage_insights·pages_show_list·pages_read_engagement) → 나중에 탐색기에서 '설정 편집'으로 용인1분정보 페이지 체크해 재발급, .env에서 먼저 시험 후 'gh secret set' 한 줄로 반영.
- 12/28 밤 인사이트 토큰 시도 중단: 탐색기 토큰은 페이지 0개(me/accounts 빈 배열)라 IG 계정 접근 불가. 다음에 할 때는 앱 > 이용 사례 > Instagram API > API setup with Unified login > '2. 액세스 토큰 생성' > yongin_1min_info '토큰 생성'(예전 토큰 만든 곳). 지금 토큰(264자) 만료일 모름 → metrics.yml collect 실패하면 만료 의심.
- 12/28 벤치마킹: refs.jsonl 6건(yongin_holic 2만~29만). 친구 소환 closing·'저장명령' 띠 추가. 다음: 동네 비교 글, 표지 '상단 장소 태그+하단 2줄 컬러 자막' 시험.
- 12/28 표지 v4: 분류 라벨·해시태그 칩 대신 '⭐ 용인 ○○ ⭐' 빨간 태그(해시태그 1번 기준) + 제목 검은 테두리 (templates/reel.html).
- 12/28 동네 비교 글: public_api 실거래에 apt:compare:{ym}(수지·기흥·처인 84㎡ 중간값 비교, 11월 수지 10.7억·기흥 6.45억·처인 4.09억) + select 가산 +6. PC .env의 ANTHROPIC_API_KEY가 401(무효) → 로컬 수동 생성 실패, 클라우드는 무관.
- 12/28 오류 점검: ① GitHub 예약 실행이 하루 2번만 돌아 19시 글 누락 → post.yml cron '32,47 10-13' 추가 ② 21:34 따라잡기 글 때문에 22시 글이 3시간 간격에 막힘 → MIN_GAP_HOURS 3→2 ③ metrics 실패 8건은 토큰 교체 중이던 것(복구됨) ④ PC ANTHROPIC_API_KEY 401.
- 12/30 이틀 게시 0: GitHub 예약 실행이 저녁엔 거의 안 돌고 PC도 꺼짐(사용자: PC 잘 안 켬). gate.EARLY=15시: 15시 이후 첫 실행에서 1개 미리 확보, 22시 몫은 저녁 실행이 돌면. cron '17,42 6-9' 추가.
- 12/30 중복 게시(전세임대 Dhkj7EJB64r): 줄 선 실행이 요청 시점 SHA를 체크아웃 → post.yml checkout ref: main. 기록 저장 실패분 수동 보충(dup:20261230-jeonse). 사용자가 삭제 OK → API 삭제는 권한 없음(#10), 12/30 사용자가 앱에서 삭제 완료(기록 행은 오늘 2개 셈용으로 둠).
- 01/01 조회 정체 원인 = 후보 고갈: 클라우드는 용인 사이트·실거래 API가 해외 IP로 막혀 PC 캐시(36h)에 의존 → PC 꺼진 날 후보 0~1개, 돈 정보·gov24는 전부 사용/건너뜀. 12/31 22시·01/01 15시 '후보 약함'으로 비움. 수정: ① history.seen에서 apt: uid는 유사 제목 검사 제외(12월 비교 글이 11월 글과 비슷해 막혔음) ② 비교 글 가산 +9 ③ CACHE_HOURS 36→168. 01/01 22:55 12월 구 비교 게시(Dhp9TwAhIlC). 릴스 조회: 유축기 86, 구 비교(11월) 53, 판교 47, 전세 22.
- 01/01 사용자: "실거래 좀 그만 올려" → select.py에서 apt 후보 제외(다시 켜지 말 것).
- 01/02 사용자 캡처(toonttogi 제목 무기 5개) 반영: evolve.BAITS에 비밀·권위·숫자 추가 + 유형별 주의 문구(RULES), 안 써 본 유형은 1/2 확률로 탐색. views.md에서 유형별 조회 비교.
- 01/02 벤치마킹 zer0_act(댓글 98): 캡션 첫 줄 [저장] 말머리 + 끝에 팔로우 이유 4종 순환(quality.FOLLOW), 노란 띠 숫자는 원문 숫자면 허용. 다음 후보: 캐러셀 시험(릴스만 하던 것), 업로드 직후 1시간 댓글 답은 사용자 몫.
- 01/02 사용자: "점수 매긴다고 안 올리지 말고 알아서 올려" → ① 후보가 3개 미만이면 MIN_SCORE 없이 다시 순위 ② 모두 Skip(실익·심사 하한)이면 1등 후보를 strict=False로 한 번 더(사실 검수는 그대로). 시간대 비움(passed)은 후보가 정말 0개일 때만.
