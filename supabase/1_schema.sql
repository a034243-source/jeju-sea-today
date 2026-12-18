-- 오늘의 제주 바다 · Supabase 설정 1/3: 표와 규칙
-- Supabase 대시보드 → SQL Editor에 이 파일 전체를 붙여 넣고 Run 해요. 여러 번 실행해도 괜찮아요.
--
-- 지키는 약속 (내 컴퓨터 테스트 서버 test-server/accounts.py·admin.py와 같아요)
--   · 가입자·기록·스팟 표는 jeju 스키마에 숨겨 둬요. 브라우저(anon)는 표를 직접 읽거나 쓸 수 없어요.
--   · 브라우저는 public.jeju_... 함수만 부를 수 있고, 함수가 안에서 로그인과 관리자인지를 매번 다시 확인해요.
--   · 비밀번호는 bcrypt 해시로만 저장해요. 어떤 함수도 해시를 돌려주지 않아요.
--   · 가입하면 늘 '일반(user)'이에요. 관리자는 3_make_admin.sql로 대시보드에서만 정해요.

create schema if not exists extensions;
create extension if not exists pgcrypto with schema extensions;
create schema if not exists jeju;
revoke all on schema jeju from public;
revoke all on schema jeju from anon, authenticated;

-- ---------- 표 ----------
create table if not exists jeju.users(
  id       text primary key default 'u_' || encode(extensions.gen_random_bytes(4), 'hex'),
  username text not null,
  pw_hash  text not null,                                   -- bcrypt. 원문은 어디에도 없어요
  role     text not null default 'user' check (role in ('user', 'admin')),
  created  timestamptz not null default now());
create unique index if not exists users_username on jeju.users (lower(username));

create table if not exists jeju.sessions(                   -- 로그인 표. 표 원문이 아니라 해시만 저장해요
  token_hash text primary key,
  user_id    text not null references jeju.users(id) on delete cascade,
  expires    timestamptz not null);

create table if not exists jeju.login_fails(name text not null, at timestamptz not null default now());
create index if not exists login_fails_name on jeju.login_fails (name, at);

create table if not exists jeju.records(                    -- 3D 다이빙 기록
  id      text primary key default 'r_' || encode(extensions.gen_random_bytes(4), 'hex'),
  user_id text not null references jeju.users(id) on delete cascade,
  saved   timestamptz not null default now(),
  data    jsonb not null);
create index if not exists records_user on jeju.records (user_id, saved desc);

create table if not exists jeju.spots(                      -- 서비스 데이터: 스팟 (2_spots.sql로 채워요)
  id   text primary key,
  pos  int not null,
  data jsonb not null);

create table if not exists jeju.admin_log(
  n      bigserial primary key,
  time   timestamptz not null default now(),
  admin  text not null,
  action text not null,
  spot   text not null,
  name   text not null,
  fields jsonb not null);

alter table jeju.users enable row level security;           -- 규칙이 없으니 함수 말고는 아무도 못 봐요
alter table jeju.sessions enable row level security;
alter table jeju.login_fails enable row level security;
alter table jeju.records enable row level security;
alter table jeju.spots enable row level security;
alter table jeju.admin_log enable row level security;

-- ---------- 작은 도구 ----------
create or replace function jeju.fail(code int, msg text) returns void language plpgsql as $$
begin raise exception using errcode = 'JJ' || code, message = msg; end $$;

create or replace function jeju.err(code int, msg text) returns jsonb language sql immutable as $$
  select jsonb_build_object('error', msg, 'status', code) $$;

create or replace function jeju.is(v jsonb, t text) returns boolean language sql immutable as $$
  select coalesce(jsonb_typeof(v), '') = t $$;

create or replace function jeju.kst(t timestamptz) returns text language sql immutable as $$
  select to_char(t at time zone 'Asia/Seoul', 'YYYY-MM-DD"T"HH24:MI:SS') $$;

-- 비밀번호: sha256으로 길이를 맞춘 뒤 bcrypt (bcrypt는 72바이트까지만 보거든요)
create or replace function jeju.pw_hash(p text) returns text language sql volatile as $$
  select extensions.crypt(encode(extensions.digest(p, 'sha256'), 'hex'), extensions.gen_salt('bf', 10)) $$;

create or replace function jeju.pw_ok(p text, stored text) returns boolean language sql stable as $$
  select extensions.crypt(encode(extensions.digest(p, 'sha256'), 'hex'), stored) = stored $$;

create or replace function jeju.creds(u text, p text) returns void language plpgsql as $$
begin
  if u is null or u !~ '^[A-Za-z0-9_]{4,20}$' then perform jeju.fail(400, '아이디는 영문, 숫자, _ 로 4~20자예요'); end if;
  if p is null or char_length(p) not between 8 and 64 then perform jeju.fail(400, '비밀번호는 8~64자예요'); end if;
end $$;

create or replace function jeju.who(p_token text) returns jeju.users language sql stable as $$
  select u.* from jeju.sessions s join jeju.users u on u.id = s.user_id
  where s.token_hash = encode(extensions.digest(coalesce(p_token, ''), 'sha256'), 'hex') and s.expires > now() $$;

create or replace function jeju.public_user(u jeju.users) returns jsonb language sql immutable as $$
  select jsonb_build_object('username', u.username, 'role', u.role) $$;      -- 해시는 절대 넣지 않아요

create or replace function jeju.new_session(u jeju.users) returns jsonb language plpgsql as $$
declare t text := encode(extensions.gen_random_bytes(32), 'hex');
begin
  delete from jeju.sessions where expires < now();
  insert into jeju.sessions values (encode(extensions.digest(t, 'sha256'), 'hex'), u.id, now() + interval '30 days');
  return jeju.public_user(u) || jsonb_build_object('token', t);
end $$;

-- ---------- 기록 검사 (accounts.py clean_record와 같아요) ----------
create or replace function jeju.num(v jsonb, lo numeric, hi numeric) returns numeric language plpgsql as $$
begin
  if not jeju.is(v, 'number') then perform jeju.fail(400, '숫자 값이 이상해요'); end if;
  return round(least(hi, greatest(lo, (v #>> '{}')::numeric)), 1);
end $$;

create or replace function jeju.words(v jsonb, n int default 40, size int default 20) returns jsonb language sql immutable as $$
  select coalesce(jsonb_agg(left(x #>> '{}', size) order by i), '[]'::jsonb)
  from jsonb_array_elements(case when jeju.is(v, 'array') then v else '[]'::jsonb end) with ordinality as t(x, i)
  where i <= n and jeju.is(x, 'string') and regexp_replace(x #>> '{}', '^\s+|\s+$', '', 'g') <> '' $$;

create or replace function jeju.clean_record(b jsonb) returns jsonb language plpgsql as $$
declare pt jsonb := b -> 'point'; sea jsonb := b -> 'sea'; tr jsonb := b -> 'trash'; byin jsonb; byout jsonb := '{}'; e record;
begin
  if not (jeju.is(b, 'object') and jeju.is(pt, 'object') and jeju.is(sea, 'object') and jeju.is(tr, 'object')
          and pt ? 'id' and pt ? 'name') then
    perform jeju.fail(400, '기록 모양이 약속과 달라요');
  end if;
  if coalesce(b ->> 'lv', '') not in ('intro', 'ow', 'aow') or coalesce(b ->> 'result', '') not in ('great', 'ok', 'emergency') then
    perform jeju.fail(400, '경험이나 결과 값이 이상해요');
  end if;
  byin := tr -> 'by';
  if byin is null or byin in ('null', 'false', '{}', '[]', '""', '0') then byin := '{}';
  elsif not jeju.is(byin, 'object') then perform jeju.fail(400, '기록 모양이 약속과 달라요');
  end if;
  for e in select key, value from jsonb_each(byin) limit 10 loop
    byout := byout || jsonb_build_object(left(e.key, 10), trunc(jeju.num(e.value, 0, 999)));
  end loop;
  return jsonb_build_object(
    'point', jsonb_build_object('id', left(pt ->> 'id', 20), 'sub', left(coalesce(pt ->> 'sub', ''), 20), 'name', left(pt ->> 'name', 30)),
    'lv', b ->> 'lv',
    'sea', jsonb_build_object('mode', case when sea ->> 'mode' = 'live' then 'live' else 'demo' end,
                              'sst', jeju.num(sea -> 'sst', 0, 35), 'vis', jeju.num(sea -> 'vis', 0, 60)),
    'result', b ->> 'result',
    'maxDepth', jeju.num(b -> 'maxDepth', 0, 100), 'diveTime', trunc(jeju.num(b -> 'diveTime', 0, 7200)),
    'airLeft', trunc(jeju.num(b -> 'airLeft', 0, 300)),
    'safetyStop', coalesce(b -> 'safetyStop' = 'true'::jsonb, false), 'fastAscent', trunc(jeju.num(b -> 'fastAscent', 0, 99)),
    'quests', jeju.words(b -> 'quests', 20), 'species', jeju.words(b -> 'species'), 'landmarks', jeju.words(b -> 'landmarks'),
    'trash', jsonb_build_object('total', trunc(jeju.num(tr -> 'total', 0, 999)), 'by', byout));
end $$;

create or replace function jeju.rec_out(r jeju.records) returns jsonb language sql immutable as $$
  select r.data || jsonb_build_object('id', r.id, 'saved', jeju.kst(r.saved)) $$;

create or replace function jeju.records_of(uid text) returns jsonb language sql stable as $$
  select coalesce(jsonb_agg(jeju.rec_out(r) order by r.saved desc, r.id), '[]'::jsonb) from jeju.records r where r.user_id = uid $$;

-- ---------- 관리자: 회원과 통계 (admin.py와 같아요) ----------
create or replace function jeju.members() returns jsonb language sql stable as $$
  select coalesce(jsonb_agg(jsonb_build_object('id', id, 'username', username, 'role', role, 'created', jeju.kst(created),
                                               'records', n, 'last', jeju.kst(last)) order by created desc), '[]'::jsonb)
  from (select u.id, u.username, u.role, u.created, count(r.id) n, max(r.saved) last
        from jeju.users u left join jeju.records r on r.user_id = u.id group by u.id) t $$;      -- pw_hash는 고르지 않아요

create or replace function jeju.counts(xs text[], lim int default null) returns jsonb language sql immutable as $$
  select coalesce(jsonb_agg(jsonb_build_array(k, c) order by c desc, k), '[]'::jsonb)
  from (select k, count(*) c from unnest(xs) k group by k order by c desc, k limit lim) t $$;

create or replace function jeju.stats() returns jsonb language sql stable as $$
  with r as (select user_id, saved, data d from jeju.records),
       n as (select count(*) c from r)
  select jsonb_build_object(
    'members', jsonb_build_object('total', (select count(*) from jeju.users),
                                  'admin', (select count(*) from jeju.users where role = 'admin'),
                                  'withRecords', (select count(distinct user_id) from r)),
    'records', (select c from n),
    'great', (select coalesce(round(100.0 * count(*) filter (where d ->> 'result' = 'great') / nullif(count(*), 0)), 0) from r),
    'emergency', (select coalesce(round(100.0 * count(*) filter (where d ->> 'result' = 'emergency') / nullif(count(*), 0)), 0) from r),
    'safetyStop', (select coalesce(round(100.0 * count(*) filter (where (d ->> 'safetyStop')::boolean) / nullif(count(*), 0)), 0) from r),
    'fastAscent', (select coalesce(round(100.0 * count(*) filter (where (d ->> 'fastAscent')::numeric > 0) / nullif(count(*), 0)), 0) from r),
    'avgDepth', coalesce((select round(avg((d ->> 'maxDepth')::numeric), 1) from r), 0),
    'avgTime',  coalesce((select round(avg((d ->> 'diveTime')::numeric)) from r), 0),
    'byPoint',  jeju.counts(array(select d #>> '{point,name}' from r)),
    'byLevel',  jeju.counts(array(select d ->> 'lv' from r)),
    'fastByPoint', jeju.counts(array(select d #>> '{point,name}' from r where (d ->> 'fastAscent')::numeric > 0)),
    'species',  jeju.counts(array(select s from r, jsonb_array_elements_text(d -> 'species') s), 10),
    'trash', jsonb_build_object(
       'total', coalesce((select sum((d #>> '{trash,total}')::numeric) from r), 0),
       'by', (select coalesce(jsonb_agg(jsonb_build_array(k, v) order by v desc, k), '[]'::jsonb)
              from (select e.key k, sum(e.value::numeric) v from r, jsonb_each_text(d #> '{trash,by}') e group by e.key) t)),
    'byDay', (select coalesce(jsonb_agg(jsonb_build_array(k, c) order by k), '[]'::jsonb)
              from (select left(jeju.kst(saved), 10) k, count(*) c from r group by 1 order by 1 desc limit 14) t))
$$;

-- ---------- 관리자: 서비스 데이터인 스팟 (admin.py clean_spot·change_spots와 같아요) ----------
create or replace function jeju.spot_options() returns jsonb language sql immutable as $$
  select jsonb_build_object(
    'area', jsonb_build_array('서귀포', '남서쪽', '서쪽', '북쪽', '동쪽'),
    'level', jsonb_build_array('입문', '초급', '중급', '상급'),
    'entry', jsonb_build_array('보트', '비치'),
    'rain', jsonb_build_array('가능', '조건부', '비추천'),
    'mood', jsonb_build_array('화려한', '웅장한', '사진 명소', '신비로운', '모험', '햇살', '고요한', '편안한', '탁 트인', '아기자기한', '밤바다'),
    'check', jsonb_build_object('level', '난이도', 'rain', '비 오는 날', 'depth', '수심', 'entry', '입수 방법', 'intro', '한 줄 소개',
                                'terrain', '지형', 'note', '알아 둘 것', 'open', '지금 이용할 수 있는지')) $$;

create or replace function jeju.spots_rev() returns text language sql stable as $$
  select left(md5(coalesce((select jsonb_agg(data order by pos) from jeju.spots), '[]'::jsonb)::text), 12) $$;

create or replace function jeju.spots_list() returns jsonb language sql stable as $$
  select coalesce(jsonb_agg(data order by pos), '[]'::jsonb) from jeju.spots $$;

create or replace function jeju.spots_view() returns jsonb language sql stable as $$
  select jsonb_build_object('rev', jeju.spots_rev(), 'spots', jeju.spots_list(), 'options', jeju.spot_options(),
    'log', (select coalesce(jsonb_agg(jsonb_build_object('time', jeju.kst(time), 'admin', admin, 'action', action,
                                                         'spot', spot, 'name', name, 'fields', fields) order by n desc), '[]'::jsonb)
            from (select * from jeju.admin_log order by n desc limit 20) l)) $$;

create or replace function jeju.txt(v jsonb, name text, hi int, need boolean default true) returns text language plpgsql as $$
declare s text;
begin
  if not jeju.is(v, 'string') then perform jeju.fail(400, name || ' 값이 이상해요'); end if;
  s := regexp_replace(regexp_replace(v #>> '{}', '\s+', ' ', 'g'), '^ | $', '', 'g');
  if need and s = '' then perform jeju.fail(400, name || '을(를) 적어 주세요'); end if;
  if char_length(s) > hi then perform jeju.fail(400, format('%s은(는) %s자까지예요', name, hi)); end if;
  return s;
end $$;

create or replace function jeju.names(v jsonb, name text, n int default 30) returns jsonb language plpgsql as $$
declare x jsonb; s text; out jsonb := '[]';
begin
  if not jeju.is(v, 'array') or jsonb_array_length(v) > n then perform jeju.fail(400, format('%s은(는) %s개까지예요', name, n)); end if;
  for x in select value from jsonb_array_elements(v) loop
    s := jeju.txt(x, name, 20);
    if not out @> jsonb_build_array(s) then out := out || jsonb_build_array(s); end if;
  end loop;
  return out;
end $$;

create or replace function jeju.pick(v jsonb, choices jsonb, name text) returns text language plpgsql as $$
begin
  if not jeju.is(v, 'string') or not choices @> jsonb_build_array(v) then
    perform jeju.fail(400, format('%s은(는) %s 중에서 골라요', name, (select string_agg(c, ', ') from jsonb_array_elements_text(choices) c)));
  end if;
  return v #>> '{}';
end $$;

create or replace function jeju.depth_num(v jsonb) returns int language plpgsql as $$
begin
  if v is null or v = 'null'::jsonb then return null; end if;
  if not jeju.is(v, 'number') then perform jeju.fail(400, '수심 값이 이상해요'); end if;
  return trunc((v #>> '{}')::numeric);
end $$;

create or replace function jeju.clean_spot(b jsonb, old jsonb) returns jsonb language plpgsql as $$
declare o jsonb := jeju.spot_options(); d jsonb := b -> 'depth'; lo int; hi int; mood jsonb; m jsonb;
        need jsonb := b -> 'check'; oc jsonb := coalesce(old -> 'check', '{}'); chk jsonb := '{}'; k text;
begin
  if not (jeju.is(b, 'object') and jeju.is(b -> 'life', 'object')) then perform jeju.fail(400, '스팟 모양이 약속과 달라요'); end if;
  if not jeju.is(d, 'array') or jsonb_array_length(d) <> 2 then perform jeju.fail(400, '수심 값이 이상해요'); end if;
  lo := jeju.depth_num(d -> 0); hi := jeju.depth_num(d -> 1);
  if (lo is not null and lo not between 0 and 100) or (hi is not null and hi not between 0 and 100) or lo > hi then
    perform jeju.fail(400, '수심은 0~100m이고, 얕은 곳이 깊은 곳보다 클 수 없어요');
  end if;
  mood := jeju.names(b -> 'mood', '분위기', 11);
  for m in select value from jsonb_array_elements(mood) loop perform jeju.pick(m, o -> 'mood', '분위기'); end loop;
  if mood = '[]'::jsonb then perform jeju.fail(400, '분위기를 하나 이상 골라요'); end if;
  if not jeju.is(need, 'array') or exists (select 1 from jsonb_array_elements(need) x where not (jeju.is(x, 'string') and (o -> 'check') ? (x #>> '{}'))) then
    perform jeju.fail(400, '확인 필요 항목이 이상해요');
  end if;
  foreach k in array array['level', 'rain', 'depth', 'entry', 'intro', 'terrain', 'note', 'open'] loop
    if need @> jsonb_build_array(k) then
      chk := chk || jsonb_build_object(k, coalesce(oc -> k, to_jsonb('관리자가 넣은 값이에요. 다이버나 현지 강사의 확인이 필요해요'::text)));
    end if;
  end loop;
  return jsonb_build_object(
    'id', coalesce(old -> 'id', b -> 'id'),
    'name', jeju.txt(b -> 'name', '이름', 30),
    'area', jeju.pick(b -> 'area', o -> 'area', '지역'),
    'place', jeju.txt(b -> 'place', '위치', 40),
    'level', jeju.pick(b -> 'level', o -> 'level', '난이도'),
    'entry', jeju.pick(b -> 'entry', o -> 'entry', '입수 방법'),
    'depth', jsonb_build_array(lo, hi),
    'intro', jeju.txt(b -> 'intro', '한 줄 소개', 80),
    'terrain', jeju.names(b -> 'terrain', '지형', 10),
    'life', jsonb_build_object('fish', jeju.names(b #> '{life,fish}', '물고기'), 'coral', jeju.names(b #> '{life,coral}', '산호'),
                               'shell', jsonb_build_array('뿔소라', '전복'),          -- 제주 바다 어디에나 있어요 (다이버 확인)
                               'plant', jeju.names(b #> '{life,plant}', '해조류'), 'etc', jeju.names(b #> '{life,etc}', '그 밖의 생물')),
    'maybe', jeju.names(b -> 'maybe', '짐작한 생물'),
    'mood', mood,
    'rain', jeju.pick(b -> 'rain', o -> 'rain', '비 오는 날'),
    'rainWhy', jeju.txt(b -> 'rainWhy', '비 오는 날 설명', 120),
    'note', jeju.txt(b -> 'note', '알아 둘 것', 150, false),
    'src', coalesce(old -> 'src', '["admin"]'::jsonb),                               -- 출처와 3D 연결은 화면에서 바꾸지 않아요
    'app', case when old is null then 'null'::jsonb else coalesce(old -> 'app', 'null'::jsonb) end,
    'check', chk);
end $$;

create or replace function jeju.change_spots(me jeju.users, action text, body jsonb, sid text) returns jsonb language plpgsql as $$
declare spot jsonb; before jsonb; changed jsonb := '[]'; k text; target jsonb;
begin
  lock table jeju.spots in exclusive mode;                   -- 두 관리자가 동시에 고치지 않게
  if body ->> 'rev' is distinct from jeju.spots_rev() then
    perform jeju.fail(409, '그 사이에 스팟 자료가 바뀌었어요. 새로 불러온 뒤 다시 해 봐요');
  end if;
  if action <> 'add' then
    select data into before from jeju.spots where id = sid;
    if before is null then perform jeju.fail(404, '스팟을 찾을 수 없어요'); end if;
  end if;
  if action = 'add' then
    if not jeju.is(body #> '{spot,id}', 'string') or body #>> '{spot,id}' !~ '^[a-z0-9-]{3,30}$' then
      perform jeju.fail(400, 'id는 영문 소문자, 숫자, - 로 3~30자예요');
    end if;
    if exists (select 1 from jeju.spots where id = body #>> '{spot,id}') then perform jeju.fail(409, '이미 있는 id예요'); end if;
    spot := jeju.clean_spot(body -> 'spot', null);
  elsif action = 'edit' then
    spot := jeju.clean_spot(body -> 'spot', before);
  end if;
  if spot is not null and exists (select 1 from jeju.spots where id <> spot ->> 'id' and data ->> 'name' = spot ->> 'name') then
    perform jeju.fail(409, '같은 이름의 스팟이 이미 있어요');
  end if;
  if spot is not null then
    foreach k in array array['id', 'name', 'area', 'place', 'level', 'entry', 'depth', 'intro', 'terrain', 'life', 'maybe',
                             'mood', 'rain', 'rainWhy', 'note', 'src', 'app', 'check'] loop
      if before is null or before -> k is distinct from spot -> k then changed := changed || jsonb_build_array(k); end if;
    end loop;
  end if;
  if action = 'edit' and changed = '[]'::jsonb then perform jeju.fail(400, '바뀐 것이 없어요'); end if;
  if action = 'add' then
    insert into jeju.spots values (spot ->> 'id', coalesce((select max(pos) from jeju.spots), 0) + 1, spot);
  elsif action = 'edit' then
    update jeju.spots set data = spot where id = sid;
  else
    delete from jeju.spots where id = sid;
  end if;
  target := coalesce(spot, before);
  insert into jeju.admin_log(admin, action, spot, name, fields) values (me.username, action, target ->> 'id', target ->> 'name', changed);
  delete from jeju.admin_log where n not in (select n from jeju.admin_log order by n desc limit 500);
  return jeju.spots_view();
end $$;

-- ---------- 브라우저가 부르는 함수 (이것만 열어 둬요) ----------
create or replace function public.jeju_me(p_token text default null) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare u jeju.users := jeju.who(p_token);
begin
  return jsonb_build_object('server', true, 'user', case when u.id is null then null else jeju.public_user(u) end);
end $$;

create or replace function public.jeju_signup(p_username text, p_password text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare u jeju.users;
begin
  perform jeju.creds(p_username, p_password);
  if exists (select 1 from jeju.users where lower(username) = lower(p_username)) then perform jeju.fail(409, '이미 쓰고 있는 아이디예요'); end if;
  -- 화면이 무엇을 보내든 role은 받지 않아요. 가입 화면으로 만든 계정은 늘 '일반'이에요
  insert into jeju.users(username, pw_hash) values (p_username, jeju.pw_hash(p_password)) returning * into u;
  return jeju.new_session(u);
exception when others then
  if sqlstate like 'JJ%' then return jeju.err(substr(sqlstate, 3)::int, sqlerrm); end if;
  if sqlstate = '23505' then return jeju.err(409, '이미 쓰고 있는 아이디예요'); end if;
  raise;
end $$;

create or replace function public.jeju_login(p_username text, p_password text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare u jeju.users; k text := lower(coalesce(p_username, ''));
begin
  perform jeju.creds(p_username, p_password);
  delete from jeju.login_fails where at < now() - interval '5 minutes';
  if (select count(*) from jeju.login_fails where name = k) >= 5 then
    return jeju.err(429, '여러 번 틀렸어요. 5분 뒤에 다시 해 봐요');
  end if;
  select * into u from jeju.users where lower(username) = k;
  -- 없는 아이디도 같은 시간이 걸리게, 아무도 쓰지 않는 해시와 비교해요
  if not jeju.pw_ok(p_password, coalesce(u.pw_hash, '$2a$10$E.f8F6kAXHhas97l44bEmOTrIprY8XS2evosZRmZo5CJJoVuLQ5Xu')) or u.id is null then
    insert into jeju.login_fails(name) values (k);
    return jeju.err(401, '아이디나 비밀번호가 맞지 않아요');
  end if;
  delete from jeju.login_fails where name = k;
  return jeju.new_session(u);
exception when others then
  if sqlstate like 'JJ%' then return jeju.err(substr(sqlstate, 3)::int, sqlerrm); end if;
  raise;
end $$;

create or replace function public.jeju_logout(p_token text) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  delete from jeju.sessions where token_hash = encode(extensions.digest(coalesce(p_token, ''), 'sha256'), 'hex');
  return jsonb_build_object('ok', true);
end $$;

create or replace function public.jeju_records(p_token text) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare u jeju.users := jeju.who(p_token);
begin
  if u.id is null then return jeju.err(401, '로그인이 필요해요'); end if;
  return jsonb_build_object('records', jeju.records_of(u.id));      -- 내 기록만
end $$;

create or replace function public.jeju_record(p_token text, p_id text) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare u jeju.users := jeju.who(p_token); r jeju.records;
begin
  if u.id is null then return jeju.err(401, '로그인이 필요해요'); end if;
  select * into r from jeju.records where id = p_id and user_id = u.id;
  if r.id is null then return jeju.err(404, '기록을 찾을 수 없어요'); end if;      -- 남의 기록도 '없다'고만 말해요
  return jsonb_build_object('record', jeju.rec_out(r));
end $$;

create or replace function public.jeju_record_add(p_token text, p_record jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare u jeju.users := jeju.who(p_token); r jeju.records;
begin
  if u.id is null then return jeju.err(401, '로그인이 필요해요'); end if;
  if octet_length(p_record::text) > 60000 then return jeju.err(413, '요청이 너무 커요'); end if;
  if (select count(*) from jeju.records where user_id = u.id) >= 500 then
    return jeju.err(400, '기록은 한 사람에 500개까지 저장해요. 오래된 기록을 지운 뒤 다시 해 봐요');
  end if;
  insert into jeju.records(user_id, data) values (u.id, jeju.clean_record(p_record)) returning * into r;
  return jsonb_build_object('record', jeju.rec_out(r));
exception when others then
  if sqlstate like 'JJ%' then return jeju.err(substr(sqlstate, 3)::int, sqlerrm); end if;
  raise;
end $$;

create or replace function public.jeju_record_delete(p_token text, p_id text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare u jeju.users := jeju.who(p_token);
begin
  if u.id is null then return jeju.err(401, '로그인이 필요해요'); end if;
  delete from jeju.records where id = p_id and user_id = u.id;
  if not found then return jeju.err(404, '기록을 찾을 수 없어요'); end if;
  return jsonb_build_object('ok', true);
end $$;

create or replace function public.jeju_spots() returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('spots', jeju.spots_list()) $$;          -- 앱이 읽는 스팟 (누구나)

-- 관리자 메뉴의 모든 요청은 이 한 곳으로 와요. 요청마다 먼저 로그인과 관리자인지를 표에서 다시 확인해요
create or replace function public.jeju_admin(p_token text, p_action text, p_args jsonb default '{}') returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me jeju.users := jeju.who(p_token); a jsonb := coalesce(p_args, '{}');
begin
  if me.id is null then return jeju.err(401, '로그인이 필요해요'); end if;
  if me.role <> 'admin' then return jeju.err(403, '관리자만 쓸 수 있어요'); end if;
  if octet_length(a::text) > 60000 then return jeju.err(413, '요청이 너무 커요'); end if;
  case p_action
    when 'members' then return jsonb_build_object('members', jeju.members());
    when 'member_records' then
      if not exists (select 1 from jeju.users where id = a ->> 'id') then return jeju.err(404, '회원을 찾을 수 없어요'); end if;
      return (select jsonb_build_object('member', jsonb_build_object('id', id, 'username', username, 'role', role),
                                        'records', jeju.records_of(id)) from jeju.users where id = a ->> 'id');
    when 'stats' then return jeju.stats();
    when 'spots' then return jeju.spots_view();
    when 'spot_add' then return jeju.change_spots(me, 'add', a, null);
    when 'spot_edit' then return jeju.change_spots(me, 'edit', a, a ->> 'id');
    when 'spot_delete' then return jeju.change_spots(me, 'delete', a, a ->> 'id');
    else return jeju.err(404, '없는 관리자 요청이에요');
  end case;
exception when others then
  if sqlstate like 'JJ%' then return jeju.err(substr(sqlstate, 3)::int, sqlerrm); end if;
  raise;
end $$;

-- ---------- 누가 무엇을 부를 수 있는지 ----------
revoke all on all tables in schema jeju from public, anon, authenticated;
revoke all on all sequences in schema jeju from public, anon, authenticated;
revoke all on all functions in schema jeju from public, anon, authenticated;
revoke all on function public.jeju_me(text), public.jeju_signup(text, text), public.jeju_login(text, text), public.jeju_logout(text),
  public.jeju_records(text), public.jeju_record(text, text), public.jeju_record_add(text, jsonb), public.jeju_record_delete(text, text),
  public.jeju_spots(), public.jeju_admin(text, text, jsonb) from public;
grant execute on function public.jeju_me(text), public.jeju_signup(text, text), public.jeju_login(text, text), public.jeju_logout(text),
  public.jeju_records(text), public.jeju_record(text, text), public.jeju_record_add(text, jsonb), public.jeju_record_delete(text, text),
  public.jeju_spots(), public.jeju_admin(text, text, jsonb) to anon, authenticated;
