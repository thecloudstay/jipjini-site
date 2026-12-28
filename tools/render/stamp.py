# -*- coding: utf-8 -*-
"""고객용 판: 그림에 옅은 표식(watermark.py)을 굽고 아래에 참고용 띠를 덧붙인다(원본은 그대로).  python stamp.py <그림> [그림…]"""
import glob, os, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import watermark
TEXT = '참고용 그림 · 실측과 자재 색상에 따라 달라집니다'
FONTS = [r'C:\Windows\Fonts\malgun.ttf', '/usr/share/fonts/truetype/nanum/NanumGothic.ttf']+sorted(glob.glob('/usr/share/fonts/**/NotoSansCJK*Regular*.ttc', recursive=True))+sorted(glob.glob('/usr/share/fonts/**/Nanum*.ttf', recursive=True))
def stamp(p, out=None):
    im = watermark.mark(Image.open(p), small=False); w, h = im.size; b = round(w*.042); font = next((f for f in FONTS if os.path.exists(f)), None)
    if not font: raise SystemExit('한글 글꼴 없음')
    c = Image.new('RGB', (w, h+b), (255, 255, 255)); c.paste(im, (0, 0)); d = ImageDraw.Draw(c); f = ImageFont.truetype(font, round(b*.46)); d.line((0, h, w, h), fill=(220, 223, 216)); d.text((round(w*.016), h+b/2), TEXT, font=f, fill=(107, 112, 103), anchor='lm')
    out = out or os.path.splitext(p)[0]+'_고객용.png'; return watermark.save(c, out)
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for p in sys.argv[1:]: print('[띠]', stamp(p))
