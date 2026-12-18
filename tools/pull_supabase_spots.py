"""Supabase에서 관리자가 고친 스팟을 내려받아 프로젝트 파일에 반영해요.

python tools/pull_supabase_spots.py            (supabase-config.js의 주소와 키를 써요)
python tools/pull_supabase_spots.py 주소 키      (다른 곳에서 받을 때)

바뀌는 파일: data/spots.json → prototype_오늘의제주바다/spots.js → 대화창 자료(tools/build_chat_data.py)
앱은 Supabase에서 스팟을 바로 읽지만, 숨비 대화창의 별명·되묻기 자료와 GitHub 사본은 이 도구로 맞춰요.
"""
import json, re, subprocess, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPOTS_JSON, SPOTS_JS = ROOT / 'data/spots.json', ROOT / 'prototype_오늘의제주바다/spots.js'

if len(sys.argv) == 3:
    url, key = sys.argv[1], sys.argv[2]
else:
    cfg = (ROOT / 'prototype_오늘의제주바다/supabase-config.js').read_text(encoding='utf-8')
    url, key = (re.search(rf"{k}\s*:\s*'([^']*)'", cfg).group(1) for k in ('url', 'key'))
if not url or not key:
    sys.exit('supabase-config.js에 url과 key를 먼저 넣어 주세요')

req = urllib.request.Request(url.rstrip('/') + '/rest/v1/rpc/jeju_spots', data=b'{}', method='POST',
                             headers={'apikey': key, 'Content-Type': 'application/json'})
with urllib.request.urlopen(req, timeout=30) as r:
    spots = json.loads(r.read())['spots']
if not spots:
    sys.exit('받은 스팟이 없어요. 아무것도 바꾸지 않았어요')

data = json.loads(SPOTS_JSON.read_text(encoding='utf-8'))
old = {s['id']: s for s in data['스팟']}
def like(v, t):
    """Supabase는 칸 순서를 바꿔 보내요. 원래 파일의 순서(t)를 따라 다시 세워서 바뀐 곳만 diff에 보이게 해요"""
    if isinstance(v, dict):
        t = t if isinstance(t, dict) else {}
        return {k: like(v[k], t.get(k)) for k in [*[k for k in t if k in v], *[k for k in v if k not in t]]}
    return v
data['스팟'] = [like(s, old.get(s['id'], data['스팟'][0])) for s in spots]
new = {s['id'] for s in spots}
SPOTS_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
js = SPOTS_JS.read_text(encoding='utf-8')
head = js[:js.index('const SPOTS = [\n')]
SPOTS_JS.write_text(head + 'const SPOTS = [\n' + ',\n'.join('  ' + json.dumps(s, ensure_ascii=False) for s in data['스팟']) + '\n];\n',
                    encoding='utf-8', newline='\n')
subprocess.run([sys.executable, str(ROOT / 'tools/build_chat_data.py'), str(ROOT)], cwd=ROOT, check=True)
changed = [s['id'] for s in data['스팟'] if s['id'] in old and json.dumps(old[s['id']], sort_keys=True) != json.dumps(s, sort_keys=True)]
print(f'스팟 {len(spots)}곳 받음 · 새로 생김 {sorted(new - set(old)) or "없음"} · 없어짐 {sorted(set(old) - new) or "없음"} · 바뀜 {changed or "없음"}')
