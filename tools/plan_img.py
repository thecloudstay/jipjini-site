# -*- coding: utf-8 -*-
"""평면도를 그림 파일(손실 WebP)로 굽는다 (2026-12-26). apt_pages.py · catalog_page.py 가 부른다.
   쪽 안에 방 꼭짓점 좌표가 글자로 남지 않게 도형(SVG) 대신 이 그림을 넣는다. 그림에서 되짚어 재기도 어렵게 한다(3판):
   - 가로·세로 배율을 따로 1~2% 바꾸고, 자리마다 1~2% 늘고 줄게 하고, 0.1~0.3도 돌린다. 눈으로는 모르고 치수만 틀어진다.
   - 방 바탕에 아주 옅은 밝기 변화를 넣고 손실 압축한다. 색 하나가 방 하나가 되지 않는다.
   - 어긋남은 그림 이름에서 나온 씨앗으로 정해, 다시 구워도 같은 그림이 나온다.
   방 이름은 자기 방 안에서 벽·창·다른 이름과 가장 먼 자리에 둔다(names).
   그림마다 원본의 지문을 넣어 두고, 지문이 같으면 다시 굽지 않는다. 그리는 방식을 바꾸면 VER 를 올린다(전체 다시 굽기).
   필요: tools/plan_img_requirements.txt (libcairo2 도). 이미 구워진 그림만 있으면 없어도 된다."""
import hashlib, html, io, json, math, os, random, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "tools", "render"))
import watermark
# 2026-12-28 새로 굽거나 바뀐 그림에는 비스듬한 표식(tools/render/watermark.py)이 들어간다. 이미 구운 1만 5천여 장까지 한꺼번에 바꾸려면 VER 를 "4" 로 올린다(저장소가 그만큼 커진다)
VER = "3"
MAXW, MAXH = 928, 1040          # 화면에서 가장 크게 보이는 크기(464×520)의 2배
STRIP = 1 / 34                  # 아래 jipjini.com 표시 줄 높이(도면 폭 대비) — 도면을 가리지 않게 도면 밖에 둔다
MARK = "#C4C9BF"
INK, PENCIL = "#1C1F1B", "#5F655B"
QUALITY = 20                    # 손실 압축 품질. 도면 선은 이만큼 낮춰도 눈으로 구분이 안 된다(2026-12-26 비교). 10 이면 옅은 표식 글자가 뭉개져 20 으로 둔다(2026-12-28)
NAME = (31, 29, 27)             # 방 이름 크기(그림 폭 928 기준). 폭 390 화면에서 그림이 320 으로 줄어 27 이 9.3화소가 된다
SMALL = (25, 23, 21, 19)        # 27 로도 안 들어가는 좁은 방에만
AREA = .8                       # 넓이 글자 크기(이름 대비)
FONTS = {"600": os.path.join(ROOT, "tools", "fonts", "IBMPlexSansKR-SemiBold-한글.ttf"),
         "400": os.path.join(ROOT, "art", "글꼴", "IBMPlexSansKR-Regular.ttf")}
_font = {}
num = lambda s: [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", s)]
rgb = lambda c: tuple(int((c[1:] if len(c) == 7 else "".join(k * 2 for k in c[1:]))[i:i + 2], 16) for i in (0, 2, 4))


def frame(svg, maxw=MAXW, maxh=MAXH):
    """(viewBox, 배율, 그림 폭, 그림 높이)"""
    x, y, w, h = num(re.search(r'viewBox="([^"]+)"', svg).group(1))
    s = min(maxw / w, maxh / (h + w * STRIP))
    return (x, y, w, h), s, round(w * s), round((h + w * STRIP) * s)


def mark_of(svg, rooms):
    return hashlib.sha256((VER + svg + json.dumps(rooms, ensure_ascii=False)).encode()).hexdigest()[:12]


def baked_mark(path):
    """그림 끝(XMP)에 적어 둔 지문. 없으면 빈 글자"""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2); f.seek(max(0, f.tell() - 80)); b = f.read()
    except OSError:
        return ""
    m = re.search(rb"jj:([0-9a-f]{12})", b)
    return m.group(1).decode() if m else ""


def warp(seed, W, H):
    """화소 자리를 살짝 어긋나게 하는 함수. 수직·수평선은 곧은 채로 남는다"""
    r = random.Random(seed); f = lambda a, b: r.uniform(a, b) * r.choice((-1, 1))
    ax = []
    for L in (W, H):
        n = r.uniform(.8, 1.6); k = 2 * math.pi * n / L
        ax.append((.975 * (1 + f(.008, .016)), f(.010, .018) / k, k, r.uniform(0, 6.28)))    # 배율, 흔들림 폭, 주기, 시작
    t = math.radians(f(.1, .3)); ct, st = math.cos(t), math.sin(t)

    def go(x, y):
        x, y = ((v - L / 2) * z + a * math.sin(k * v + p) for v, L, (z, a, k, p) in ((x, W, ax[0]), (y, H, ax[1])))
        return W / 2 + x * ct - y * st, H / 2 + x * st + y * ct
    return go


def shapes(svg, to):
    """도형을 화소 자리로 옮겨 [(종류, 길들, 속성)] 로"""
    out = []
    for tag, at in re.findall(r"<(polygon|path|rect)\b([^>]*?)/?>", svg):
        a = dict(re.findall(r'([\w-]+)="([^"]*)"', at))
        if tag == "polygon":
            v = num(a["points"]); subs = [[to(v[i], v[i + 1]) for i in range(0, len(v), 2)]]
        elif tag == "rect":
            x, y, w, h = (float(a[k]) for k in ("x", "y", "width", "height"))
            subs = [[to(x, y), to(x + w, y), to(x + w, y + h), to(x, y + h)]]
        else:
            subs = path(a["d"], to)
        out.append((tag, subs, a))
    return out


def trace(c, C, subs, a):
    for P in subs:
        c.move_to(*P[0])
        for q in P[1:]: c.line_to(*q)
        c.close_path()
    c.set_fill_rule(C.FILL_RULE_EVEN_ODD if a.get("fill-rule") == "evenodd" else C.FILL_RULE_WINDING)


def zones(sh, W, H, low):
    """칸마다 어느 방인지 적은 표: 0 바깥, 1~ 방 차례, 255 벽·창. 뒤에 그린 방이 앞 방을 덮는다"""
    import cairocffi as C, numpy as np
    sf = C.ImageSurface(C.FORMAT_RGB24, W, H); c = C.Context(sf); c.set_antialias(C.ANTIALIAS_NONE)
    c.set_source_rgb(0, 0, 0); c.paint(); c.rectangle(0, 0, W, low); c.clip(); n = 0
    for tag, subs, a in sh:
        n += tag == "polygon"
        c.set_source_rgb(0, 0, (min(n, 253) if tag == "polygon" else 255) / 255); trace(c, C, subs, a); c.fill()
    sf.flush()
    return np.frombuffer(bytes(sf.get_data()), np.uint8).reshape(H, sf.get_stride())[:, :W * 4:4].copy()


def font(wt, size):
    from PIL import ImageFont
    k = (wt, round(size * 4, 1))
    if k not in _font: _font[k] = ImageFont.truetype(FONTS[wt], k[1])
    return _font[k]


def names(rooms, sh, z, k=1):
    """방 이름 자리 [(글자 줄들, 크기, 세움, 왼, 위, 폭, 높이, 벽·창에 걸린 비율)].
       자기 방 안에서 둘레 여백이 가장 넓은 자리를 찾는다. 안 들어가면 넓이를 빼고, 옆으로 세우고, 글자를 줄인다"""
    import numpy as np
    D = 2; g = z[::D, ::D].copy(); out = []; H, W = g.shape
    polys = [s for t, s, _ in sh if t == "polygon"]

    def spot(free, bw, bh, x0, y0, cx, cy):
        """여백 m 을 둘러도 빈 자리가 있는 가장 큰 m. 같은 여백이면 방 가운데에 가까운 자리"""
        S = np.zeros((free.shape[0] + 1, free.shape[1] + 1), np.int32); S[1:, 1:] = (~free).cumsum(0).cumsum(1)
        def fit(m):
            w, h = math.ceil(bw / D) + 2 * m, math.ceil(bh / D) + 2 * m
            if h > free.shape[0] or w > free.shape[1]: return None
            y, x = np.nonzero(S[h:, w:] - S[:-h, w:] - S[h:, :-w] + S[:-h, :-w] == 0)
            if not len(y): return None
            i = ((x + w / 2 - cx) ** 2 + (y + h / 2 - cy) ** 2).argmin()
            return (x[i] + m + x0) * D, (y[i] + m + y0) * D
        lo, best = 1, fit(1)                  # 벽에서 적어도 2화소
        if best is None: return None
        hi = max(free.shape)
        while hi - lo > 1:
            m = (lo + hi) // 2; r = fit(m)
            if r is None: hi = m
            else: lo, best = m, r
        return best

    for i, name, area in sorted(rooms, key=lambda r: r[2]):       # 좁은 방부터 자리를 잡는다
        xs, ys = [q[0] / D for q in polys[i][0]], [q[1] / D for q in polys[i][0]]
        x0, y0 = max(0, int(min(xs))), max(0, int(min(ys))); x1, y1 = min(W, int(max(xs)) + 2), min(H, int(max(ys)) + 2)
        free = g[y0:y1, x0:x1] == i + 1; cy, cx = (np.nonzero(free)[j].mean() if free.any() else 0 for j in (0, 1))
        two, one = [name, f"{area:.1f}㎡"], [name]
        tries = [(two, f, 0) for f in NAME] + [(one, f, 0) for f in NAME] + [(two, f, 1) for f in NAME] + [(one, f, 1) for f in NAME] + [(one, f, r) for f in SMALL for r in (0, 1)]
        hit = None
        for t, f, r in tries:
            bw, bh = box(t, f * k)
            if r: bw, bh = bh, bw
            hit = spot(free, bw, bh, x0, y0, cx, cy)
            if hit: break
        if not hit:                           # 끝내 안 들어가면 벽·다른 이름에 가장 덜 걸리는 자리에 두되, 절반도 자기 방에 못 들면 뺀다
            t, f, r = one, SMALL[0], 0; bw, bh = box(t, f * k); w, h = math.ceil(bw / D), math.ceil(bh / D)
            a, b = max(0, x0 - w), max(0, y0 - h); G = g[b:y1 + h, a:x1 + w]
            cost = np.where(G == i + 1, 0, np.where(G == 254, 99, np.where(G == 255, 12, 1))); S = np.zeros((G.shape[0] + 1, G.shape[1] + 1), np.int32); S[1:, 1:] = cost.cumsum(0).cumsum(1)
            R = S[h:, w:] - S[:-h, w:] - S[h:, :-w] + S[:-h, :-w]
            y, x = np.unravel_index(R.argmin(), R.shape); hit = ((x + a) * D, (y + b) * D)
        x, y = hit; bx = g[y // D:math.ceil((y + bh) / D), x // D:math.ceil((x + bw) / D)]
        if (bx == i + 1).mean() < .5: continue        # 옆방에 놓이면 틀린 이름이 된다. 이런 칸은 설명 글에만 적는다
        out.append((t, f * k, r, x, y, bw, bh, float((bx == 255).mean())))
        bx[bx != 255] = 254                   # 다음 이름이 피해 간다
    return out


def box(t, f):
    """글자 묶음의 폭·높이"""
    return max(font("600", f).getlength(t[0]) / 4, font("400", f * AREA).getlength(t[1]) / 4 if len(t) > 1 else 0) + 2, f * (.95 if len(t) < 2 else 2.0)


def draw(svg, rooms, seed, info=None, **big):
    """rooms: [(방 차례, 이름, 넓이)] — 이름을 적을 방만"""
    import cairocffi as C, numpy as np
    from PIL import Image, ImageDraw
    (x0, y0, w, h), s, W, H = frame(svg, **big); low = round(h * s); go = warp(seed, W, low)
    sh = shapes(svg, lambda x, y: go((x - x0) * s, (y - y0) * s))
    sf = C.ImageSurface(C.FORMAT_RGB24, W, H); c = C.Context(sf)
    c.set_source_rgb(1, 1, 1); c.paint()
    c.rectangle(0, 0, W, low); c.clip()      # 도면 틀 밖으로 나간 벽이 표시 줄을 덮지 않게
    for _, subs, a in sh:
        for op in ("fill", "stroke"):
            if op not in a: continue
            trace(c, C, subs, a); c.set_source_rgb(*(k / 255 for k in rgb(a[op])))
            if op == "fill": c.fill()
            else: c.set_line_width(max(1.3, float(a.get("stroke-width", 1)) * s)); c.stroke()
    sf.flush()
    a = np.frombuffer(bytes(sf.get_data()), np.uint8).reshape(H, -1, 4)[:, :W, 2::-1].astype(np.float32)
    z = zones(sh, W, H, low)
    a -= (grain(seed, W, H) * ((z > 0) & (z < 255)))[..., None]
    im = Image.fromarray(a.clip(0, 255).round().astype(np.uint8), "RGB")

    def put(x, y, t, size, wt, col, anchor, turn=(0, 0, 0)):
        """글자는 4배로 그려 줄인다 — 작은 글자를 바로 그리면 숫자 사이가 고르지 않다. turn: (세움, 묶음 왼쪽, 묶음 아래)"""
        l, u, r, b = font(wt, size).getbbox(t, anchor=anchor)
        x1, y1 = int(x + l / 4) - 2, int(y + u / 4) - 2; bw, bh = int((r - l) / 4) + 6, int((b - u) / 4) + 6
        m = Image.new("L", (bw * 4, bh * 4)); ImageDraw.Draw(m).text(((x - x1) * 4, (y - y1) * 4), t, font=font(wt, size), fill=255, anchor=anchor)
        m = m.resize((bw, bh), Image.Resampling.BOX)
        if turn[0]: m = m.transpose(Image.Transpose.ROTATE_90); x1, y1 = round(turn[1] + y1), round(turn[2] - x1 - bw)
        im.paste(rgb(col), (x1, y1), m)
    L = names(rooms, sh, z, W / MAXW if W > MAXW else 1)
    for t, f, r, x, y, bw, bh, _ in L:
        # 세운 글자는 (0,0) 에 눕혀 그린 뒤 돌려 붙인다
        X, Y, B = (0, 0, bh) if r else (x, y, bw); T = (r, x, y + bh)
        put(X + B / 2, Y + f * .85, t[0], f, "600", INK, "ms", T)
        if len(t) > 1: put(X + B / 2, Y + f * 1.85, t[1], f * AREA, "400", PENCIL, "ms", T)
    if info is not None: info.update(이름=L, 칸=z, 도형=sh)
    im = watermark.mark(im, "", (0, 0, W, low), size=W / 36, small=False)
    fs = w * s * STRIP * .74
    put(W - 12 * s, H - round(fs * .42), "jipjini.com", fs, "400", MARK, "rs")
    return im


def grain(seed, W, H):
    """방 바탕의 옅은 밝기 변화(0~5단계). 넓은 물결이라 눈에 안 띄고 용량도 거의 안 든다"""
    import numpy as np
    r = random.Random(seed + "결"); g = 0; y, x = np.ogrid[:H, :W]
    for _ in range(3):
        t, k = r.uniform(0, 6.28), 2 * math.pi / r.uniform(150, 420)
        g = g + np.sin(k * (x * math.cos(t) + y * math.sin(t)) + r.uniform(0, 6.28))
    return (g / 3 * 2.5 + 2.5).astype(np.float32)


def path(d, to):
    """벽 길(M·L·H·V·Z)만 읽는다. 다른 명령이 나오면 멈춘다 — 조용히 빠뜨리지 않게"""
    out = []; x = y = 0
    for k, v in re.findall(r"([A-Za-z])([^A-Za-z]*)", d):
        n = num(v)
        if k == "M": x, y = n[:2]; out.append([to(x, y)]); n = n[2:]; k = "L"
        if k == "L":
            for i in range(0, len(n), 2): x, y = n[i], n[i + 1]; out[-1].append(to(x, y))
        elif k == "H":
            for x in n: out[-1].append(to(x, y))
        elif k == "V":
            for y in n: out[-1].append(to(x, y))
        elif k != "Z": raise ValueError("모르는 길 명령 " + k)
    return out


def encode(im, mark):
    b = io.BytesIO(); im.save(b, "WEBP", quality=QUALITY, method=6, xmp=b"jj:" + mark.encode())
    return b.getvalue()


def seed_of(path_):
    return "/".join(os.path.normpath(path_).split(os.sep)[-2:])


def bake(svg, rooms, path_, force=False):
    """평면도 그림을 path_ 에 둔다. (지문, 폭, 높이, 새로 구웠나) 를 돌려준다"""
    m = mark_of(svg, rooms); _, _, W, H = frame(svg)
    if not force and baked_mark(path_) == m:
        return m, W, H, 0
    data = encode(draw(svg, rooms, seed_of(path_)), m)
    os.makedirs(os.path.dirname(path_), exist_ok=True)
    tmp = path_ + ".tmp"
    with open(tmp, "wb") as f: f.write(data)
    os.replace(tmp, path_)
    return m, W, H, 1


def _one(job):
    return bake(*job)


def bake_all(jobs):
    """[(svg, 방 이름들, 자리, 강제)] 를 처리 장치 수만큼 나눠 굽는다. 결과는 준 순서대로"""
    import multiprocessing as mp
    with mp.Pool() as p:
        return p.map(_one, jobs, chunksize=40)


def inline(svg, rooms, alt, **big):
    """파일을 따로 두지 않고 쪽 안에 그림째 넣는다 — 한 파일로 보내는 카탈로그용"""
    import base64
    _, _, W, H = frame(svg, **big)
    return f'<img src="data:image/webp;base64,{base64.b64encode(encode(draw(svg, rooms, alt, **big), mark_of(svg, rooms))).decode()}" width="{W}" height="{H}" alt="{html.escape(alt)}">'
