# Supabase 연결 안내서

화면은 지금처럼 **GitHub Pages**에 두고, 가입·로그인·3D 다이빙 기록·관리자 메뉴의 데이터만 **Supabase**에 저장해요.
연결하면 공개 사이트에서도 로그인과 내 기록이 되고, 테스트 서버를 꺼도 기록이 남아요.

```
휴대폰 브라우저 ── GitHub Pages (index.html, dive.html, admin.html, backend.js)
        │
        └─ jeju_... 함수 부르기 ──→ Supabase
                                    ├─ jeju 스키마 (숨김): users · sessions · records · spots · admin_log
                                    └─ public.jeju_... 함수 10개: 요청마다 로그인과 관리자인지 다시 확인
```

## 1. 프로젝트 만들기 (5분)

1. https://supabase.com 에 GitHub 계정으로 가입해요.
2. **New project** → 이름 `jeju-sea-today`, 지역 **Northeast Asia (Seoul)**, 데이터베이스 비밀번호는 비밀번호 관리자에 저장해요.
   이 비밀번호는 앱에 넣지 않아요.

## 2. SQL 세 개 실행하기

대시보드 왼쪽 **SQL Editor** → **New query**에 파일 내용을 붙여 넣고 **Run** 해요. 순서대로 실행해요.

| 순서 | 파일 | 하는 일 |
|---|---|---|
| 1 | `1_schema.sql` | 표, 비밀번호 해시, 로그인, 기록, 관리자 함수를 만들어요. 여러 번 실행해도 괜찮아요 |
| 2 | `2_spots.sql` | 스팟 30곳을 넣어요 (`data/spots.json`으로 만든 파일) |
| 3 | `3_make_admin.sql` | **앱에서 먼저 가입한 뒤**, 그 아이디를 관리자로 정해요 |

> 실행할 때 "destructive operation" 경고가 나오면 내용을 확인하고 진행해요. `2_spots.sql`은 스팟 표를 비우고 다시 채워요.

## 3. 앱에 주소와 키 넣기

대시보드 **Project Settings → API Keys**에서 두 값을 복사해 `prototype_오늘의제주바다/supabase-config.js`에 넣어요.

```js
window.JEJU_SUPABASE = { url: 'https://abcd1234.supabase.co', key: 'sb_publishable_...' };
```

- **Publishable key**(`sb_publishable_…`)만 넣어요. 브라우저에 공개되는 걸 전제로 만든 키예요.
  예전 프로젝트라 publishable key가 없으면 `anon` 키(legacy)를 넣어도 돼요.
- ⚠ **secret key**(`sb_secret_…`)와 **service_role** 키는 절대 넣지 마세요. 표를 마음대로 읽고 쓸 수 있는 키예요.

같은 파일을 `site/app/`과 jeju-survey의 `app/`에도 복사한 뒤 GitHub에 올리면 공개 사이트에서 로그인이 돼요.
비워 두면 예전처럼 내 컴퓨터 테스트 서버(`test-server/server.py`)로 동작해요.

## 4. 관리자 정하기

1. 공개 사이트에서 평소처럼 가입해요. 누구나 '일반'으로 가입돼요.
2. `3_make_admin.sql`의 `여기에_아이디`를 그 아이디로 바꿔 SQL Editor에서 Run 해요.
3. 앱에서 다시 로그인하면 **🛠 관리자 메뉴**가 보여요.

관리자는 Supabase 대시보드(프로젝트 주인)에서만 정할 수 있어요. 가입 화면이나 브라우저 요청으로는 바꿀 수 없어요.

## 무엇이 어떻게 지켜지나요

| 약속 | 어떻게 |
|---|---|
| 남의 기록이 보이지 않아요 | 기록 함수가 로그인 표로 '나'를 찾고, 내 기록만 꺼내요. 남의 기록 id로 열면 "없다"고만 해요 |
| 비밀번호가 어디에도 보이지 않아요 | bcrypt 해시로만 저장하고, 어떤 함수도 해시를 돌려주지 않아요. 로그인 표도 해시로만 저장해요 |
| 가입으로 관리자를 만들 수 없어요 | 가입 함수는 아이디와 비밀번호만 받아요. `role`을 보내면 "그런 함수가 없다"며 막혀요 |
| 관리자 요청은 서버가 다시 확인해요 | `jeju_admin` 함수가 요청마다 표에서 관리자인지 다시 읽어요. 관리자에서 내리면 바로 막혀요 |
| 브라우저가 표를 직접 못 읽어요 | 표는 `jeju` 스키마에 숨기고 권한을 모두 뺐어요. RLS도 켜 두었어요 |
| 비밀번호를 계속 틀리면 | 같은 아이디로 5번 틀리면 5분 동안 막아요 |
| 기록을 너무 많이 보내면 | 한 사람 기록은 500개까지 저장해요 |

`admin.html`은 GitHub Pages에 있는 빈 껍데기라 누구나 열 수는 있어요. 하지만 관리자가 아니면 "관리자만 쓸 수 있어요"만 보이고,
회원·통계·스팟 자료는 서버가 보내지 않아요.

로그인 표는 이 브라우저의 localStorage에 30일 동안 남아요. 공용 컴퓨터에서는 다 쓴 뒤 로그아웃해 주세요.

## 관리자가 고친 스팟을 프로젝트 파일로 가져오기

앱은 Supabase의 스팟을 바로 읽어서, 관리자가 고치면 앱을 새로 열 때 바로 보여요.
GitHub의 `data/spots.json`과 숨비 대화창의 별명 자료까지 맞추려면 가끔 이렇게 내려받아요.

```powershell
python tools/pull_supabase_spots.py
```

반대로 `data/spots.json`을 직접 고쳤으면 `python tools/make_supabase_spots.py`로 `2_spots.sql`을 다시 만들어 Run 해요.
이때는 Supabase에서 고친 내용이 덮어써지니, 먼저 내려받아서 합쳐 주세요.

## 알아 둘 것 (무료 플랜)

- **1주일 동안 아무도 쓰지 않으면 프로젝트가 멈춰요.** 멈추기 약 1주일 전에 메일이 와요. 대시보드에 들어가면 다시 켜져요. 데이터는 90일 동안 되살릴 수 있어요.
- 데이터베이스 0.5GB, 무료 프로젝트 2개까지예요. 기록 하나가 1KB 안팎이라 수십만 개도 들어가요.
- 내 컴퓨터 테스트 서버의 연습 계정은 옮겨지지 않아요. Supabase에서 새로 가입해 주세요.
- 숨비 AI 대화(`/api/chat`, `/api/recommend`)는 Supabase와 상관없이 지금처럼 동작해요. 공개 사이트에서는 규칙으로 답해요.
