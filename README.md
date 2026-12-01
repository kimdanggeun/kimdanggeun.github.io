# 🥕 김당근 미식 — 미식 지도 & 맛집 검색기

전국 5,000여 곳을 모은 미식 지도. 상호명·동네·메뉴·태그를 **초성까지** 실시간 검색하고,
취향 학습형 **무한 발굴**로 끝없이 새 맛집을 찾습니다.

- 라이브: https://kimdanggeun.github.io/ (저장소 `kimdanggeun/kimdanggeun.github.io`, 공개, main/root, `.nojekyll`)
- 옛 주소: https://kimkamatune.github.io/food/ (그대로 보존)

## 화면에서 보이는 것
- 🍽️ **대표메뉴 · 가격** — 가게마다 확인된 메뉴와 가격(예: `라자냐 13,900 · 뽀모도로 9,900 (2026.11 기준)`)
- 💰 **가격대** — 메뉴를 못 찾은 곳은 '가격대 보통/저렴' 같은 표기
- 🕒 영업시간 · ⭐ 평점 · 📝 메모 · ✅ 확인 근거 · `정보 확인 YYYY-MM-DD`
- 🔀 **기본 정렬 = 랜덤 추천** — 새로고침할 때마다 순서가 섞여 뒷쪽 가게도 앞에 온다. `🔀 다시 섞기` 버튼으로 바로 다시 섞고, `이름순(가나다)·지역순` 은 정렬 메뉴에 따로 있다
- 📍 **내 주변 반경** — 현재 위치를 받아 `5km·10km·20km` 안의 맛집만 보기(하버사인 계산). 카드에 `🧭 내 위치에서 2.3km` 표시, 정렬에 `내 주변 가까운 순`
- ♾️ **분류 칩은 ♾️ 뷔페·리필이 맨 앞**
- 🗺️ 네이버지도 / 🌍 구글지도 바로가기, 가봄 표시 · 별점(브라우저 localStorage에만 저장)
- 💬 **한줄 댓글은 서버(Supabase)에 영구 저장** — 누구나 읽고 쓸 수 있고, 내가 쓴 댓글만 이 기기에서 지울 수 있다(기기 토큰 대조). 검색창이 가게명·메뉴·태그뿐 아니라 **댓글 내용·닉네임**까지 찾는다(`💬 댓글 포함 검색`, 기본 켜짐). 이 기기에 남은 옛 localStorage 댓글은 📱로 보이며 상단 배너에서 서버로 옮길 수 있다
- 📊 **방문자 통계(숨김)** — 주소 끝 `?stats=1` 또는 제목을 다섯 번 누르면 열리고, 관리자 비밀번호가 맞아야만 서버가 값을 준다. 오늘·어제·최근 7일·누적 방문자와 조회수, 인기 댓글을 본다. 방문 수는 브라우저가 만든 임의 토큰으로만 세고 IP·실명은 저장하지 않는다

## 데이터 구조
```
data/places.json        지도 리스트(전수) — 신규 발굴분 포함
data/new-places.json    발굴·신상 맛집(2025~26 오픈)
data/dropped.json       지운 곳(폐업·종료) — 여기 있으면 어떤 소스에서 다시 들어와도 빌드가 뺀다
data/naver-folders.json 네이버지도 공유 즐겨찾기 폴더 목록 — **공유 id 라서 저장소에는 두지 않는다(.gitignore)**.
                        실제 파일은 저장소 밖 `work/kimdanggeun-naver/folders.json` 에 있고,
                        `scripts/fetch_naver.py` 가 그걸 먼저 찾는다(없으면 이 파일).
data/geo-cache.json     주소→좌표 지오코딩 캐시(반경 조회용)
data/dc-rid.json        가게 ↔ 다이닝코드 rid 캐시
data/dc-menu.json       다이닝코드에서 읽은 메뉴 캐시
data/dc-notfound.json   다이닝코드에서 못 찾은 가게(재조회 방지)
data/discover-cursor.json  지역×키워드 검색 진행 위치
data/last-run.json      마지막 자동 갱신 결과 요약
data/verify.json        (선택) 확인 오버라이드
```
공통 필드: `n` 상호 · `c` 분류 · `a` 주소 · `r` 구/시 · `m` 메모 · `p` 대표메뉴+가격 · `pl` 가격대 ·
`hours` 영업시간 · `rating` 평점 · `v` 확인일 · `nw` 신상 오픈 시기 · `src` 출처 · `fine`/`oma`/`mi` 태그 ·
`lat`/`lon` 좌표(반경 조회용, 전 항목 보유)

## 매일 자동 갱신

### 방법 1 — GitHub Actions (권장, 클라우드 러너)
`.github/workflows/daily-update.yml` — **매일 06:00 KST**(`cron: '0 21 * * *'`), 수동 `workflow_dispatch` 지원.

> ⚠️ 이 저장소는 Pickle 앱에 `workflows` 권한이 없어 앱이 이 파일을 올릴 수 없습니다(거부 메시지: `refusing to allow a GitHub App to create or update workflow … without workflows permission`).
> 아래 한 번만 해 주면 됩니다.
> 1. https://github.com/kimdanggeun/kimdanggeun.github.io/new/main/.github/workflows → 파일 이름 `daily-update.yml`
> 2. 저장소의 `docs/workflows/daily-update.yml` 내용 복사 → 붙여넣기 → Commit
> 3. Actions 탭에서 `김당근 미식 · 매일 데이터 갱신` → Run workflow

### 방법 2 — Pickle 예약 작업 (권한 없이도 동작)
Pickle 쪽 예약 작업(`🌅 김당근 미식 데이터 갱신`)이 매일 06:10 KST에 같은 스크립트를 돌리고 결과를 커밋·푸시합니다.
두 방법이 모두 켜져 있으면 `data/last-run.json`의 마지막 실행 시각을 보고 한쪽은 건너뜁니다(`--if-stale 6`).

### 두 러너가 하는 일 (동일)

0. **네이버지도 즐겨찾기 재동기화** `scripts/fetch_naver.py` — 사용자가 네이버지도에 저장한 공유 폴더 8개를 다시 읽어,
   그 뒤에 새로 저장한 곳을 `places.json` 에 넣고 좌표·주소·분류를 최신으로 맞춘다.
   (2026-11-26 스냅샷 이후 저장한 `삼환소한마리` 등이 사이트에 안 들어오던 문제를 고친 것)
1. **신규 발굴** `scripts/fetch_new.py` — 다이닝코드 검색 API 로 `지역(78) × 키워드(69)` 조합을 이어서 훑어
   상호·주소·분류·평점이 확인된 곳만 추가. 프랜차이즈·비음식점 제외, 상호(지점 접미사 제거)+도로명+번지로 중복 제거.
2. **대표메뉴·가격** `scripts/fetch_menus.py` — 가게별 다이닝코드 상세(JSON-LD `hasMenu`)에서 실제 메뉴·가격·영업시간을 읽어 채움.
   이름+구(시)가 맞는 가게만 인정(동명이인 오매칭 방지). 막히면(빈 응답) 스스로 멈추고 다음 실행으로 미룸.
3. **확인일 정리** — `v`가 1년을 넘은 항목은 데이터에서 제거(사이트도 같은 기준으로 거름).
4. **좌표 채우기** `scripts/geocode.py` — 좌표가 없는 항목만 주소로 지오코딩(`maps geocode`, 캐시 `data/geo-cache.json`).
   반경(내 주변) 조회에 쓰인다. `maps` 명령이 없는 러너에서는 스스로 건너뛴다.
5. **재빌드 · 검사 · 커밋** — `scripts/build.py` → `scripts/check.py`(문법·개인정보·삭제 반영) → 자동 커밋·푸시.

## 빌드 (손으로)
```bash
python3 scripts/build.py        # data/*.json + template.html → index.html
python3 scripts/check.py        # ESprima 문법 검사 + 개인정보 0건 + 삭제 반영 확인
python3 scripts/daily_update.py # 발굴·메뉴·정리·재빌드를 한 번에 (Actions가 돌리는 것과 동일)
python3 scripts/fetch_naver.py  # 네이버지도 공유 즐겨찾기 재동기화만
python3 scripts/geocode.py      # 좌표 없는 항목만 지오코딩
python3 scripts/test_ui.py      # QuickJS 가짜 DOM 으로 정렬·반경·칩 순서 검사
python3 scripts/fetch_menus.py --limit 300   # 대표메뉴만 따로 채울 때
python3 scripts/fetch_new.py --limit 300 --queries 200
```

## 지운 곳 / 다시 넣지 않기
`data/dropped.json`에 `{"n": 상호, "a": 주소, "why": 이유, "at": 날짜}`를 적으면
데이터에서 빠지고, 이후 자동 수집에서도 같은 이름은 다시 들어오지 않는다.
(예: `뚜레쥬르 강남직영점` — 2026-11-27 무한리필 빵뷔페 종료로 삭제)

## 서버(Supabase) 댓글·방문자 통계

같은 Supabase 프로젝트(`kimpree-platform`)에 **김당근 미식 전용 객체만** 추가했다. 기존 테이블은 건드리지 않았다.

- 스키마: `supabase/2026-12-02-danggeun-comments-visits.sql` (2026-12-02 Management API로 적용)
- 테이블
  - `danggeun_comments` — `place_id, place_name, nickname(≤20), content(≤200), device, created_at`. RLS: 누구나 SELECT/INSERT(길이·빈 문자열·`< >` 금지), 기기당 10분 10건/하루 60건 제한 트리거. 남의 댓글 삭제 불가
  - `danggeun_visits` — `(day, vid)` 1행, `views` 누적. 직접 접근 권한 없음(RPC 전용)
  - `danggeun_admin_secret` / `danggeun_admin_attempt` — 관리자 키는 SHA-256 해시만, 15분에 실패 30회면 차단
- RPC
  - `record_danggeun_visit(p_vid)` — 브라우저당 하루 1회 호출(anon 실행 가능)
  - `delete_danggeun_comment(p_id, p_device)` — 그 기기 토큰과 일치하는 행만 삭제
  - `get_danggeun_visit_stats(p_key)` — 키가 맞아야만 JSON 반환(틀리면 28000 예외)
- 프런트는 공개(publishable) 키만 쓴다. 통계 비밀번호는 저장소에 없고 DB 해시로만 존재한다. 비밀번호는 `work/kimdanggeun-secrets/admin_passcode.txt`(저장소 밖)에 두고, 바꾸려면 위 SQL의 `danggeun_admin_secret` upsert 부분을 다시 실행한다.

## 그 밖에
- 🆕 신상 맛집(2025~26) · 🕓 확인일(`v`) 기준 1년 지난 항목 자동 제외
- 🗺️ 네이버지도는 '상호명+구/시'로만 검색(주소를 붙이면 업체를 못 찾는 문제 회피)
- 별점·댓글·가봄·취향 학습은 브라우저(localStorage)에만 저장
