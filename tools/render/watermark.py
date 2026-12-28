# -*- coding: utf-8 -*-
"""도면·그림 표식(파이썬 쪽, 2026-12-28 대표 「워터마크 항상 박도록 할 것」). 누리집 쪽 assets/watermark.js 와 같은 글·각도·간격이다 — 모양을 바꾸면 둘을 같이 고친다.
  python watermark.py <그림> [그림…] [--번호 주문번호] [--칸 왼,위,오른,아래]      그 자리에 구워 넣는다(이미 들어 있으면 건너뜀)
글: 「집지니 jipjini.com · 번호 · 날짜」, 번호가 없으면 「집지니 jipjini.com」만. 번호는 --번호 또는 환경값 JJ_MARK_ID. 이름·전화·동호수는 넣지 않는다(clean 이 버림).
쓰는 곳: stamp.py(완성 그림 고객용 판) · page.py(시안 쪽 표지) · plan_skp.py, skp.py(스케치업 파일) · tools/plan_img.py(단지 쪽·카탈로그 평면도)"""
import datetime, glob, math, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
NAME = '집지니 jipjini.com'; ANGLE = 30; ALPHA = .11; INK = (28, 31, 27); TAG = 'jjwm'      # TAG: 그림 파일에 남기는 꼬리표(두 번 굽지 않게, 시험이 이것으로 확인)
FONTS = [os.path.join(ROOT, 'art', '글꼴', 'IBMPlexSansKR-Bold.ttf'), os.path.join(ROOT, 'tools', 'fonts', 'IBMPlexSansKR-SemiBold-한글.ttf'), r'C:\Windows\Fonts\malgunbd.ttf', r'C:\Windows\Fonts\malgun.ttf']
def clean(v): v = str(v or '').strip(); return v if re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{2,31}', v, re.A) and re.search(r'\d', v, re.A) else ''
def text(no=None, date=None):
    no = clean(no if no is not None else os.environ.get('JJ_MARK_ID')); d = date or (datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(hours=9)).strftime('%Y-%m-%d'); return f'{NAME} · {no} · {d}' if no else NAME
def font(size):
    from PIL import ImageFont
    f = next((f for f in FONTS+sorted(glob.glob('/usr/share/fonts/**/NotoSansCJK*Bold*.ttc', recursive=True))+sorted(glob.glob('/usr/share/fonts/**/Nanum*.ttf', recursive=True)) if os.path.exists(f)), None)
    if not f: raise SystemExit('한글 글꼴 없음')
    return ImageFont.truetype(f, size)
def mark(im, no=None, box=None, alpha=ALPHA, size=None):
    """그림에 표식을 구운 새 그림. box 를 주면 그 칸 안에만, size 는 글자 크기(화소)"""
    from PIL import Image, ImageDraw
    im = im.convert('RGB'); x0, y0, x1, y1 = box or (0, 0, *im.size); w, h = x1-x0, y1-y0; t = text(no); fs = size or max(w, h)/54; f = font(max(8, round(fs*2))); sw = max(1, round(fs*2*.07)); l, u, r, b = f.getbbox(t, anchor='mm', stroke_width=sw)
    tile = Image.new('LA', (r-l+8, b-u+8), (255, 0)); d = ImageDraw.Draw(tile); d.text((4-l, 4-u), t, font=f, anchor='mm', fill=(INK[0], 255), stroke_width=sw, stroke_fill=(255, 255)); L = (r-l)/2+fs*3.2      # 두 배로 그려 돌린 뒤 줄인다
    tile = tile.rotate(ANGLE, Image.Resampling.BICUBIC, expand=True, fillcolor=(255, 0)); tile = tile.resize((max(1, tile.width//2), max(1, tile.height//2)), Image.Resampling.BOX); g, a = tile.split(); a = a.point(lambda v: round(v*alpha)); tile = Image.merge('RGB', (g, g, g))
    out = im.crop((x0, y0, x1, y1)); dy = fs*5; q = math.radians(ANGLE); c, s = math.cos(q), math.sin(q); R = math.hypot(w, h)/2; J = math.ceil(R/dy); K = math.ceil(R/L)+1
    for j in range(-J, J+1):
        for i in range(-K, K+1):
            p, v = (i+(.5 if j % 2 else 0))*L, j*dy; x, y = w/2+p*c+v*s, h/2-p*s+v*c
            if -tile.width/2 < x < w+tile.width/2 and -tile.height/2 < y < h+tile.height/2: out.paste(tile, (round(x-tile.width/2), round(y-tile.height/2)), a)
    im.paste(out, (x0, y0)); return im
def tagged(p):
    from PIL import Image
    i = Image.open(p).info; return TAG in str(i.get('xmp', b'')) or TAG in str(i.get('comment', b'')) or TAG in i
def save(im, p, **k):
    """표식을 구운 그림을 꼬리표와 함께 저장"""
    e = os.path.splitext(p)[1].lower()
    if e == '.png':
        from PIL.PngImagePlugin import PngInfo
        n = PngInfo(); n.add_text(TAG, '1'); im.save(p, pnginfo=n)
    elif e == '.webp': im.save(p, 'WEBP', **{'quality': 86, 'method': 6, **k}, xmp=TAG.encode())
    else: im.save(p, 'JPEG', **{'quality': 90, **k}, comment=TAG.encode())
    return p
def skp(m, no, at, layer):
    """스케치업 파일: 집 앞 바닥에 글 하나 + 파일 정보에 출처. 글은 「집지니 표식」 태그에 두어 도면을 고칠 때 가려지지 않게 끌 수 있고, 파일 정보는 남는다. at: 인치 좌표"""
    t = text(no); m.add_text(t, at, layer=layer, display_leader=False); m.set_model_attributes({'출처': t}, '집지니 표식'); return t
def in_skp(M): return any(NAME in x.text for x in M.root.texts) and NAME in str(M.attribute_dictionaries.get('집지니 표식'))      # 다시 읽은 파일에 글과 출처가 둘 다 있나
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); a = sys.argv[1:]; opt = {}
    for k in ('--번호', '--칸'):
        if k in a: i = a.index(k); opt[k] = a[i+1]; del a[i:i+2]
    if not a: print(__doc__); sys.exit(1)
    from PIL import Image
    if opt.get('--번호') and not clean(opt['--번호']): sys.exit('번호 모양이 아님(영문자로 시작하고 숫자가 든 것만): 이름·전화·동호수는 넣지 않습니다')
    for p in a:
        if tagged(p): print('[표식] 이미 있음', p); continue
        save(mark(Image.open(p), opt.get('--번호'), tuple(map(int, opt['--칸'].split(','))) if '--칸' in opt else None), p); print('[표식]', p)
