"""data/spots.json → supabase/2_spots.sql (Supabase에 처음 스팟을 넣을 때 써요)

python tools/make_supabase_spots.py
이미 들어 있는 스팟은 지우고 파일의 스팟으로 다시 채워요. 관리자가 Supabase에서 고친 내용이 있으면
먼저 tools/pull_supabase_spots.py로 내려받아 파일에 반영한 뒤 쓰세요.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
spots = json.loads((ROOT / 'data/spots.json').read_text(encoding='utf-8'))['스팟']
rows = []
for i, s in enumerate(spots, 1):
    raw = json.dumps(s, ensure_ascii=False)
    assert '$spot$' not in raw and re.fullmatch(r'[a-z0-9-]{3,30}', s['id'])
    rows.append(f"  ('{s['id']}', {i}, $spot${raw}$spot$::jsonb)")
sql = ('-- 오늘의 제주 바다 · Supabase 설정 2/3: 스팟 자료 (tools/make_supabase_spots.py가 data/spots.json으로 만들어요)\n'
       '-- 1_schema.sql 다음에 SQL Editor에서 Run 해요. 있던 스팟은 지우고 이 파일의 스팟으로 다시 채워요.\n'
       'begin;\ndelete from jeju.spots;\ninsert into jeju.spots (id, pos, data) values\n'
       + ',\n'.join(rows) + ';\ncommit;\n')
(ROOT / 'supabase/2_spots.sql').write_text(sql, encoding='utf-8', newline='\n')
print(f'스팟 {len(spots)}곳 → supabase/2_spots.sql')
