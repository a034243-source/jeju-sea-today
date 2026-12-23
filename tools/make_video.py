# 발표 중간 영상 만들기: 4장 기능 → 시연 → 6장 만든 방법
# 사용: python make_video.py <장면폴더> <출력mp4> <ffmpeg폴더> [목소리]
import asyncio, json, subprocess, sys, os
from PIL import Image, ImageDraw, ImageFont
import edge_tts

CAP, OUT, FF = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3]
VOICE = sys.argv[4] if len(sys.argv) > 4 else 'ko-KR-InJoonNeural'
WORK = os.path.join(CAP, 'build'); os.makedirs(WORK, exist_ok=True)
SEA, SAND, ORANGE = (11, 42, 58), (246, 241, 231), (240, 138, 60)
FB = 'C:/Windows/Fonts/malgunbd.ttf'; FR = 'C:/Windows/Fonts/malgun.ttf'

# (장면 이름, 그림, 앱 화면 설명(tag, 제목, 부제) 또는 None, 읽을 말)
SCENES = [
 ('s01', 'slide4-1', None, '첫째, 오늘 바다에 맞는 추천 포인트를 보여 줘요.'),
 ('s02', 'slide4-2', None, '둘째, 숨비 삼촌에게 궁금한 포인트를 물어볼 수 있어요.'),
 ('s03', 'slide4-3', None, '셋째, 질문 네 개에 답하면 내 취향에 맞는 바다를 찾아 줘요.'),
 ('s04', 'app-home', ('시연 ①', '앱을 열면\n오늘의 추천 포인트', '경험과 오늘 바다로 골라요'),
  '실제 화면으로 볼게요. 앱을 열면 오늘의 추천 포인트가 먼저 나와요. 파고, 조류, 시야, 수온도 함께 보여 줘요.'),
 ('s05', 'app-ask', ('시연 ②', '숨비 삼촌에게\n물어보기', '“오늘 처음 들어가기 좋은 데\n어디예요?”'),
  '이번에는 숨비 삼촌에게 물어볼게요. 오늘 처음 들어가기 좋은 데 어디예요?'),
 ('s06', 'app-card', ('시연 ③', '바로 나오는\n추천 결과 카드', '내 경험 · 오늘 바다 · 볼 것 · 수심\n비슷한 곳 두 곳도 함께'),
  '숨비 삼촌이 섶섬 작은 한개창을 골라 줘요. 갈 수 있는지, 오늘 바다, 볼 것, 수심이 카드 한 장에 나와요. 비슷한 곳도 두 곳 알려 줘요.'),
 ('s07', 'app-tq', ('시연 ④', '취향으로\n바다 찾기', '질문 네 개에 하나씩 답해요'),
  '포인트 이름을 몰라도 괜찮아요. 질문 네 개에 하나씩 답하면 돼요.'),
 ('s08', 'app-tres', ('시연 ④', '내 취향에 맞는\n바다 한 곳', '이유와 오늘 바다까지 함께'),
  '그러면 내 취향에 맞는 바다 한 곳을, 이유와 오늘 바다까지 함께 추천해 줘요.'),
 ('s09', 'slide6-1', None, '스팟 서른 곳의 자료와 실시간 바다 예보를 모았어요.'),
 ('s10', 'slide6-2', None, '위험한지 아닌지는 에이아이가 아니라 정해진 규칙이 판단해요. 안전이 먼저라서요.'),
 ('s11', 'slide6-3', None, '그 결과를 카드 한 장으로 보여 줘요. 기록은 수파베이스에 저장하고, 앱은 버셀에 올렸어요. 모두 무료로 만들었어요.'),
]

def slide_frame(src):
    im = Image.open(src).convert('RGB').resize((1920, 1080))
    d = ImageDraw.Draw(im)
    d.rectangle([1700, 990, 1920, 1080], fill=SAND)        # 쪽 번호 지우기
    d.rectangle([0, 1066, 1920, 1080], fill=SAND)          # 진행 막대 지우기
    return im

def rounded(im, r):
    m = Image.new('L', im.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, *im.size], r, fill=255)
    out = Image.new('RGBA', im.size); out.paste(im, (0, 0), m); return out

def app_frame(src, cap):
    tag, title, sub = cap
    bg = Image.new('RGB', (1920, 1080), SAND)
    ph = Image.open(src).convert('RGB').crop((54, 0, 912, 1960))      # 앱 화면 부분만
    h = 960; w = round(ph.width * h / ph.height); ph = ph.resize((w, h))
    x, y = 300, 60
    d = ImageDraw.Draw(bg)
    d.rounded_rectangle([x - 12, y - 12, x + w + 12, y + h + 12], 52, fill=SEA)
    bg.paste(rounded(ph, 42), (x, y), rounded(ph, 42))
    tx = x + w + 140
    d.text((tx, 250), tag, font=ImageFont.truetype(FB, 46), fill=ORANGE)
    d.multiline_text((tx, 330), title, font=ImageFont.truetype(FB, 92), fill=SEA, spacing=18)
    d.multiline_text((tx, 600), sub, font=ImageFont.truetype(FR, 50), fill=SEA, spacing=16)
    return bg

async def tts(text, path):
    await edge_tts.Communicate(text, VOICE, rate='+8%').save(path)

def dur(p):
    return float(subprocess.check_output([f'{FF}/ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).decode().strip())

async def main():
    clips, info = [], []
    for name, img, cap, text in SCENES:
        png = os.path.join(WORK, name + '.png'); mp3 = os.path.join(WORK, name + '.mp3'); mp4 = os.path.join(WORK, name + '.mp4')
        src = os.path.join(CAP, img + '.png')
        (app_frame(src, cap) if cap else slide_frame(src)).save(png)
        await tts(text, mp3)
        t = round(dur(mp3) + 0.7, 2)                       # 말 끝나고 0.7초 쉬기
        subprocess.run([f'{FF}/ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-framerate', '30', '-i', png, '-i', mp3,
            '-filter_complex', f'[0:v]fade=t=in:st=0:d=0.25,fade=t=out:st={t-0.25}:d=0.25,format=yuv420p[v];[1:a]adelay=200|200,apad[a]',
            '-map', '[v]', '-map', '[a]', '-t', str(t + 0.2), '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-tune', 'stillimage',
            '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-ac', '2', mp4], check=True)
        clips.append(mp4); info.append((name, img, round(t + 0.2, 1), text))
    lst = os.path.join(WORK, 'list.txt')
    with open(lst, 'w', encoding='utf-8') as f:
        for c in clips: f.write(f"file '{c.replace(chr(92), '/')}'\n")
    subprocess.run([f'{FF}/ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', '-movflags', '+faststart', OUT], check=True)
    total = 0
    for n, img, t, text in info:
        total += t; print(f'{n}\t{img}\t{t}s\t{total:.1f}s')
    print('TOTAL', round(dur(OUT), 1))
    json.dump(info, open(os.path.join(WORK, 'scenes.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

asyncio.run(main())
