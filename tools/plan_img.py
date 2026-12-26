# -*- coding: utf-8 -*-
"""평면도를 그림 파일(무손실 WebP)로 굽는다 (2026-12-26).
   쪽 안에 방 꼭짓점 좌표가 글자로 남지 않게, 도형(SVG) 대신 이 그림을 넣는다. apt_pages.py · catalog_page.py 가 부른다.
   - 수직·수평선은 화소에 맞춰 반듯하게, 사선만 부드럽게. 방 이름·넓이 글자와 jipjini.com 표시도 그림 안에 굽는다.
   - 그림마다 원본의 지문을 넣어 두고, 지문이 같으면 다시 굽지 않는다. 그리는 방식을 바꾸면 VER 를 올린다(전체 다시 굽기).
   필요: pip install pillow numpy cairocffi (libcairo2). 이미 구워진 그림만 있으면 없어도 된다."""
import hashlib, html, io, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VER = "2"
MAXW, MAXH = 928, 1040          # 화면에서 가장 크게 보이는 크기(464×520)의 2배
STRIP = 1 / 34                  # 아래 jipjini.com 표시 줄 높이(도면 폭 대비) — 도면을 가리지 않게 도면 밖에 둔다
MARK = "#C4C9BF"
MAIN = ["#FFFFFF", "#F6F7F4", "#EAF2E6", "#EEF0EB", "#DCDFD8", "#6B7067", "#1C1F1B", MARK]   # 도면에 쓰는 색은 그대로 지킨다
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


def mark_of(svg):
    return hashlib.sha256((VER + svg).encode()).hexdigest()[:12]


def baked_mark(path):
    """그림 끝(XMP)에 적어 둔 지문. 없으면 빈 글자"""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2); f.seek(max(0, f.tell() - 80)); b = f.read()
    except OSError:
        return ""
    m = re.search(rb"jj:([0-9a-f]{12})", b)
    return m.group(1).decode() if m else ""


def draw(svg, **big):
    import cairocffi as C
    from PIL import Image, ImageDraw, ImageFont
    (x0, y0, w, h), s, W, H = frame(svg, **big)
    sf = C.ImageSurface(C.FORMAT_RGB24, W, H); c = C.Context(sf)
    c.set_source_rgb(1, 1, 1); c.paint()
    c.rectangle(0, 0, W, round(h * s)); c.clip()      # 도면 틀 밖으로 나간 벽이 표시 줄을 덮지 않게
    X = lambda v: round((v - x0) * s); Y = lambda v: round((v - y0) * s)
    ink = lambda col: c.set_source_rgb(*(k / 255 for k in rgb(col)))
    texts = []
    for tag, at, inner in re.findall(r"<(polygon|path|rect|text)\b([^>]*?)/?>(?:([^<]*)</text>)?", svg):
        a = dict(re.findall(r'([\w-]+)="([^"]*)"', at))
        if tag == "text":
            texts.append((a, html.unescape(inner))); continue
        if tag == "polygon":
            v = num(a["points"]); subs = [[(X(v[i]), Y(v[i + 1])) for i in range(0, len(v), 2)]]
        elif tag == "rect":
            x, y, rw, rh = (float(a[k]) for k in ("x", "y", "width", "height"))
            subs = [[(X(x), Y(y)), (X(x + rw), Y(y)), (X(x + rw), Y(y + rh)), (X(x), Y(y + rh))]]
        else:
            subs = path(a["d"], X, Y)
        for off, op in ((0, "fill"), (1, "stroke")):
            if op not in a: continue
            lw = max(1, round(float(a.get("stroke-width", 1)) * s)) if off else 0
            o = lw % 2 / 2
            for P in subs:
                c.move_to(P[0][0] + o, P[0][1] + o)
                for px, py in P[1:]: c.line_to(px + o, py + o)
                c.close_path()
            ink(a[op])
            if off: c.set_line_width(lw); c.stroke()
            else:
                c.set_fill_rule(C.FILL_RULE_EVEN_ODD if a.get("fill-rule") == "evenodd" else C.FILL_RULE_WINDING); c.fill()
    sf.flush()
    im = Image.frombuffer("RGB", (W, H), bytes(sf.get_data()), "raw", "BGRX", sf.get_stride(), 1).copy()

    def put(x, y, t, size, wt, col, anchor):
        """글자는 4배로 그려 줄인다 — 작은 글자를 바로 그리면 숫자 사이가 고르지 않다"""
        k = (wt, round(size * 4, 1))
        if k not in _font: _font[k] = ImageFont.truetype(FONTS[wt], k[1])
        l, u, r, b = _font[k].getbbox(t, anchor=anchor)
        x1, y1 = int(x + l / 4) - 2, int(y + u / 4) - 2; bw, bh = int((r - l) / 4) + 6, int((b - u) / 4) + 6
        m = Image.new("L", (bw * 4, bh * 4)); ImageDraw.Draw(m).text(((x - x1) * 4, (y - y1) * 4), t, font=_font[k], fill=255, anchor=anchor)
        im.paste(rgb(col), (x1, y1), m.resize((bw, bh), Image.Resampling.BOX))
    for a, t in texts:
        put((float(a["x"]) - x0) * s, round((float(a["y"]) - y0) * s), t, float(a["font-size"]) * s, a.get("font-weight", "400"), a["fill"], "ms")
    fs = w * s * STRIP * .74
    put(W - 12 * s, H - round(fs * .42), "jipjini.com", fs, "400", MARK, "rs")
    return im


def path(d, X, Y):
    """벽 길(M·L·H·V·Z)만 읽는다. 다른 명령이 나오면 멈춘다 — 조용히 빠뜨리지 않게"""
    out = []; x = y = 0
    for k, v in re.findall(r"([A-Za-z])([^A-Za-z]*)", d):
        n = num(v)
        if k == "M": x, y = n[:2]; out.append([(X(x), Y(y))]); n = n[2:]; k = "L"
        if k == "L":
            for i in range(0, len(n), 2): x, y = n[i], n[i + 1]; out[-1].append((X(x), Y(y)))
        elif k == "H":
            for x in n: out[-1].append((X(x), Y(y)))
        elif k == "V":
            for y in n: out[-1].append((X(x), Y(y)))
        elif k != "Z": raise ValueError("모르는 길 명령 " + k)
    return out


def tidy(im):
    """색을 24개로 줄인다 — 쓰는 색 8개는 그대로, 글자 가장자리 중간색만 가까운 단계로. (Pillow 의 색 줄이기는 비슷한 연한 바탕색끼리 뒤섞어 쓰지 않는다)"""
    import numpy as np
    from PIL import Image
    if "lut" not in _font:
        mix = lambda c, k: [v + (255 - v) * k for v in rgb(c)]
        _font["pal"] = np.array([rgb(c) for c in MAIN] + [mix("#1C1F1B", i / 12) for i in range(1, 12)] + [mix("#6B7067", i / 6) for i in range(1, 6)]).round().astype(np.int32)
        _font["lut"] = np.full(1 << 24, 255, np.uint8)
    pal, lut = _font["pal"], _font["lut"]
    a = np.asarray(im).astype(np.uint32); k = a[..., 0] << 16 | a[..., 1] << 8 | a[..., 2]
    new = np.unique(k[lut[k] == 255])
    if len(new):
        c = np.stack([new >> 16, new >> 8 & 255, new & 255], 1).astype(np.int32)
        lut[new] = ((c[:, None] - pal[None]) ** 2).sum(2).argmin(1)
    return Image.fromarray(pal.astype(np.uint8)[lut[k]], "RGB")


def encode(im, mark):
    b = io.BytesIO(); tidy(im).save(b, "WEBP", lossless=True, quality=100, method=4, xmp=b"jj:" + mark.encode())
    return b.getvalue()


def bake(svg, path_, force=False):
    """svg 와 같은 그림을 path_ 에 둔다. (지문, 폭, 높이, 새로 구웠나) 를 돌려준다"""
    m = mark_of(svg); _, _, W, H = frame(svg)
    if not force and baked_mark(path_) == m:
        return m, W, H, 0
    data = encode(draw(svg), m)
    os.makedirs(os.path.dirname(path_), exist_ok=True)
    tmp = path_ + ".tmp"
    with open(tmp, "wb") as f: f.write(data)
    os.replace(tmp, path_)
    return m, W, H, 1


def _one(job):
    return bake(*job)


def bake_all(jobs):
    """[(svg, 자리, 강제)] 를 처리 장치 수만큼 나눠 굽는다. 결과는 준 순서대로"""
    import multiprocessing as mp
    with mp.Pool() as p:
        return p.map(_one, jobs, chunksize=40)


def inline(svg, alt, **big):
    """파일을 따로 두지 않고 쪽 안에 그림째 넣는다 — 한 파일로 보내는 카탈로그용"""
    import base64
    _, _, W, H = frame(svg, **big)
    return f'<img src="data:image/webp;base64,{base64.b64encode(encode(draw(svg, **big), mark_of(svg))).decode()}" width="{W}" height="{H}" alt="{html.escape(alt)}">'
