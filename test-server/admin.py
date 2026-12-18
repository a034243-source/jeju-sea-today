"""관리자 메뉴. 내 컴퓨터 테스트 서버(server.py)에서만 써요.

server.py는 /api/admin/... 요청마다 먼저 require_admin()으로 '로그인했는지, 그 사람이 지금도 관리자인지'를
users.json에서 다시 읽어 확인해요. 화면이 보낸 값(예: role)은 믿지 않아요.

볼 수 있는 것: 회원 목록, 회원별 이용 기록, 전체 통계 (비밀번호와 해시는 어디에도 넣지 않아요)
고칠 수 있는 것: 서비스 데이터인 스팟 자료(data/spots.json) 추가·수정·삭제
  → 고치면 앱이 읽는 prototype_오늘의제주바다/spots.js와 대화창 자료(tools/build_chat_data.py)를 다시 만들어요
  → 누가 언제 무엇을 바꿨는지 private/admin-log.json에 남겨요
"""
import collections, hashlib, json, os, re, subprocess, sys
from pathlib import Path

import accounts
from accounts import Fail, LOCK, load, save, now, role_of

ROOT = Path(__file__).resolve().parent.parent
SPOTS_JSON = ROOT / 'data/spots.json'
SPOTS_JS = ROOT / 'prototype_오늘의제주바다/spots.js'
BUILD_CHAT = ROOT / 'tools/build_chat_data.py'
LOG = accounts.PRIVATE / 'admin-log.json'

AREAS = ('서귀포', '남서쪽', '서쪽', '북쪽', '동쪽')
LEVELS = ('입문', '초급', '중급', '상급')
ENTRIES = ('보트', '비치')
RAINS = ('가능', '조건부', '비추천')
MOODS = ('화려한', '웅장한', '사진 명소', '신비로운', '모험', '햇살', '고요한', '편안한', '탁 트인', '아기자기한', '밤바다')
CHECKS = {'level': '난이도', 'rain': '비 오는 날', 'depth': '수심', 'entry': '입수 방법', 'intro': '한 줄 소개',
          'terrain': '지형', 'note': '알아 둘 것', 'open': '지금 이용할 수 있는지'}
NEW_CHECK = '관리자가 넣은 값이에요. 다이버나 현지 강사의 확인이 필요해요'
ID_RE = re.compile(r'^[a-z0-9-]{3,30}$')


def require_admin(token):
    """모든 관리자 요청의 문. 로그인 안 했으면 401, 관리자가 아니면 403"""
    user = accounts.who(token)
    if not user:
        raise Fail(401, '로그인이 필요해요')
    if role_of(user) != 'admin':
        raise Fail(403, '관리자만 쓸 수 있어요')
    return user


# ---------- 회원 ----------
def members():
    users, recs = load(accounts.USERS, 'users'), load(accounts.RECORDS, 'records')
    by = collections.defaultdict(list)
    for r in recs:
        by[r['user']].append(r['saved'])
    # 정해 둔 칸만 골라 보내요. pw_hash는 여기에 없어요
    rows = [{'id': u['id'], 'username': u['username'], 'role': role_of(u), 'created': u['created'],
             'records': len(by[u['id']]), 'last': max(by[u['id']], default=None)} for u in users]
    return sorted(rows, key=lambda x: x['created'], reverse=True)


def member_records(uid):
    user = next((u for u in load(accounts.USERS, 'users') if u['id'] == uid), None)
    if not user:
        raise Fail(404, '회원을 찾을 수 없어요')
    return {'member': {'id': user['id'], 'username': user['username'], 'role': role_of(user)},
            'records': accounts.my_records(user)}


# ---------- 전체 통계 ----------
def stats():
    users, recs = load(accounts.USERS, 'users'), load(accounts.RECORDS, 'records')
    n = len(recs)
    pct = lambda k: round(100 * k / n) if n else 0
    count = lambda xs: [[k, v] for k, v in collections.Counter(xs).most_common()]
    trash = collections.Counter()
    for r in recs:
        trash.update(r['trash']['by'])
    return {
        'members': {'total': len(users), 'admin': sum(role_of(u) == 'admin' for u in users),
                    'withRecords': len({r['user'] for r in recs})},
        'records': n,
        'great': pct(sum(r['result'] == 'great' for r in recs)),
        'emergency': pct(sum(r['result'] == 'emergency' for r in recs)),
        'safetyStop': pct(sum(r['safetyStop'] for r in recs)),
        'fastAscent': pct(sum(r['fastAscent'] > 0 for r in recs)),
        'avgDepth': round(sum(r['maxDepth'] for r in recs) / n, 1) if n else 0,
        'avgTime': round(sum(r['diveTime'] for r in recs) / n) if n else 0,
        'byPoint': count(r['point']['name'] for r in recs),
        'byLevel': count(r['lv'] for r in recs),
        'fastByPoint': count(r['point']['name'] for r in recs if r['fastAscent'] > 0),
        'species': count(s for r in recs for s in r['species'])[:10],
        'trash': {'total': sum(r['trash']['total'] for r in recs), 'by': [[k, v] for k, v in trash.most_common()]},
        'byDay': sorted(count(r['saved'][:10] for r in recs))[-14:],
    }


# ---------- 서비스 데이터: 스팟 ----------
def read_spots():
    raw = SPOTS_JSON.read_bytes()
    return json.loads(raw), hashlib.sha1(raw).hexdigest()[:12]


def spots_view():
    data, rev = read_spots()
    return {'rev': rev, 'spots': data['스팟'],
            'options': {'area': AREAS, 'level': LEVELS, 'entry': ENTRIES, 'rain': RAINS, 'mood': MOODS, 'check': CHECKS},
            'log': load(LOG, 'log')[-20:][::-1]}


def text(v, name, hi, need=True):
    if not isinstance(v, str):
        raise Fail(400, f'{name} 값이 이상해요')
    v = ' '.join(v.split())
    if need and not v:
        raise Fail(400, f'{name}을(를) 적어 주세요')
    if len(v) > hi:
        raise Fail(400, f'{name}은(는) {hi}자까지예요')
    return v


def names(v, name, n=30):
    if not isinstance(v, list) or len(v) > n:
        raise Fail(400, f'{name}은(는) {n}개까지예요')
    out = []
    for x in v:
        x = text(x, name, 20)
        if x not in out:
            out.append(x)
    return out


def pick(v, choices, name):
    if v not in choices:
        raise Fail(400, f'{name}은(는) {", ".join(choices)} 중에서 골라요')
    return v


def clean_spot(b, old=None):
    """화면이 보낸 스팟에서 정해 둔 칸만 꺼내 검사해요. src(출처)와 app(3D 연결)은 화면에서 바꾸지 않아요"""
    try:
        depth = b['depth']
        if not isinstance(depth, list) or len(depth) != 2:
            raise Fail(400, '수심 값이 이상해요')
        lo, hi = [None if d is None else int(d) for d in depth]
        if any(d is not None and not 0 <= d <= 100 for d in (lo, hi)) or (lo is not None and hi is not None and lo > hi):
            raise Fail(400, '수심은 0~100m이고, 얕은 곳이 깊은 곳보다 클 수 없어요')
        life = b['life']
        mood = names(b['mood'], '분위기', 11)
        for m in mood:
            pick(m, MOODS, '분위기')
        if not mood:
            raise Fail(400, '분위기를 하나 이상 골라요')
        need = b['check']
        if not isinstance(need, list) or any(k not in CHECKS for k in need):
            raise Fail(400, '확인 필요 항목이 이상해요')
        old_check = (old or {}).get('check') or {}
        spot = {
            'id': old['id'] if old else b['id'],
            'name': text(b['name'], '이름', 30),
            'area': pick(b['area'], AREAS, '지역'),
            'place': text(b['place'], '위치', 40),
            'level': pick(b['level'], LEVELS, '난이도'),
            'entry': pick(b['entry'], ENTRIES, '입수 방법'),
            'depth': [lo, hi],
            'intro': text(b['intro'], '한 줄 소개', 80),
            'terrain': names(b['terrain'], '지형', 10),
            'life': {'fish': names(life['fish'], '물고기'), 'coral': names(life['coral'], '산호'),
                     'shell': ['뿔소라', '전복'],          # 제주 바다 어디에나 있어요 (다이버 확인)
                     'plant': names(life['plant'], '해조류'), 'etc': names(life['etc'], '그 밖의 생물')},
            'maybe': names(b['maybe'], '짐작한 생물'),
            'mood': mood,
            'rain': pick(b['rain'], RAINS, '비 오는 날'),
            'rainWhy': text(b['rainWhy'], '비 오는 날 설명', 120),
            'note': text(b['note'], '알아 둘 것', 150, need=False),
            'src': old['src'] if old else ['admin'],
            'app': old['app'] if old else None,
            'check': {k: old_check.get(k, NEW_CHECK) for k in CHECKS if k in need},
        }
    except (KeyError, TypeError, ValueError, AttributeError):
        raise Fail(400, '스팟 모양이 약속과 달라요')
    return spot


def write_spots(data):
    """spots.json을 쓰고, 앱용 spots.js와 대화창 자료를 다시 만들어요. 실패하면 원래대로 되돌려요"""
    before_json, before_js = SPOTS_JSON.read_bytes(), SPOTS_JS.read_bytes()
    try:
        SPOTS_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
        js = before_js.decode('utf-8')
        head = js[:js.index('const SPOTS = [\n')]
        body = 'const SPOTS = [\n' + ',\n'.join('  ' + json.dumps(s, ensure_ascii=False) for s in data['스팟']) + '\n];\n'
        SPOTS_JS.write_text(head + body, encoding='utf-8', newline='\n')
        subprocess.run([sys.executable, str(BUILD_CHAT), str(ROOT)], cwd=ROOT, check=True, capture_output=True, timeout=60)
    except Exception:
        SPOTS_JSON.write_bytes(before_json)
        SPOTS_JS.write_bytes(before_js)
        subprocess.run([sys.executable, str(BUILD_CHAT), str(ROOT)], cwd=ROOT, capture_output=True, timeout=60)
        raise Fail(500, '저장하다가 문제가 생겨서 원래대로 되돌렸어요')


def change_spots(admin, action, body, sid=None):
    """action: add / edit / delete. body의 rev가 지금 파일과 다르면(그 사이 누가 고쳤으면) 막아요"""
    with LOCK:
        data, rev = read_spots()
        if body.get('rev') != rev:
            raise Fail(409, '그 사이에 스팟 자료가 바뀌었어요. 새로 불러온 뒤 다시 해 봐요')
        rows = data['스팟']
        i = next((k for k, s in enumerate(rows) if s['id'] == sid), None)
        if action != 'add' and i is None:
            raise Fail(404, '스팟을 찾을 수 없어요')
        if action == 'add':
            new = body.get('spot') or {}
            if not isinstance(new.get('id'), str) or not ID_RE.match(new['id']):
                raise Fail(400, 'id는 영문 소문자, 숫자, - 로 3~30자예요')
            if any(s['id'] == new['id'] for s in rows):
                raise Fail(409, '이미 있는 id예요')
            spot = clean_spot(new)
            before = None
            rows.append(spot)
        elif action == 'edit':
            before = rows[i]
            spot = clean_spot(body.get('spot') or {}, before)
            rows[i] = spot
        else:
            before, spot = rows.pop(i), None
        others = [s['name'] for s in rows if spot and s['id'] != spot['id']]
        if spot and spot['name'] in others:
            raise Fail(409, '같은 이름의 스팟이 이미 있어요')
        changed = ([k for k in spot if before is None or before.get(k) != spot.get(k)] if spot else [])
        if action == 'edit' and not changed:
            raise Fail(400, '바뀐 것이 없어요')
        write_spots(data)
        log = load(LOG, 'log')
        target = spot or before
        log.append({'time': now(), 'admin': admin['username'], 'action': action,
                    'spot': target['id'], 'name': target['name'], 'fields': changed})
        save(LOG, 'log', log[-500:])
    return spots_view()
