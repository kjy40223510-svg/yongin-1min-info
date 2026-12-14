---
name: instagram-agent
description: Operate the @yongin_1min_info Instagram pipeline in this repo — check whether today's posts went up, diagnose a missed or failed post, make a dry-run sample, post one now, tune theme/hook/content mix, pull reaction data, or prepare a read-only engagement list. Use whenever the user asks about this Instagram account (게시, 누락, 조회수, 테마, 훅, 지금 올려봐, 소통 목록), even without naming the skill.
---

# Instagram agent · 용인 1분정보

Reels go out up to 2 times a day (12:00, 20:30 KST; a slot is left empty and logged as `passed` when every candidate is weak — usefulness < 4 or critic < 65) from GitHub Actions (`.github/workflows/post.yml`, `gate.py`). The PC does not need to be on. Don't schedule anything on the PC, because that would post twice.

## Hard rules (never relax)
- **Facts only.** Every field needs verbatim source quotes, and every number must appear in those quotes (`quality.grounding`). A separate LLM check (`copywriter.verify`) must also pass. If it fails, don't post.
- **Official Graph API only** (`uploader.py`). Never use password login, unofficial APIs, or browser posting. Never type or store passwords or tokens: the user fills in `.env` and GitHub Secrets.
- **No automated likes, comments, follows or saves on other accounts.** For promotion, give a read-only list with comment drafts, and the user posts them by hand.
- **Pace limits:** 3 posts a day and a 3-hour gap. A `--force` post is excluded from the count. If `data/PAUSED.txt` exists, the API reported a policy or token problem. Find the cause before deleting it.
- **Paid or sponsored posts** must carry a "광고" or 유료 파트너십 label and are posted by hand, never through this pipeline.
- **Photos:** only use 공공누리 Type1 photos (cropping and overlays allowed) or Type3 photos (shown uncropped). Never use posters or other people's photos.
- **Claude usage is shared.** Cloud posting uses the same subscription (`CLAUDE_CODE_OAUTH_TOKEN`). Keep local dry runs few, because hitting the 5-hour limit blocks cloud posts.

## 1. "올라갔어?" / status
```bash
gh run list --workflow post.yml -L 10
git pull -q && python -c "import json;[print(r['at'][:16],r['status'],r.get('layout'),r.get('critic'),r['title'][:40],r.get('post_url','')) for r in json.load(open('data/posted_history.json',encoding='utf8'))[-10:]]"
```
A green run does **not** mean a post went up. Check for `posted` rows dated today. `gate.py final` fails the job 90 minutes after any missed slot.

## 2. Missed post → diagnose
`gh run view <id> --log | grep -E "편집장|건너뜀|검수|생성|업로드|ERROR|오늘 게시"`. Common causes:
- **Candidate pool empty** (all skipped): `python main.py run --list`. Evergreen sources (`culture`, `tour` spots, `money`) must always stay eligible in `select.rank`.
- **Claude usage limit** ("hit your 5-hour limit"): wait for the reset. A missed slot is then caught up by the hourly cron.
- **Fact check failing repeatedly**: read the `검수 반려` lines. Don't loosen the rules.
- **API error / PAUSED.txt**: token expired or a policy issue. Report it to the user.

## 3. Dry-run sample (no upload)
`python -X utf8 main.py run --dry-run [--source money|culture|tour|applyhome] [--uid <uid>]`
The output folder has `card_*.png`, `reel.mp4`, `caption.txt`, and `creative.json` (3 hook options, the pick, the reason, and the critic score). Look at a contact sheet of the cards plus reel frames at 0.2, 4 and 9 seconds before calling it done.

## 4. Post one now (user asked explicitly)
- Normal: `gh workflow run post.yml -f dry_run=false`. The dispatch default is a dry run.
- To bypass the 3-hour gap, add `-f force=true`, and say that you did.
- Alternatively, upload an already-verified dry-run output with `uploader.upload_reel`. Write `uploading` and then `posted` rows to history, then commit and push `data/posted_history.json`.

## 5. Theme v2 (see CHANGELOG_IG_THEME.md, benchmark/instagram/playbook_ig_theme.md)
- **Backgrounds:** paper #F2EFE8 or ink #111214, with one accent color per topic.
- **Layouts:** chosen by `render.layout_of`:
  - `edition`: default
  - `lineup`: culture and roundup
  - `guide`: tour, with photos
- **Templates:** `templates/card.html`, `reel.html`, `parts.html`, `themes.css`.
- **Critic:** `critic.py` scores 4×25 with a pass mark of 88. `CRITIC_ROUNDS=1` to save usage. Fact checks stay fail-closed. A critic miss still posts the best verified draft.

## 6. Content mix
- **Yongin first.** Sources live in `yongin1min/sources/`.
- **맛집·카페 bundles are paused** (`tour.FOOD=False`, user request 2026-12-07).
- **`money`:** nationwide tips framed as "용인 사람 돈 정보", **max 1 per 20 hours** (hard exclude in `select.rank`). They come from verified facts in the shorts2040 repo's `topics.json`. Never present them as a Yongin city program.
- **`editor.py`** picks the top 5 with one LLM call. `select.py` handles scoring, recency (20h window) and penalties.

## 7. Reaction data
```bash
python scripts/update_ig_theme_bench.py own     # read-only; never use uploader._call (it pauses posting on permission errors)
python scripts/update_ig_theme_bench.py report  # by layout / hook angle → benchmark/instagram/bench_report.md
```
Without the `instagram_business_manage_insights` permission, only likes and comments are available. Adding that permission in the Meta app (29398263993191815) unlocks reach, saves and views.

Views per post (API lacks insights permission): open `instagram.com/accounts/insights/content/?metric=views&timeframe=30` in Chrome (read-only), collect `{thumbnail id (_\d{15,}_ in img src): views}` while scrolling, match to `GET /{ig-user}/media?fields=thumbnail_url,caption` by the same id. Append findings + one change to `benchmark/instagram/views.md`. Do this about weekly; change one weight at a time.

## 8. Engagement list (promotion, manual)
- Use Chrome **read-only** on Yongin hashtags (`#용인맛집`, `#용인가볼만한곳`, `#용인아이랑` …).
- Pick 4–5 recent posts with few comments and write a genuine 1-line comment for each.
- The user clicks, likes and comments themselves.
- Keep it to about 10–15 accounts a day.

## 9. Threads
Threads cross-posts after each Instagram success (`threads.py`). A failure there never blocks Instagram. If you see "log in to www.threads.com and follow the instructions", the user must log in to threads.com once.

## 10. Copy & thumbnail rules (2026-12-09)
The reel hook is the feed thumbnail: dark background with one giant `highlight` (no spaces, 8 chars or fewer, number first). Copy follows the korean-humanizer rules: no 번역체, no comma after connective endings, no "A부터 B까지" ranges, no hype words. Hooks are specific, and the first line must pull the reader to the second. No clickbait. These rules are enforced in quality.py, copywriter.py and critic.py.

## 11. Top-reel bench refresh (do this whenever a session touches this account and refs.jsonl is more than 7 days old)
- Official Business Discovery and Hashtag APIs are NOT available: this app uses Instagram Login and gets error #10. Do not use scrapers (Bright Data, Apify, instagram-scraper skills). They violate Instagram ToS and risk suspension.
- Use Chrome **read-only**, at human scale:
  - Open `instagram.com/<account>/reels/` for local and info accounts such as yongin_holic, and Yongin hashtag pages.
  - Read tile view counts with JS (`a[href*="/reel/"]` innerText).
  - Open the top 4–5 reels and read the first caption line (`meta[property="og:title"]`).
- Append each reel to `benchmark/instagram/refs.jsonl` with `{url, account, pattern, hook, note, views}`. Commit it.
- `copywriter.bench_hooks()` feeds the top 8 hooks to the writer (structure only, never copy wording or facts), and the critic uses the top 5 as its bar.
- Skip ads and event posts as models for facts. Learn only the grammar, such as region callout, loss aversion, number stacking, and conditional hooks with timing.

## 12. Photo reels v3 (2026-12-11)
Every reel has photo backdrops: Tour Type1 photos first, else `assets/photo_pool.json` (CC0/PDM only, by topic + season, avoids photos used in the last 12 posts). Credit line says "참고 이미지 CC0". When a topic keeps reusing the same few photos or the season changes (spring/summer have no seasonal photos yet), add more CC0 photos: search Openverse (`license=cc0,pdm`), review a contact sheet visually, reject brand logos, famous foreign landmarks, alcohol, faces up close, then add to assets/photos + photo_pool.json. Compare `visual` styles in bench_report.md once 5+ posts each have insights.

## 13. Permission photos (2026-12-11)
`scripts/photo_permission.py` (add → dm → approve/decline/revoke → list). Claude finds pretty Yongin photos on Instagram read-only (Chrome), adds them as candidates, and prints DM drafts. **The user sends DMs by hand.** Never auto-DM: IG has no API for cold DMs, and browser automation risks a ban. When the user says someone agreed, run `approve N --file <photo>` (ask the user for the file the owner sent or saved). Approved photos go first in backdrops, with "사진 @acc(허락받아 사용)" on screen and "📷 @acc 님 사진" in the caption. On a take-down request, run `revoke N` immediately; the photo file is deleted and never used again. Never use a photo whose status isn't approved. Priority order: approved > Tour Type1 > PhotoKorea Yongin > CC0.

