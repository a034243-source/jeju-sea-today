"""AI 역할이 쓰는 도구.

python worker.py wait          새 요청을 기다렸다가 보여 줘요. 9분 동안 없으면 IDLE
python worker.py answer <id>   표준 입력으로 받은 JSON 답을 확인하고 화면에 돌려줘요
"""
import json, sys, time
from server import BEAT, BOX, check_answer, check_chat, write

sys.stdout.reconfigure(encoding='utf-8')
sys.stdin.reconfigure(encoding='utf-8')
BOX.mkdir(exist_ok=True)

if sys.argv[1] == 'wait':
    end = time.time() + 540
    while time.time() < end:
        BEAT.touch()
        new = sorted((p for p in BOX.glob('*.req.json') if not p.with_name(p.name.replace('.req.', '.ans.')).exists()),
                     key=lambda p: p.stat().st_mtime)
        if new:
            print(new[0].read_text(encoding='utf-8'))
            break
        time.sleep(.5)
    else:
        print('IDLE')
else:
    BEAT.touch()
    req = BOX / f'{sys.argv[2]}.req.json'
    if not req.exists():
        sys.exit('이미 끝난 요청이에요. 다시 wait 하세요.')
    try:
        ans = json.loads(sys.stdin.read())
    except ValueError as e:
        sys.exit(f'JSON이 아니에요: {e}')
    job = json.loads(req.read_text(encoding='utf-8'))
    err = (check_chat if job.get('종류') == 'chat' else check_answer)(job, ans)
    if err:
        sys.exit(f'고쳐서 다시 보내세요: {err}')
    write(BOX / f'{sys.argv[2]}.ans.json', ans)
    print('보냈어요')
