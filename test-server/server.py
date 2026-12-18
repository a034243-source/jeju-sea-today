"""AI 테스트 서버. 내 컴퓨터(127.0.0.1)에서만 열려요.

/api/recommend  취향 추천 (prompts/taste-recommend-prompt.md)
/api/chat       숨비에게 묻기 대화창 (prompts/system-prompt.md)

화면 ─POST /api/recommend→ 이 서버 ─요청 파일→ AI 역할(worker.py) ─답 파일→ 이 서버 ─→ 화면
실제 AI 서비스나 비밀 키는 쓰지 않아요.
"""
import json, os, sys, tempfile, time, uuid
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote

ROOT = Path(__file__).resolve().parent.parent
PORT = 8770
BOX = Path(tempfile.gettempdir()) / 'jeju-ai-test'      # 요청과 답을 주고받는 곳
BEAT = BOX / 'worker.beat'
WAIT = 240                                              # 답을 기다리는 시간(초)
HOME = '/prototype_오늘의제주바다/index.html'

LEVELS = {'intro': ['입문'], 'ow': ['입문', '초급'], 'aow': ['입문', '초급', '중급']}   # taste.js와 같아요
AREA = {'south': ['서귀포'], 'west': ['서쪽', '남서쪽'], 'north': ['북쪽'], 'east': ['동쪽']}                  # taste.js와 같아요
WORDS = {
    'lv': {'intro': '처음(체험다이빙)', 'ow': '오픈워터 자격', 'aow': '어드밴스드 이상'},
    'see': {'coral': '알록달록 산호', 'fish': '물고기', 'land': '신기한 지형', 'small': '해초와 작은 생물'},
    'mood': {'calm': '편안하게', 'photo': '화려하게(사진)', 'magic': '신비롭게', 'brave': '모험하듯'},
    'area': {'south': '서귀포 쪽', 'west': '서쪽', 'north': '제주시 쪽(북쪽)', 'east': '동쪽', 'any': '어디든'},
}
STATE = {'best': '추천', 'ok': '가능', 'care': '주의', 'stop': '쉬어요'}


def spots():
    return json.loads((ROOT / 'data/spots.json').read_text(encoding='utf-8'))['스팟']


def build_job(body):
    """화면이 보낸 값을 확인하고, 경험과 바다 상태에 맞는 후보만 남겨요."""
    taste = body['taste']
    for k, words in WORDS.items():
        if taste.get(k) not in words:
            raise ValueError(f'취향 값이 이상해요: {k}')
    sea = body.get('sea') or {}
    rest = body.get('rest') is True
    out = []
    for s in spots():
        if s['level'] not in LEVELS[taste['lv']]:
            continue
        e = sea.get(s['id']) or {}
        st = e.get('st') if e.get('st') in STATE else None
        if st == 'stop' and not rest:
            continue                                    # 쉬는 바다는 AI에게 보여 주지도 않아요
        c = {k: v for k, v in s.items() if k not in ('src', 'app', 'check')}
        c['바다 상태'] = f"{STATE[st]} · {str(e.get('why', ''))[:80]}" if st else '예보 없음'
        c['고른 지역에 맞음'] = taste['area'] == 'any' or s['area'] in AREA[taste['area']]
        c['확인 필요'] = s.get('check') or {}
        out.append(c)
    return {'id': uuid.uuid4().hex[:12], '날': '내일' if body.get('day') == 'tom' else '오늘', '오늘은 쉬는 날': rest,
            '취향': {'경험': WORDS['lv'][taste['lv']], '보고 싶은 것': WORDS['see'][taste['see']],
                   '기분': WORDS['mood'][taste['mood']], '지역': WORDS['area'][taste['area']]},
            '고를 개수': min(3, len(out)), '후보': out}


def check_answer(job, ans):
    """답이 약속한 모양인지 확인해요. 문제가 있으면 이유를 돌려줘요."""
    def text(v, n, name):
        if not isinstance(v, str) or not v.strip():
            return f'{name}이(가) 비었어요'
        if len(v) > n:
            return f'{name}이(가) 너무 길어요({len(v)}자, {n}자까지)'
        if '<' in v or '\n' in v:
            return f'{name}에 HTML이나 줄바꿈이 있어요'
    if not isinstance(ans, dict) or not isinstance(ans.get('picks'), list):
        return 'picks 목록이 없어요'
    picks, ids = ans['picks'], {c['id'] for c in job['후보']}
    if len(picks) != job['고를 개수']:
        return f"{job['고를 개수']}곳을 골라야 해요"
    if any(not isinstance(p, dict) or p.get('id') not in ids for p in picks):
        return '후보에 없는 id가 있어요'
    if len({p['id'] for p in picks}) != len(picks):
        return '같은 곳을 두 번 골랐어요'
    errs = [text(ans.get('say'), 90, 'say')] + [text(p.get(k), n, k) for p in picks for k, n in (('why', 180), ('course', 280))]
    return next((e for e in errs if e), None)


NEEDS = ('spot', 'level', 'day')


def spot_info(s, lv, sea):
    """AI에게 보여 줄 스팟 자료 한 개. 출처와 앱 연결 값은 빼요."""
    c = {k: v for k, v in s.items() if k not in ('src', 'app', 'check')}
    e = sea.get(s['id']) or {}
    st = e.get('st') if e.get('st') in STATE else None
    c['바다 상태'] = f"{STATE[st]} · {str(e.get('why', ''))[:80]}" if st else '예보 없음'
    num = lambda k: e.get(k) if isinstance(e.get(k), (int, float)) else None
    if num('sst') is not None:
        c['수온'] = f"약 {num('sst'):.0f}°"
    if num('vis') is not None:
        c['예상 시야'] = f"약 {num('vis'):.0f}m (파고·바람·조류로 계산한 추정치)"
    if num('cur') is not None:
        c['조류'] = '세요' if num('cur') >= .5 else '약해요' if num('cur') < .3 else '보통'
    c['경험에 맞음'] = s['level'] in LEVELS[lv]
    c['확인 필요'] = s.get('check') or {}
    return c


def build_chat(body):
    """대화창이 보낸 조건을 확인하고, AI가 볼 자료를 spots.json에서 다시 꺼내요."""
    by = {s['id']: s for s in spots()}
    lv, day, need = body['lv'], body.get('day'), body['need']
    if lv not in LEVELS or day not in (None, 'today', 'tom'):
        raise ValueError('경험이나 날 값이 이상해요')
    if not isinstance(need, list) or any(n not in NEEDS for n in need):
        raise ValueError('빠진 조건 값이 이상해요')
    ids = lambda k, n: [i for i in body.get(k) or [] if i in by][:n]
    sea, spot = body.get('sea') or {}, body.get('spot')
    if spot is not None and spot not in by:
        raise ValueError('없는 스팟이에요')
    return {'id': uuid.uuid4().hex[:12], '종류': 'chat',
            '질문': str(body.get('msg', ''))[:80],
            '경험': WORDS['lv'][lv] + ('' if body.get('lvKnown') else ' (아직 사용자가 고르지 않음)'),
            '날': {'today': '오늘', 'tom': '내일', None: '아직 모름'}[day],
            '빠진 조건': need,
            '고를 수 있는 스팟': [{'id': i, 'name': by[i]['name']} for i in ids('choices', 3)],
            '스팟': spot_info(by[spot], lv, sea) if spot else None,
            '질문 종류': [str(k)[:10] for k in body.get('kinds') or []][:5],
            '자료에 없는 곳': str(body.get('odd') or '')[:20],
            '자료에 없는 질문': body.get('noData') is True,
            '대안 후보': [spot_info(by[i], lv, sea) for i in ids('alts', 3)],
            '예시 날씨': body.get('fake') is True}


def check_chat(job, ans):
    """대화 답이 약속한 모양인지 확인해요."""
    if not isinstance(ans, dict):
        return 'JSON 객체가 아니에요'
    def text(v, n, name):
        if not isinstance(v, str) or not v.strip():
            return f'{name}이(가) 비었어요'
        if len(v) > n:
            return f'{name}이(가) 너무 길어요({len(v)}자, {n}자까지)'
        if '<' in v or '\n' in v:
            return f'{name}에 HTML이나 줄바꿈이 있어요'
    need = job['빠진 조건']
    if ans.get('type') == 'ask':
        if not need:
            return '빠진 조건이 없으니 되묻지 말고 result로 답해요'
        if ans.get('need') != need[0]:
            return f"되물을 조건은 '{need[0]}'예요"
        return text(ans.get('say'), 90, 'say')
    if ans.get('type') != 'result':
        return "type은 'ask'나 'result'여야 해요"
    if need and not job['자료에 없는 곳']:
        return f"'{need[0]}'을(를) 먼저 되물어야 해요"
    sid = job['스팟']['id'] if job['스팟'] else None
    if ans.get('spot') != sid:
        return f'spot은 {sid!r}이어야 해요'
    alt_ids = {c['id'] for c in job['대안 후보']}
    alts = ans.get('alts')
    if not isinstance(alts, list) or len(alts) > 2 or any(a not in alt_ids for a in alts) or len(set(alts)) != len(alts):
        return 'alts는 대안 후보 안에서 2곳까지예요'
    if not isinstance(ans.get('no_data'), bool) or not isinstance(ans.get('firm'), bool):
        return 'no_data와 firm은 true나 false예요'
    return text(ans.get('answer'), 300, 'answer')


def write(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    os.replace(tmp, path)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(ROOT), **k)

    def local(self):
        ok = {f'localhost:{PORT}', f'127.0.0.1:{PORT}'}
        origin = self.headers.get('Origin')
        return self.headers.get('Host') in ok and (origin is None or origin.removeprefix('http://') in ok)

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def send_json(self, code, data):
        raw = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = unquote(self.path.split('?')[0])
        if not self.local() or any(x.startswith('.') for x in path.replace('\\', '/').split('/')):
            return self.send_error(403)
        if path == '/':
            self.send_response(302)
            self.send_header('Location', quote(HOME) + '?ai=1&taste=1')
            self.end_headers()
            return
        super().do_GET()

    def do_POST(self):
        if not self.local() or self.path not in ('/api/recommend', '/api/chat'):
            return self.send_error(403)
        try:
            n = int(self.headers.get('Content-Length', 0))
            if n > 60000:
                raise ValueError('요청이 너무 커요')
            body = json.loads(self.rfile.read(n))
            job = build_chat(body) if self.path == '/api/chat' else build_job(body)
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            return self.send_json(400, {'error': str(e)})
        if not BEAT.exists() or time.time() - BEAT.stat().st_mtime > WAIT:
            return self.send_json(503, {'error': 'AI 역할이 쉬고 있어요'})
        req, ans = BOX / f"{job['id']}.req.json", BOX / f"{job['id']}.ans.json"
        write(req, job)
        print('요청', job['id'], job.get('취향') or job['질문'], flush=True)
        t = time.time()
        try:
            while time.time() - t < WAIT:
                if ans.exists():
                    data = json.loads(ans.read_text(encoding='utf-8'))
                    print('답', job['id'], f'{time.time() - t:.0f}초', data.get('type') or [p['id'] for p in data['picks']], flush=True)
                    return self.send_json(200, data)
                time.sleep(.3)
            print('시간 초과', job['id'], flush=True)
            self.send_json(504, {'error': '답이 너무 오래 걸려요'})
        except ConnectionError:
            print('화면이 닫혔어요', job['id'], flush=True)
        finally:
            req.unlink(missing_ok=True)
            ans.unlink(missing_ok=True)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    BOX.mkdir(exist_ok=True)
    for f in BOX.glob('*.json'):
        f.unlink()
    print(f'테스트 주소 http://localhost:{PORT}/', flush=True)
    ThreadingHTTPServer(('127.0.0.1', PORT), Handler).serve_forever()
