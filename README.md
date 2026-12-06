# 용인시1분정보 (@yongin_1min_info)

수집 → 선별 → 카피 생성·검수 → HTML/CSS 카드 렌더링(1080x1350, 3장) → 인스타그램 업로드

## 최초 설정
메타 공식 API만 사용합니다. 비밀번호 로그인은 없습니다.
1. 인스타그램 앱에서 프로페셔널 계정(비즈니스 또는 크리에이터)으로 전환
2. developers.facebook.com 앱(Yongin 1min Info)을 비즈니스 포트폴리오에 연결
   → 이용 사례 > Instagram API > API setup with Unified login (권한: instagram_basic, instagram_content_publish)
3. Generate access tokens에서 계정 추가 → Instagram 테스터 초대 수락 → Generate token
   → 토큰은 `.env`의 `IG_ACCESS_TOKEN`, 계정 ID 숫자는 `IG_USER_ID`에 직접 입력
   (토큰 만료 기간은 발급 화면에서 확인. 만료되면 data/PAUSED.txt가 생기고 멈춤)
4. cloudinary.com 무료 가입 → Cloud name / API Key / API Secret을 `.env`에 입력
   (공식 API가 이미지를 공개 URL로만 받아서 필요. 게시 직후 삭제)

안전장치: 하루 최대 3건, 게시 간격 3시간, 권한·정책·한도 오류 시 `data/PAUSED.txt`를 남기고 자동 중단.
팔로우·좋아요·댓글·DM 자동화는 하지 않습니다.

## Threads 연결 (선택)
인스타 게시가 성공하면 같은 소식을 Threads(@yongin_1min_info)에도 올립니다. 공식 Threads API만 씁니다.
글은 검수를 통과한 카드 내용으로 따로 짜고(500자 이내, 주제 태그 1개), 표지 카드 1장을 붙입니다.
1. 휴대폰 Threads 앱에서 yongin_1min_info 인스타 계정으로 Threads 프로필 만들기 (공개 계정)
2. developers.facebook.com에서 새 앱 만들기 → 이용 사례 "Access the Threads API"
   (권한: threads_basic, threads_content_publish) → 역할 > Threads 테스터에 yongin_1min_info 추가
3. Threads 앱 설정 > 계정 > 웹사이트 권한 > 초대에서 수락
4. 이용 사례 설정의 User Token Generator로 장기 토큰 발급 → `.env`의 `THREADS_ACCESS_TOKEN`에 직접 입력
5. `main.py threads check` 로 연결 확인 → `set_secrets.ps1` 실행 (GitHub Secrets 등록)

토큰은 60일 유효. 50일쯤 `main.py threads refresh` 후 `set_secrets.ps1`을 다시 실행하세요
(만료 7일 전부터 GitHub에서 실패 알림). Threads 오류는 인스타 게시에 영향이 없고,
권한·정책 오류면 `data/THREADS_PAUSED.txt`가 생겨 Threads만 멈춥니다.
```
%PY% main.py threads check                          연결 확인
%PY% main.py threads post --out output\<폴더> --dry-run   Threads 글 미리보기
%PY% main.py threads post --out output\<폴더>       이미 인스타에 올린 글을 Threads에 수동 게시
```

## 실행
```
set PY=.venv\Scripts\python.exe -X utf8
%PY% main.py run --list                      후보 목록
%PY% main.py run --dry-run                   생성만 (output/ 폴더)
%PY% main.py run --theme benefit --limit 1   테마 지정 업로드
%PY% main.py run --source yuc suji           소스 지정
%PY% main.py run --uid <uid> --content x.json  소식과 카피를 직접 지정
```
테마: magazine(정책·교통) / benefit(혜택·행사) / estate(부동산)
종료 코드: 0 정상(새 소식 없음 포함), 1 실패, 2 설정 부족·간격 제한·API 오류

## 구조
- `yongin1min/sources/` 소스 어댑터. 새 소스는 `Source` 상속 후 `__init__.py`에 등록
- `yongin1min/select.py` 유용도 점수, 제외 키워드, 테마 매칭
- `yongin1min/copywriter.py` 페르소나. `ANTHROPIC_API_KEY`가 없으면 claude CLI 사용
- `yongin1min/quality.py` 항목별 원문 인용·숫자 대조, 금지 표현 검수. 이후 copywriter.verify의 독립 사실 확인까지 통과해야 게시
- `templates/` 카드 HTML과 3가지 테마 CSS
- `data/posted_history.json` (GitHub에 커밋됨) 중복 방지 (같은 글 + 비슷한 제목)

업로드 도중 오류가 나면 중복 게시를 막기 위해 `uploading` 상태로 남고 다시 시도하지 않습니다.
실제로 안 올라간 것을 확인한 뒤 그 행을 지우면 다시 올릴 수 있습니다.

청약홈·LH·공연 달력은 키 없이 공개 페이지에서 수집합니다.
