# 오늘의 제주 바다 — 이어서 작업하는 클로드에게

이 파일은 다른 클로드 계정에서 작업을 이어받을 때 읽는 인수인계 문서예요. (마지막 정리: 2026-12-23)

## 1. 사용자와 프로젝트
- 만든 사람: 황학규. 제주에서 스쿠버다이빙을 취미로 해요. 제주 콘텐츠 AI 부트캠프 3기.
- 서비스: 체험다이빙·펀다이빙 하는 사람에게 **내 경험과 오늘 바다에 맞는 포인트와 이유**를 알려 주는 모바일 웹 앱. 해녀 캐릭터 이름은 **숨비 삼촌**.
- 지금 상태: 앱, 배포, 최종 발표 자료까지 모두 완성. 자세한 기획은 `docs/기획서.md`, 작업 기록은 `README.md`.

## 2. 꼭 지킬 것 (사용자가 정한 규칙)
- **한국어 해요체**로, 쉬운 말로 답해요. 작업이 끝나면 한 일과 결과를 정리해 줘요.
- **돈이 나가면 안 돼요.** Vercel Hobby, Supabase Free, GitHub Free만 써요. 카드 등록, 유료 체험, 업그레이드는 하지 않아요.
- 중요한 개인정보만 없으면 **묻지 않고 바로 커밋하고 푸시**해요. 올리기 전에 바뀐 내용에서 이메일, 전화번호, 비밀 키, 토큰, 비밀번호를 검사해요.
- 커밋 메시지는 한국어로 써요.
- 비밀번호와 인증 코드는 사용자가 직접 입력해요. 묻지도, 대신 넣지도 않아요.
- 화면 코드에는 Supabase **publishable 키만** 넣어요. `sb_secret_`와 `service_role` 키는 절대 넣지 않아요.
- 올리지 않는 것: `.env*`, `.vercel/`, `test-server/private/`, `.claude/launch.json`.
- 프로그램 설치는 이름·출처·이유를 알려 주고 허락받은 뒤에 해요.
- 안전 판단(들어가도 되는지)은 AI가 아니라 **정해진 규칙**이 해요. 모르는 값은 지어내지 않고 '확인 필요'로 둬요.

## 3. 주소
| 무엇 | 주소 |
|---|---|
| 저장소 (작업하는 곳) | https://github.com/a034243-source/jeju-sea-today |
| 공개용 사본 저장소 | https://github.com/a034243-source/jeju-survey |
| 프로젝트 (Vercel) | https://jeju-sea-today.vercel.app (`/app`은 앱으로 이동) |
| 발표 슬라이드 | https://a034243-source.github.io/jeju-sea-today/pitch.html |
| 발표 대본 (휴대폰용) | https://jeju-sea-today.vercel.app/pitch-script.html |

## 4. 파일 지도
- `prototype_오늘의제주바다/`: 앱 원본. `index.html` 첫 화면, `dive.html` 3D, `chat.js` 숨비에게 묻기, `taste.js` 취향 찾기, `account.js`·`backend.js` 로그인과 기록, `admin.html` 관리자, `supabase-config.js` 연결 주소
- `data/`: 스팟 30곳(`spots.json`), 대화 데이터(`chat-spots.json`)
- `supabase/`: 데이터베이스 SQL과 안내서(`README.md`)
- `landing.html`: 소개 페이지 · `test-server/`: 내 컴퓨터 시험용 서버
- 발표: `pitch.html`(슬라이드), `video/demo.mp4`(영상), `pitch-script.html`·`docs/발표대본.md`·`docs/발표대본.pdf`(대본), `발표링크_황학규.pdf`(제출 양식)

### 같이 고쳐야 하는 사본
- **앱 3곳은 늘 같아야 해요:** `prototype_오늘의제주바다/` = `site/app/` = jeju-survey의 `app/` (`screenshots/`는 원본에만 있어요)
- **기획서 3곳:** `docs/기획서.md`, `site/docs/기획서.md`, jeju-survey의 `docs/기획서.md`. 내용은 같고 링크 주소만 달라요.
- **대본 3개는 문장이 같아야 해요:** `pitch-script.html`, `docs/발표대본.md`, `docs/발표대본.pdf`(PDF는 `pitch-script.html`을 인쇄해서 만들어요)

## 5. 올리는 방법
1. GitHub: 커밋하고 `git push`. GitHub Pages는 저절로 바뀌어요.
2. Vercel: GitHub과 **연결되어 있어서**(2026-12-23) `main`에 푸시하면 저절로 배포돼요. 저절로 안 될 때만 이 폴더에서 직접 실행해요.
   ```
   npx --yes vercel@latest deploy --prod --yes --scope jeju-sea-today
   ```
   새 컴퓨터라면 먼저 `npx vercel@latest login`(사용자가 직접 승인)과 `npx vercel@latest link --scope jeju-sea-today --project jeju-sea-today`가 필요해요. 새 프로젝트를 만들지 말고 있는 것에 연결해요.
3. 배포한 뒤 주소가 열리는지, `.env.local`이 404인지 확인해요.

미리보기: 이 폴더에서 `python -m http.server 8765 --bind 127.0.0.1` → http://localhost:8765

## 6. 데이터베이스 (Supabase, 서울, 무료)
- 표는 숨겨진 `jeju` 스키마에 있고, 화면은 `public.jeju_*` 함수로만 접근해요.
- 관리자 계정은 아직 정하지 않았어요. 앱에서 가입한 뒤 `supabase/3_make_admin.sql`로 정해요.

## 7. 발표 (확정한 구성)
- 순서: 직접 발표(인사 → 만든 이유 → 캐릭터) → 영상 1분 35초 → 직접 마무리. 컴퓨터 목소리로 재면 약 2분 40초예요.
- 대본 문장은 **사용자가 직접 쓴 것**이라 부탁받지 않으면 바꾸지 않아요.
- 슬라이드: →로 진행, 영상 장에서 스페이스는 멈춤/재생, Home은 처음으로. 예전 4·5·6장은 예비로 남겨 두어 →로는 건너뛰고, 주소 끝 `#5`~`#7`로 열어요.
- 영상 앞부분의 기능 소개를 빼자는 제안은 사용자가 **그대로 두기로** 했어요.
- 영상을 다시 만들 때: FFmpeg와 edge-tts(둘 다 무료)가 필요해요. 장면 그림은 `video/scenes/`에 있고, 문장과 목소리는 `tools/make_video.py`에서 고쳐요.
  ```
  python -X utf8 tools/make_video.py video/scenes video/demo.mp4 <ffmpeg의 bin 폴더>
  ```
  만들면 생기는 `video/scenes/build/`는 임시 파일이라 올리지 않아요.

## 8. 남은 일 (부탁받으면 해요. 먼저 시작하지 않아요)
- 실제 다이버와 강사에게 확인받기: 스팟 난이도·수심, 대화 데이터의 '확인 필요' 13개
- 사용 테스트 3~5명, 다이버용 설문
- 관리자 계정 정하기
- 대화창과 취향 추천에 실제 AI 연결하기 (지금 공개된 앱은 정해진 자료와 규칙으로 답해요. 무료 조건을 먼저 확인해요)
- 전체 목록은 `docs/기획서.md`의 다음 단계에 있어요.
