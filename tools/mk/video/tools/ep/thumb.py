#!/usr/bin/env python3
"""화 섬네일(세로 9:16, 1080x1920, 2MB 아래 JPG) → mk/thumb/<id>.jpg
갈고리 컷(1번 컷) 끝 장면을 바탕으로, 위에 화 제목을 크게, 왼쪽 위에 「N화」. 돈 드는 생성 도구 없이 영상 장면 + 글자만.
쓰기(저장소 뿌리에서): python3 tools/mk/video/tools/ep/thumb.py s03"""
import sys, os, re, json, glob, subprocess
from PIL import Image, ImageDraw, ImageFont
ep = sys.argv[1]; V = 'tools/mk/video'
e = json.load(open(f'mk/episodes/{ep}.json', encoding='utf-8')); n = int(ep[1:])
narr = json.load(open(f'{V}/src/toon/{ep}_narr.json', encoding='utf-8'))
gaps = [int(g) for g in re.findall(r'\{gap: *(\d+)', open(f'{V}/src/toon/{ep}.tsx', encoding='utf-8').read())]
t = (narr['1']['dur'] + (gaps[0] if gaps else 20) - 3) / 30      # 1번 컷 끝: 도장·숫자가 다 뜬 때
mp4 = f"mk/video/{e['파일']}"; os.makedirs('mk/thumb', exist_ok=True); tmp = f'/tmp/thumb_{ep}.png'
subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-ss', f'{t:.2f}', '-i', mp4, '-frames:v', '1', tmp], check=True)
im = Image.open(tmp).convert('RGB').resize((1080, 1920))
def font(sz):
    for f in ['/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc', '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'] + glob.glob('/usr/share/fonts/truetype/nanum/NanumGothicExtraBold.ttf'):
        if os.path.exists(f): return ImageFont.truetype(f, sz, index=0) if f.endswith('.ttc') else ImageFont.truetype(f, sz)
    raise SystemExit('한글 굵은 글꼴 없음')
title = e['title'].split(' | ')[0].strip()
d = ImageDraw.Draw(im)
# 제목 줄 나누기: 한 줄 8~9자 안팎, 최대 3줄
F = font(104); words = title.split(' '); lines = ['']
for w in words:
    cand = (lines[-1] + ' ' + w).strip()
    if d.textlength(cand, font=F) <= 960 or not lines[-1]: lines[-1] = cand
    else: lines.append(w)
while len(lines) > 3 or max(d.textlength(l, font=F) for l in lines) > 980:
    F = font(F.size - 6); lines = ['']
    for w in words:
        cand = (lines[-1] + ' ' + w).strip()
        if d.textlength(cand, font=F) <= 960 or not lines[-1]: lines[-1] = cand
        else: lines.append(w)
# 장면(위쪽 그림 칸, 도장·숫자·「이야기용 예시」 표기)은 그대로 두고, 아래 자막 자리를 덮어 제목을 얹는다
lh = int(F.size * 1.22); top = 1160
band = Image.new('RGBA', (1080, 1920 - top), (20, 20, 18, 255)); im.paste(band, (0, top), band); d = ImageDraw.Draw(im)
B = font(64); badge = f'{n}화'; bw = int(d.textlength(badge, font=B)) + 50
d.rounded_rectangle((60, top + 60, 60 + bw, top + 150), radius=8, fill='#FFD43B'); d.text((85, top + 66), badge, font=B, fill='#141412')
d.text((60 + bw + 26, top + 76), '신혼집 인테리어 분투기', font=font(48), fill='#FFD43B')
for i, l in enumerate(lines):
    d.text((60, top + 200 + i * lh), l, font=F, fill='#FFFFFF')
out = f'mk/thumb/{ep}.jpg'; q = 90
while True:
    im.save(out, 'JPEG', quality=q, optimize=True)
    if os.path.getsize(out) < 1_900_000 or q < 60: break
    q -= 8
print(out, os.path.getsize(out) // 1024, 'KB', f'{t:.1f}초 장면')
