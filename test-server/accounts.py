"""가입·로그인과 '내 기록'. 내 컴퓨터 테스트 서버(server.py)에서만 써요.

private/users.json    가입자: 아이디, 비밀번호 해시(원문은 저장하지 않아요), 구분(role: 'user' 일반 / 'admin' 관리자)
                      관리자는 가입 화면으로 만들 수 없고, 내 컴퓨터에서 make_admin.py로만 정해요
private/records.json  3D 다이빙 기록: 기록마다 누구의 것인지(user) 적어 두고, 그 사람에게만 보여 줘요
private/ 폴더는 .gitignore에 있어서 GitHub에 올라가지 않아요.
"""
import hashlib, hmac, json, os, re, secrets, threading, time
from datetime import datetime
from pathlib import Path

PRIVATE = Path(__file__).resolve().parent / 'private'
USERS, RECORDS = PRIVATE / 'users.json', PRIVATE / 'records.json'
ROUNDS = 600_000                      # PBKDF2-SHA256 반복 횟수
LOCK = threading.Lock()               # 두 요청이 동시에 파일을 쓰지 않게
SESSIONS = {}                         # 로그인 표 → 가입자 id. 서버를 다시 켜면 비어요
FAILS = {}                            # 아이디별 로그인 실패 시각 (너무 많이 틀리면 잠깐 막아요)
ID_RE = re.compile(r'^[A-Za-z0-9_]{4,20}$')
LV = ('intro', 'ow', 'aow')
RESULT = ('great', 'ok', 'emergency')
ROLES = ('user', 'admin')


class Fail(Exception):
    """화면에 그대로 보여 줄 수 있는 오류"""
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code, self.msg = code, msg


# ---------- 파일 ----------
def load(path, key):
    try:
        return json.loads(path.read_text(encoding='utf-8'))[key]
    except FileNotFoundError:
        return []


def save(path, key, rows):
    PRIVATE.mkdir(exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps({key: rows}, ensure_ascii=False, indent=1), encoding='utf-8')
    os.replace(tmp, path)


def now():
    return datetime.now().isoformat(timespec='seconds')


# ---------- 비밀번호 ----------
def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac('sha256', pw.encode(), bytes.fromhex(salt), ROUNDS).hex()
    return f'pbkdf2_sha256${ROUNDS}${salt}${h}'


def check_pw(pw, stored):
    _, rounds, salt, h = stored.split('$')
    got = hashlib.pbkdf2_hmac('sha256', pw.encode(), bytes.fromhex(salt), int(rounds)).hex()
    return hmac.compare_digest(got, h)


DUMMY = hash_pw('아무도-쓰지-않는-비밀번호')     # 없는 아이디도 같은 시간이 걸리게


def creds(body):
    u, p = body.get('username'), body.get('password')
    if not isinstance(u, str) or not ID_RE.match(u):
        raise Fail(400, '아이디는 영문, 숫자, _ 로 4~20자예요')
    if not isinstance(p, str) or not 8 <= len(p) <= 64:
        raise Fail(400, '비밀번호는 8~64자예요')
    return u, p


def role_of(user):
    """구분이 적혀 있지 않은 예전 가입자는 일반이에요"""
    return 'admin' if user and user.get('role') == 'admin' else 'user'


def public_user(user):
    """화면에 보내는 가입자 정보. 비밀번호 해시는 절대 넣지 않아요"""
    return {'username': user['username'], 'role': role_of(user)}


def new_session(user):
    token = secrets.token_urlsafe(32)
    SESSIONS[token] = user['id']
    return token, public_user(user)


# ---------- 가입·로그인 ----------
def signup(body):
    u, p = creds(body)
    with LOCK:
        users = load(USERS, 'users')
        if any(x['username'].lower() == u.lower() for x in users):
            raise Fail(409, '이미 쓰고 있는 아이디예요')
        # 화면이 무엇을 보내든 가입 화면으로 만든 계정은 늘 '일반'이에요
        user = {'id': 'u_' + secrets.token_hex(4), 'username': u, 'pw_hash': hash_pw(p), 'role': 'user', 'created': now()}
        users.append(user)
        save(USERS, 'users', users)
    return new_session(user)


def login(body):
    u, p = creds(body)
    key = u.lower()
    FAILS[key] = [t for t in FAILS.get(key, []) if time.time() - t < 300]
    if len(FAILS[key]) >= 5:
        raise Fail(429, '여러 번 틀렸어요. 5분 뒤에 다시 해 봐요')
    user = next((x for x in load(USERS, 'users') if x['username'].lower() == key), None)
    if not check_pw(p, user['pw_hash'] if user else DUMMY) or not user:
        FAILS[key].append(time.time())
        raise Fail(401, '아이디나 비밀번호가 맞지 않아요')
    FAILS.pop(key, None)
    return new_session(user)


def who(token):
    uid = SESSIONS.get(token or '')
    return next((x for x in load(USERS, 'users') if x['id'] == uid), None) if uid else None


def logout(token):
    SESSIONS.pop(token or '', None)


# ---------- 기록 ----------
def words(v, n=40, size=20):
    """이름 목록만 받아요. 길거나 이상한 값은 버려요"""
    return [str(x)[:size] for x in (v if isinstance(v, list) else [])[:n] if isinstance(x, str) and x.strip()]


def num(v, lo, hi):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise Fail(400, '숫자 값이 이상해요')
    return round(min(hi, max(lo, float(v))), 1)


def clean_record(b):
    """화면이 보낸 다이빙 기록에서 정해 둔 칸만 꺼내요. 그 밖의 값은 저장하지 않아요"""
    try:
        pt, sea, trash = b['point'], b['sea'], b['trash']
        if b['lv'] not in LV or b['result'] not in RESULT:
            raise Fail(400, '경험이나 결과 값이 이상해요')
        return {
            'point': {'id': str(pt['id'])[:20], 'sub': str(pt.get('sub') or '')[:20], 'name': str(pt['name'])[:30]},
            'lv': b['lv'],
            'sea': {'mode': 'live' if sea.get('mode') == 'live' else 'demo', 'sst': num(sea['sst'], 0, 35), 'vis': num(sea['vis'], 0, 60)},
            'result': b['result'],
            'maxDepth': num(b['maxDepth'], 0, 100), 'diveTime': int(num(b['diveTime'], 0, 7200)),
            'airLeft': int(num(b['airLeft'], 0, 300)),
            'safetyStop': b['safetyStop'] is True, 'fastAscent': int(num(b['fastAscent'], 0, 99)),
            'quests': words(b.get('quests'), 20), 'species': words(b.get('species')), 'landmarks': words(b.get('landmarks')),
            'trash': {'total': int(num(trash['total'], 0, 999)),
                      'by': {str(k)[:10]: int(num(v, 0, 999)) for k, v in list((trash.get('by') or {}).items())[:10]}},
        }
    except (KeyError, TypeError, AttributeError, ValueError):
        raise Fail(400, '기록 모양이 약속과 달라요')


def add_record(user, body):
    rec = {'id': 'r_' + secrets.token_hex(4), 'user': user['id'], 'saved': now(), **clean_record(body)}
    with LOCK:
        rows = load(RECORDS, 'records')
        rows.append(rec)
        save(RECORDS, 'records', rows)
    return {k: v for k, v in rec.items() if k != 'user'}


def my_records(user):
    """내 기록만, 최근 것부터"""
    rows = [r for r in load(RECORDS, 'records') if r['user'] == user['id']]
    return [{k: v for k, v in r.items() if k != 'user'} for r in sorted(rows, key=lambda r: r['saved'], reverse=True)]


def one_record(user, rid):
    r = next((r for r in my_records(user) if r['id'] == rid), None)
    if not r:
        raise Fail(404, '기록을 찾을 수 없어요')      # 남의 기록도 '없다'고만 말해요
    return r


def delete_record(user, rid):
    with LOCK:
        rows = load(RECORDS, 'records')
        keep = [r for r in rows if not (r['id'] == rid and r['user'] == user['id'])]
        if len(keep) == len(rows):
            raise Fail(404, '기록을 찾을 수 없어요')
        save(RECORDS, 'records', keep)
