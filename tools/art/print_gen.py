# -*- coding: utf-8 -*-
r"""화면 속 인쇄물·화면 재생물 조판 — 간판·도장·통장·계약서·영수증·집지니 화면·휴대전화 화면을 필로(Pillow)로 직접 찍는다.

틀(이 파일)과 글(art/인쇄물/<화>_글.json)을 나눴다 — 같은 틀에서 ko·ja·en 글만 바꿔 찍는다. 글이 빈 칸은 찍지 않고 틀만 나온다.
출력: art/인쇄물/<화>/<항목>_<말>.png (정면 평면 그림, 종이·간판 밖은 투명) + 대장 art/인쇄물/<화>_인쇄물.json
      + 점검 도구가 읽는 갈래 대장 art/점검/인쇄물.json · art/점검/화면재생물.json (요약 숫자).
글꼴: 오픈 글꼴 사용권(OFL 1.1, 상업·수정 가능) 공개 글꼴만. 노드 꾸러미 창고의 폰트소스 묶음을 받아 하나의 TTF 로 합쳐
      art/글꼴/ 에 둔다(사용권 원문 art/글꼴/OFL_*.txt). 대표 컴퓨터도 저장소를 받으면 같은 글꼴로 찍힌다.
      글꼴에 없는 글자는 나눔고딕 → 노토 산스 CJK(있으면) 순으로 한 글자씩 대신 찍고, 그래도 없으면 「깨짐」으로 기록한다.
실제 회사·은행·상표 이름은 쓰지 않는다(새봄은행·새봄 공인중개사·은행나무맨션·셀인 반상회는 지어낸 이름). 집지니는 우리 서비스라 실제 이름·색을 쓴다.

  python print_gen.py 글꼴받기                       → art/글꼴/*.ttf (npm 필요, 한 번만)
  python print_gen.py 찍기 [--화 s01L] [--말 ko] [--만 간판_부동산]
  python print_gen.py 견본 [--출력 /mnt/user-data/outputs/보고/print/print_견본.jpg]
  python print_gen.py 자체검사
"""
import argparse, glob, hashlib, json, math, os, shutil, subprocess, sys, tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
글꼴폴더 = os.path.join(ROOT, "art", "글꼴")
인쇄폴더 = os.path.join(ROOT, "art", "인쇄물")

# 글꼴 이름 → (꾸러미, 굵기, 파일, 글꼴 가족 이름)
글꼴표 = {
    "도현":          ("do-hyeon", 400, "DoHyeon-Regular.ttf", "Do Hyeon"),
    "블랙한산스":    ("black-han-sans", 400, "BlackHanSans-Regular.ttf", "Black Han Sans"),
    "나눔명조":      ("nanum-myeongjo", 400, "NanumMyeongjo-Regular.ttf", "Nanum Myeongjo"),
    "나눔명조_굵게": ("nanum-myeongjo", 800, "NanumMyeongjo-ExtraBold.ttf", "Nanum Myeongjo ExtraBold"),
    "나눔고딕코딩":  ("nanum-gothic-coding", 400, "NanumGothicCoding-Regular.ttf", "NanumGothicCoding"),
    "나눔고딕":      ("nanum-gothic", 400, "NanumGothic-Regular.ttf", "Nanum Gothic"),
    "나눔고딕_굵게": ("nanum-gothic", 700, "NanumGothic-Bold.ttf", "Nanum Gothic Bold"),
    "나눔고딕_아주": ("nanum-gothic", 800, "NanumGothic-ExtraBold.ttf", "Nanum Gothic ExtraBold"),
    "플렉스":        ("ibm-plex-sans-kr", 400, "IBMPlexSansKR-Regular.ttf", "IBM Plex Sans KR"),
    "플렉스_굵게":   ("ibm-plex-sans-kr", 700, "IBMPlexSansKR-Bold.ttf", "IBM Plex Sans KR Bold"),
    "나눔펜":        ("nanum-pen-script", 400, "NanumPenScript-Regular.ttf", "Nanum Pen Script"),
}
대신글꼴 = ["나눔고딕", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", r"C:\Windows\Fonts\malgun.ttf"]

# 집지니 사이트 색(css/new.css)
먹 = (28, 31, 27); 연필 = (107, 112, 103); 선색 = (220, 223, 216); 초록 = (31, 94, 46); 옅은바탕 = (243, 245, 240); 흰 = (255, 255, 255)
도장빨강 = (196, 52, 44)


# ───────────────────────── 글꼴 받기 ─────────────────────────
def 글꼴받기(강제=False):
    """npm pack @fontsource/<꾸러미> → 쪼개진 woff 조각을 굵기별로 합쳐 TTF 하나로. 사용권 원문도 복사."""
    from fontTools.ttLib import TTFont
    from fontTools.merge import Merger
    os.makedirs(글꼴폴더, exist_ok=True)
    받은 = {}
    tmp = tempfile.mkdtemp(prefix="글꼴_")
    try:
        for 이름, (pkg, w, 파일, _) in 글꼴표.items():
            out = os.path.join(글꼴폴더, 파일)
            if os.path.exists(out) and not 강제:
                continue
            d = os.path.join(tmp, pkg)
            if pkg not in 받은:
                os.makedirs(d, exist_ok=True)
                subprocess.run(["npm", "pack", f"@fontsource/{pkg}", "--silent"], cwd=d, check=True, capture_output=True, shell=(os.name == "nt"))
                tgz = glob.glob(os.path.join(d, "*.tgz"))[0]
                import tarfile
                with tarfile.open(tgz) as t:
                    t.extractall(d, filter="data") if sys.version_info >= (3, 12) else t.extractall(d)
                lic = os.path.join(d, "package", "LICENSE")
                if os.path.exists(lic):
                    shutil.copy(lic, os.path.join(글꼴폴더, f"OFL_{pkg}.txt"))
                받은[pkg] = d
            fs = sorted(glob.glob(os.path.join(d, "package", "files", f"{pkg}-[0-9]*-{w}-normal.woff")))
            fs += [p for p in glob.glob(os.path.join(d, "package", "files", f"{pkg}-latin*-{w}-normal.woff"))]
            parts = []
            for i, f in enumerate(fs):
                t = TTFont(f); t.flavor = None
                p = os.path.join(d, f"_p{w}_{i}.ttf"); t.save(p); parts.append(p)
            Merger().merge(parts).save(out)
            _줄이기(out)
            print("글꼴", 이름, "→", os.path.relpath(out, ROOT), f"{os.path.getsize(out) // 1024}KB")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _쓸글자():
    """남길 글자: 기본 라틴·문장부호·기호, 한글 자모, 완성형 한글 2,350자(KS X 1001), 가나, 몇 가지 한자(印).
    저장소를 가볍게(글꼴 11개 28MB → 약 7MB) — 2,350자 밖 글자는 「깨짐」 검사에 걸리면 대신 글꼴로 찍힌다."""
    u = set(range(0x20, 0x7F)) | set(range(0xA0, 0x100)) | set(range(0x2000, 0x2070)) | set(range(0x20A0, 0x20D0))
    for a, b in ((0x2100, 0x2200), (0x2200, 0x2300), (0x2460, 0x2500), (0x2500, 0x2700), (0x3000, 0x3100), (0x3130, 0x3190),
                 (0x3200, 0x3300), (0x3380, 0x3400), (0xFF00, 0xFFF0), (0x3040, 0x3100)):
        u |= set(range(a, b))
    for c in range(0xAC00, 0xD7A4):
        try:
            if len(chr(c).encode("euc-kr")) == 2: u.add(c)   # 8바이트 조합 표기는 2,350자 밖
        except UnicodeEncodeError:
            pass
    u |= {ord(c) for c in "印"}
    return u


def _줄이기(path):
    from fontTools import subset
    from fontTools.ttLib import TTFont
    f = TTFont(path)
    o = subset.Options(); o.layout_features = ["*"]; o.name_IDs = ["*"]; o.notdef_outline = True; o.glyph_names = False; o.hinting = False; o.desubroutinize = True
    sb = subset.Subsetter(o); sb.populate(unicodes=_쓸글자()); sb.subset(f)
    f.save(path)


# ───────────────────────── 글 쓰기 도구 ─────────────────────────
_캐시 = {}
_글자표 = {}


def 글꼴경로(이름):
    if 이름 in 글꼴표:
        return os.path.join(글꼴폴더, 글꼴표[이름][2])
    return 이름


def 글꼴(이름, 크기):
    k = (이름, int(크기))
    if k not in _캐시:
        _캐시[k] = ImageFont.truetype(글꼴경로(이름), int(크기))
    return _캐시[k]


def 글자있음(이름, ch):
    p = 글꼴경로(이름)
    if p not in _글자표:
        try:
            from fontTools.ttLib import TTFont
            t = TTFont(p, fontNumber=0, lazy=True); _글자표[p] = set(t.getBestCmap().keys())
        except Exception:
            _글자표[p] = None
    s = _글자표[p]
    return True if s is None else (ord(ch) in s or ch in " \n\t")


class 기록장:
    def __init__(self): self.깨짐 = []; self.넘침 = []; self.글꼴 = set()


기록 = 기록장()


def _토막(이름, 글):
    """글을 (글꼴이름, 토막) 으로 — 없는 글자는 대신 글꼴로."""
    out = []
    for ch in 글:
        f = 이름
        if not 글자있음(이름, ch):
            f = next((c for c in 대신글꼴 if os.path.exists(글꼴경로(c)) and 글자있음(c, ch)), None)
            if f is None:
                기록.깨짐.append((이름, ch)); f = 이름
        if out and out[-1][0] == f: out[-1][1] += ch
        else: out.append([f, ch])
    return out


def 글폭(이름, 크기, 글):
    return sum(글꼴(f, 크기).getlength(t) for f, t in _토막(이름, 글))


def 쓰기(dr, xy, 글, 이름, 크기, 색, 기준="la", 자간=0.0):
    """한 줄 쓰기. 기준: l/m/r + a(위)/m(가운데)/s(바탕선). 자간: 글자 크기 대비 추가 간격."""
    if not 글: return 0
    기록.글꼴.add(이름)
    폭 = 글폭(이름, 크기, 글) + 자간 * 크기 * max(0, len(글) - 1)
    x, y = xy
    if 기준[0] == "m": x -= 폭 / 2
    elif 기준[0] == "r": x -= 폭
    asc, desc = 글꼴(이름, 크기).getmetrics()
    if 기준[1] == "m":   # 눈에 보이는 가운데(「가」 글자 상자 기준)
        b = 글꼴(이름, 크기).getbbox("가", anchor="la"); y -= (b[1] + b[3]) / 2
    elif 기준[1] == "s": y -= asc
    for f, t in _토막(이름, 글):
        F = 글꼴(f, 크기)
        if 자간:
            for ch in t:
                dr.text((x, y), ch, font=F, fill=색); x += F.getlength(ch) + 자간 * 크기
        else:
            dr.text((x, y), t, font=F, fill=색); x += F.getlength(t)
    return 폭


def 맞춰쓰기(dr, 상자, 글, 이름, 크기, 색, 정렬="l", 세로="m", 최소=10, 자간=0.0, 줄간=1.35, 이름표=""):
    """상자(x0,y0,x1,y1) 안에 들어가게 크기를 줄여 쓴다(여러 줄은 \n). 최소보다 작아져야 하면 넘침으로 기록."""
    if not 글: return 크기
    x0, y0, x1, y1 = 상자; W, H = x1 - x0, y1 - y0
    줄들 = 글.split("\n")
    k = 크기
    while k > 최소:
        폭 = max(글폭(이름, k, s) + 자간 * k * max(0, len(s) - 1) for s in 줄들)
        if 폭 <= W and k * 줄간 * len(줄들) <= H * 1.02: break
        k -= 1
    폭 = max(글폭(이름, k, s) + 자간 * k * max(0, len(s) - 1) for s in 줄들)
    if 폭 > W + 1 or k * 줄간 * (len(줄들) - 1) + k > H + 2:
        기록.넘침.append((이름표 or 글[:12], round(폭), W))
    if len(줄들) == 1 and 세로 == "m":
        x = x0 if 정렬 == "l" else ((x0 + x1) / 2 if 정렬 == "m" else x1)
        쓰기(dr, (x, (y0 + y1) / 2), 글, 이름, k, 색, 정렬 + "m", 자간)
        return k
    전체 = k * 줄간 * (len(줄들) - 1) + k
    y = y0 + (H - 전체) / 2 if 세로 == "m" else (y0 if 세로 == "t" else y1 - 전체)
    for s in 줄들:
        x = x0 if 정렬 == "l" else ((x0 + x1) / 2 if 정렬 == "m" else x1)
        쓰기(dr, (x, y), s, 이름, k, 색, 정렬 + "a", 자간); y += k * 줄간
    return k


def 줄바꿈(글, 이름, 크기, 폭):
    """폭에 맞게 낱말 단위로 줄을 나눈다(한국어는 띄어쓰기 기준)."""
    out = []
    for 문단 in 글.split("\n"):
        cur = ""
        for w in 문단.split(" "):
            t = (cur + " " + w).strip()
            if 글폭(이름, 크기, t) <= 폭 or not cur: cur = t
            else: out.append(cur); cur = w
        out.append(cur)
    return out


def 둥근(dr, 상자, r, 채움=None, 선=None, 굵기=1):
    dr.rounded_rectangle(상자, radius=r, fill=채움, outline=선, width=굵기)


def 종이(W, H, 바탕=(250, 248, 240), 테=(206, 200, 186), 모=6):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    둥근(dr, (0, 0, W - 1, H - 1), 모, 바탕 + (255,), 테 + (255,), 2)
    return im, dr


# ───────────────────────── 인쇄물 틀 ─────────────────────────
def 틀_간판_가로(g, W=1600, H=350):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    판 = (90, 150, 150)
    둥근(dr, (0, 0, W - 1, H - 1), 10, (62, 108, 110, 255))          # 바깥 틀(진한 청록)
    둥근(dr, (16, 16, W - 17, H - 17), 6, 판 + (255,))
    dr.rectangle((16, H - 86, W - 17, H - 17), fill=(244, 240, 226, 255))   # 아래 흰 띠
    # 왼쪽 동그라미 표(집 모양 — 상표 아님)
    cx, cy, r = 150, (H - 86) // 2 + 8, 82
    dr.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(244, 240, 226, 255))
    dr.polygon([(cx - 46, cy + 2), (cx, cy - 42), (cx + 46, cy + 2)], fill=판 + (255,))
    dr.rectangle((cx - 32, cy + 2, cx + 32, cy + 44), fill=판 + (255,))
    dr.rectangle((cx - 9, cy + 16, cx + 9, cy + 44), fill=(244, 240, 226, 255))
    맞춰쓰기(dr, (270, 26, W - 60, H - 100), g.get("상호", ""), "도현", 190, (250, 247, 236), "m", 이름표="간판 상호", 자간=0.04)
    맞춰쓰기(dr, (60, H - 82, W - 520, H - 22), g.get("작은글", ""), "도현", 46, (52, 92, 94), "l", 이름표="간판 작은글")
    맞춰쓰기(dr, (W - 500, H - 78, W - 50, H - 26), g.get("꼬리", ""), "나눔고딕_굵게", 30, (96, 120, 118), "r", 이름표="간판 꼬리")
    return im


def 틀_간판_돌출(g, W=420, H=630):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    둥근(dr, (0, 0, W - 1, H - 1), 12, (62, 108, 110, 255))
    둥근(dr, (14, 14, W - 15, H - 15), 8, (246, 242, 228, 255))
    dr.rectangle((14, 14, W - 15, 130), fill=(90, 150, 150, 255))
    dr.rectangle((14, H - 110, W - 15, H - 15), fill=(196, 72, 58, 255))
    맞춰쓰기(dr, (30, 24, W - 30, 122), g.get("위", ""), "도현", 84, (250, 247, 236), "m", 이름표="돌출 위")
    세로 = g.get("세로", "")
    if 세로:
        n = len(세로); 칸 = (H - 260) / n
        for i, ch in enumerate(세로):
            맞춰쓰기(dr, (40, 140 + i * 칸, W - 40, 140 + (i + 1) * 칸), ch, "블랙한산스", int(칸 * 0.86), (196, 72, 58), "m", 이름표="돌출 세로")
    맞춰쓰기(dr, (30, H - 104, W - 30, H - 22), g.get("아래", ""), "도현", 58, (250, 247, 236), "m", 이름표="돌출 아래")
    return im


def 틀_준공표지(g, W=1000, H=700):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    둥근(dr, (0, 0, W - 1, H - 1), 14, (120, 96, 62, 255))           # 동판 테
    둥근(dr, (18, 18, W - 19, H - 19), 8, (184, 156, 104, 255))       # 동판 면
    둥근(dr, (38, 38, W - 39, H - 39), 4, None, (140, 112, 70, 255), 4)
    for x, y in ((60, 60), (W - 60, 60), (60, H - 60), (W - 60, H - 60)):
        dr.ellipse((x - 11, y - 11, x + 11, y + 11), fill=(130, 104, 66, 255))
    맞춰쓰기(dr, (90, 80, W - 90, 250), g.get("단지", ""), "나눔명조_굵게", 130, (74, 54, 30), "m", 이름표="준공 단지", 자간=0.06)
    dr.line((140, 280, W - 140, 280), fill=(120, 94, 58, 255), width=4)
    줄 = g.get("줄", [])
    for i, s in enumerate(줄):
        맞춰쓰기(dr, (150, 310 + i * 110, W - 150, 400 + i * 110), s, "나눔명조_굵게", 62, (74, 54, 30), "l", 이름표="준공 줄")
    return im


def _거친도장(mask, 씨앗, 구멍=0.10):
    """도장 마스크(L)에 잉크 빠짐·번짐을 넣는다(씨앗 고정)."""
    W, H = mask.size
    r = np.random.RandomState(씨앗)
    a = np.asarray(mask).astype(np.float32) / 255
    # 큰 빠짐(낮은 주파수) + 작은 점
    lo = r.rand(H // 24 + 2, W // 24 + 2).astype(np.float32)
    lo = np.asarray(Image.fromarray((lo * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)).astype(np.float32) / 255
    hi = r.rand(H, W).astype(np.float32)
    빠짐 = (lo < 구멍 * 2.2) & (hi < 0.55) | (hi < 구멍 * 0.5)
    a = np.where(빠짐, a * 0.0, a)
    m = Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    return m.point(lambda v: 255 if v > 110 else 0)


def 틀_도장_1999(g, W=720, H=720, 씨앗=1999):
    m = Image.new("L", (W, H), 0); dr = ImageDraw.Draw(m)
    pad = 60
    둥근(dr, (pad, pad + 90, W - pad, H - pad - 90), 30, None, 255, 22)
    둥근(dr, (pad + 34, pad + 124, W - pad - 34, H - pad - 124), 18, None, 255, 8)
    맞춰쓰기(dr, (pad + 60, pad + 150, W - pad - 60, H // 2 + 40), g.get("큰글", ""), "블랙한산스", 150, 255, "m", 이름표="도장 1999")
    맞춰쓰기(dr, (pad + 60, H // 2 + 44, W - pad - 60, H - pad - 140), g.get("작은글", ""), "블랙한산스", 84, 255, "m", 이름표="도장 27살")
    m = _거친도장(m, 씨앗).rotate(-8, resample=Image.BICUBIC, expand=False)
    im = Image.new("RGBA", (W, H), 도장빨강 + (0,)); im.putalpha(m.point(lambda v: 235 if v > 127 else 0))
    return im


def 틀_도장_복선(g, W=640, H=320, 씨앗=303):
    m = Image.new("L", (W, H), 0); dr = ImageDraw.Draw(m)
    dr.rectangle((40, 40, W - 40, H - 40), outline=255, width=18)
    맞춰쓰기(dr, (80, 70, W - 80, H - 70), g.get("글", ""), "블랙한산스", 150, 255, "m", 이름표="도장 복선")
    m = _거친도장(m, 씨앗).rotate(6, resample=Image.BICUBIC, expand=False)
    im = Image.new("RGBA", (W, H), 도장빨강 + (0,)); im.putalpha(m.point(lambda v: 235 if v > 127 else 0))
    return im


def _작은도장(im, xy, r, 글, 씨앗):
    m = Image.new("L", (r * 2 + 8, r * 2 + 8), 0); d = ImageDraw.Draw(m)
    d.ellipse((4, 4, r * 2 + 4, r * 2 + 4), outline=255, width=max(3, r // 9))
    맞춰쓰기(d, (r * 0.45 + 4, r * 0.45 + 4, r * 1.55 + 4, r * 1.55 + 4), 글, "블랙한산스", int(r * 0.8), 255, "m", 최소=6, 이름표="작은도장")
    m = _거친도장(m, 씨앗, 0.06)
    lay = Image.new("RGBA", m.size, 도장빨강 + (0,)); lay.putalpha(m.point(lambda v: 210 if v > 127 else 0))
    im.alpha_composite(lay, (int(xy[0] - r - 4), int(xy[1] - r - 4)))


def 틀_계약서(g, W=1240, H=1754):
    im, dr = 종이(W, H)
    맞춰쓰기(dr, (120, 110, W - 120, 220), g.get("제목", ""), "나눔명조_굵게", 78, 먹, "m", 이름표="계약서 제목", 자간=0.12)
    if g.get("제목"): dr.line((330, 232, W - 330, 232), fill=먹, width=3)
    y = 290
    for s in 줄바꿈(g.get("머리", ""), "나눔명조", 30, W - 240) if g.get("머리") else []:
        쓰기(dr, (120, y), s, "나눔명조", 30, 먹); y += 46
    y = max(y + 30, 420)
    표 = g.get("표", []); 칸높이 = 86
    dr.rectangle((120, y, W - 120, y + 칸높이 * len(표)), outline=먹, width=3)
    for i, (k, v) in enumerate(표):
        yy = y + i * 칸높이
        if i: dr.line((120, yy, W - 120, yy), fill=먹, width=2)
        dr.rectangle((122, yy + 1, 330, yy + 칸높이 - 1), fill=(236, 232, 220))
        맞춰쓰기(dr, (130, yy + 8, 320, yy + 칸높이 - 8), k, "나눔명조_굵게", 32, 먹, "m", 이름표="계약서 표 머리")
        맞춰쓰기(dr, (350, yy + 8, W - 140, yy + 칸높이 - 8), v, "나눔명조", 32, 먹, "l", 이름표="계약서 표")
    dr.line((330, y, 330, y + 칸높이 * len(표)), fill=먹, width=2)
    y += 칸높이 * len(표) + 60
    for s in g.get("조항", []):
        for t in 줄바꿈(s, "나눔명조", 30, W - 240) if s else []:
            쓰기(dr, (120, y), t, "나눔명조", 30, 먹); y += 46
        y += 14
    y = max(y + 40, H - 520)
    맞춰쓰기(dr, (120, y, W - 120, y + 60), g.get("날짜", ""), "나눔명조_굵게", 36, 먹, "m", 이름표="계약서 날짜")
    y += 110
    for i, s in enumerate(g.get("서명", [])):
        if not s: continue
        맞춰쓰기(dr, (300, y + i * 90, W - 360, y + i * 90 + 60), s, "나눔명조", 36, 먹, "l", 이름표="계약서 서명")
        쓰기(dr, (W - 330, y + i * 90 + 10), "(인)", "나눔명조", 32, 연필)
        _작은도장(im, (W - 300, y + i * 90 + 30), 38, "印", 50 + i)
    return im


def 틀_통장_표지(g, W=780, H=1300):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    둥근(dr, (0, 0, W - 1, H - 1), 22, (46, 96, 92, 255))
    dr.rectangle((0, 150, W, 170), fill=(214, 190, 120, 255))       # 금색 띠 대신 옅은 겨자 띠
    dr.rectangle((0, H - 250, W, H - 236), fill=(214, 190, 120, 255))
    맞춰쓰기(dr, (60, 40, W - 60, 140), g.get("은행", ""), "나눔명조_굵게", 76, (244, 238, 220), "m", 이름표="통장 은행", 자간=0.1)
    맞춰쓰기(dr, (60, 200, W - 60, 290), g.get("종류", ""), "나눔명조_굵게", 64, (244, 238, 220), "m", 이름표="통장 종류")
    # 가운데(약 300~1000)는 통장 얼굴 자리라 비워 둔다
    맞춰쓰기(dr, (60, H - 220, W - 60, H - 150), g.get("계좌", ""), "나눔고딕코딩", 50, (244, 238, 220), "m", 이름표="통장 계좌")
    맞춰쓰기(dr, (60, H - 130, W - 60, H - 70), g.get("꼬리", ""), "나눔고딕", 30, (190, 206, 198), "m", 이름표="통장 꼬리")
    return im


def _도트글(im, xy, 글, 크기, 색, 기준="la", 간격=3, 점=1.15):
    """통장 인자기(도트 프린터) 느낌 — 글을 마스크로 그린 뒤 격자 점으로 다시 찍는다."""
    if not 글: return
    폭 = int(글폭("나눔고딕코딩_굵게" if False else "나눔고딕코딩", 크기, 글)) + 8
    m = Image.new("L", (폭, int(크기 * 1.4)), 0); d = ImageDraw.Draw(m)
    쓰기(d, (4, 0), 글, "나눔고딕코딩", 크기, 255)
    a = np.asarray(m)
    x0, y0 = xy
    if 기준[0] == "r": x0 -= 폭
    elif 기준[0] == "m": x0 -= 폭 / 2
    dr = ImageDraw.Draw(im)
    for yy in range(0, a.shape[0], 간격):
        for xx in range(0, a.shape[1], 간격):
            if a[yy:yy + 간격, xx:xx + 간격].mean() > 70:
                cx, cy = x0 + xx + 간격 / 2, y0 + yy + 간격 / 2
                dr.ellipse((cx - 점, cy - 점, cx + 점, cy + 점), fill=색)


def 틀_통장_속지(g, W=1500, H=900):
    im, dr = 종이(W, H, (246, 244, 234), (196, 194, 180), 8)
    for i in range(0, H, 34):   # 옅은 무늬 줄
        dr.line((20, i, W - 20, i), fill=(236, 238, 226), width=1)
    머리 = g.get("머리", []); 줄 = g.get("줄", [])
    xs = [40, 220, 560, 860, 1160, W - 40]
    dr.rectangle((30, 40, W - 30, 110), fill=(208, 226, 216))
    for i, s in enumerate(머리):
        맞춰쓰기(dr, (xs[i] + 8, 48, xs[i + 1] - 8, 104), s, "나눔고딕_굵게", 30, (46, 96, 92), "m", 이름표="속지 머리")
    for x in xs[1:-1]:
        dr.line((x, 40, x, H - 70), fill=(190, 206, 198), width=2)
    dr.rectangle((30, 40, W - 30, H - 70), outline=(150, 176, 168), width=3)
    y = 128
    for r_ in 줄:
        for i, s in enumerate(r_):
            if not s: continue
            if i in (2, 3, 4):
                _도트글(im, (xs[i + 1] - 16, y), s, 34, (40, 44, 60, 255), "ra")
            else:
                _도트글(im, (xs[i] + 14, y), s, 34, (40, 44, 60, 255), "la")
        y += 82
    if g.get("쪽"):
        쓰기(dr, (W - 40, H - 52), g["쪽"], "나눔고딕", 28, (150, 160, 150), "ra")
    return im


def 틀_영수증(g, W=640, H=1600):
    im, dr = 종이(W, H, (252, 250, 244), (200, 196, 182), 4)
    dr.rectangle((24, 24, W - 25, H - 25), outline=(196, 72, 58), width=3)
    맞춰쓰기(dr, (40, 60, W - 40, 170), g.get("제목", ""), "나눔명조_굵게", 86, (196, 72, 58), "m", 이름표="영수증 제목")
    맞춰쓰기(dr, (50, 210, W - 50, 280), g.get("받는이", ""), "나눔명조", 40, 먹, "l", 이름표="영수증 받는이")
    dr.line((50, 290, W - 50, 290), fill=(196, 72, 58), width=2)
    맞춰쓰기(dr, (50, 320, W - 50, 420), g.get("금액", ""), "나눔펜", 74, (34, 46, 88), "m", 이름표="영수증 금액")
    맞춰쓰기(dr, (50, 420, W - 50, 480), g.get("숫자", ""), "나눔고딕코딩", 40, (34, 46, 88), "m", 이름표="영수증 숫자")
    맞춰쓰기(dr, (50, 520, W - 50, 660), g.get("내용", ""), "나눔명조", 34, 먹, "l", 줄간=1.6, 이름표="영수증 내용")
    y = 720
    for k, v in g.get("칸", []):
        dr.rectangle((50, y, W - 50, y + 110), outline=(196, 72, 58), width=2)
        dr.line((210, y, 210, y + 110), fill=(196, 72, 58), width=2)
        맞춰쓰기(dr, (60, y + 10, 200, y + 100), k, "나눔명조_굵게", 38, 먹, "m", 이름표="영수증 칸")
        맞춰쓰기(dr, (230, y + 10, W - 70, y + 100), v, "나눔펜", 56, (34, 46, 88), "l", 이름표="영수증 칸값")
        y += 110
    맞춰쓰기(dr, (50, H - 420, W - 50, H - 350), g.get("날짜", ""), "나눔명조", 38, 먹, "m", 이름표="영수증 날짜")
    맞춰쓰기(dr, (50, H - 300, W - 200, H - 230), g.get("영수인", ""), "나눔명조_굵게", 40, 먹, "l", 이름표="영수증 영수인")
    if g.get("영수인"): _작은도장(im, (W - 130, H - 262), 58, "印", 77)
    return im


def 집지니표(dr, x, y, 크기=40, 글=True):
    둥근(dr, (x, y, x + 크기, y + 크기), max(3, 크기 // 10), 초록)
    쓰기(dr, (x + 크기 / 2, y + 크기 / 2), "집", "플렉스_굵게", int(크기 * 0.62), 흰, "mm")
    if 글: 쓰기(dr, (x + 크기 + 크기 * 0.3, y + 크기 / 2), "집지니", "플렉스_굵게", int(크기 * 0.62), 먹, "lm")


def 틀_출력물_예상공사비(g, W=1240, H=1754):
    im, dr = 종이(W, H, (255, 255, 255), (214, 216, 210), 4)
    if any(v for v in g.values() if isinstance(v, str)): 집지니표(dr, 100, 90, 56)
    맞춰쓰기(dr, (W - 560, 96, W - 100, 140), g.get("문서번호", ""), "플렉스", 26, 연필, "r", 이름표="출력 번호")
    dr.line((100, 180, W - 100, 180), fill=선색, width=2)
    맞춰쓰기(dr, (100, 220, W - 100, 310), g.get("제목", ""), "플렉스_굵게", 70, 먹, "l", 이름표="출력 제목")
    맞춰쓰기(dr, (100, 320, W - 100, 370), g.get("단지", ""), "플렉스", 32, 연필, "l", 이름표="출력 단지")
    큰 = g.get("큰줄", ["", ""])
    둥근(dr, (100, 420, W - 100, 600), 4, 옅은바탕, 선색, 2)
    맞춰쓰기(dr, (140, 450, 620, 570), 큰[0], "플렉스", 44, 연필, "l", 이름표="출력 큰줄")
    맞춰쓰기(dr, (620, 440, W - 140, 580), 큰[1], "플렉스_굵게", 104, 먹, "r", 이름표="출력 금액")
    y = 680
    공 = [(k, v) for k, v in g.get("공종", [])]
    최대 = max([float(v) for k, v in 공 if str(v).strip()] or [1])
    for k, v in 공:
        맞춰쓰기(dr, (100, y, 380, y + 70), k, "플렉스", 32, 먹, "l", 이름표="출력 공종")
        if str(v).strip():
            L = (W - 100 - 400 - 160) * float(v) / 최대
            dr.rectangle((400, y + 22, 400 + L, y + 48), fill=(196, 208, 196) if k != 공[0][0] else (196, 208, 196))
            맞춰쓰기(dr, (W - 250, y, W - 100, y + 70), f"{int(float(v)):,}", "플렉스_굵게", 32, 먹, "r", 이름표="출력 값")
        dr.line((100, y + 70, W - 100, y + 70), fill=선색, width=1)
        y += 80
    맞춰쓰기(dr, (100, y + 20, W - 100, y + 70), g.get("단위", ""), "플렉스", 26, 연필, "l", 이름표="출력 단위")
    dr.line((100, H - 150, W - 100, H - 150), fill=선색, width=2)
    맞춰쓰기(dr, (100, H - 130, W - 100, H - 80), g.get("꼬리", ""), "플렉스", 26, 연필, "l", 이름표="출력 꼬리")
    return im


# ───────────────────────── 화면 재생물 틀 ─────────────────────────
def _노트북틀(W, H, 주소, 탭글="집지니", 어둡게=False):
    """단순한 브라우저 틀(실제 브라우저 상표 없음). → (im, dr, 내용 시작 y)"""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    바탕 = (34, 38, 46) if 어둡게 else (226, 229, 224)
    둥근(dr, (0, 0, W - 1, H - 1), 10, 바탕 + (255,))
    dr.rectangle((0, 56, W, 110), fill=((46, 51, 60) if 어둡게 else (246, 247, 244)) + (255,))
    for i, c in enumerate([(214, 104, 92), (226, 182, 88), (126, 178, 104)]):
        dr.ellipse((22 + i * 28, 20, 38 + i * 28, 36), fill=c)
    return im, dr, 110


def 틀_화면_집지니_검색(g, W=1440, H=900):
    im, dr, top = _노트북틀(W, H, g.get("주소", ""))
    둥근(dr, (130, 6, 470, 56), 8, (246, 247, 244))
    if g.get("제목"): 집지니표(dr, 148, 17, 26, False)
    맞춰쓰기(dr, (186, 14, 460, 50), "집지니 · " + g.get("제목", "") if g.get("제목") else "", "플렉스", 20, 먹, "l", 이름표="탭")
    둥근(dr, (130, 66, W - 40, 100), 17, 흰, 선색)
    맞춰쓰기(dr, (156, 68, W - 60, 98), g.get("주소", ""), "플렉스", 20, 연필, "l", 이름표="주소")
    dr.rectangle((0, top, W, H), fill=흰)
    # 머리줄
    집지니표(dr, 70, top + 26, 40)
    x = W - 70
    for s in reversed(g.get("메뉴", [])):
        if not s: continue
        w = 글폭("플렉스", 22, s); 쓰기(dr, (x, top + 46), s, "플렉스", 22, 먹, "rm"); x -= w + 46
    dr.line((0, top + 92, W, top + 92), fill=선색, width=2)
    맞춰쓰기(dr, (70, top + 140, W - 70, top + 210), g.get("제목", ""), "플렉스_굵게", 56, 먹, "l", 이름표="검색 제목")
    맞춰쓰기(dr, (70, top + 222, W - 70, top + 262), g.get("설명", ""), "플렉스", 24, 연필, "l", 이름표="검색 설명")
    둥근(dr, (70, top + 300, W - 70, top + 372), 4, 흰, 먹, 2)
    맞춰쓰기(dr, (100, top + 310, W - 320, top + 362), g.get("검색", ""), "플렉스", 32, 먹, "l", 이름표="검색칸")
    if g.get("검색"):
        x = 100 + 글폭("플렉스", 32, g["검색"]) + 4; dr.rectangle((x, top + 318, x + 3, top + 354), fill=먹)   # 글쓰기 막대
    둥근(dr, (W - 250, top + 308, W - 80, top + 364), 4, 초록)
    맞춰쓰기(dr, (W - 240, top + 312, W - 90, top + 360), "찾기" if g.get("검색") else "", "플렉스_굵게", 26, 흰, "m", 이름표="찾기")
    y = top + 400
    for i, (a, b) in enumerate(g.get("결과", [])):
        if i == 0: dr.rectangle((70, y, W - 70, y + 92), fill=옅은바탕)
        dr.line((70, y + 92, W - 70, y + 92), fill=선색, width=1)
        맞춰쓰기(dr, (96, y + 12, 700, y + 52), a, "플렉스_굵게", 28, 먹, "l", 이름표="결과")
        맞춰쓰기(dr, (96, y + 52, 900, y + 84), b, "플렉스", 20, 연필, "l", 이름표="결과 설명")
        if i == 0 and g.get("단추"):
            둥근(dr, (W - 300, y + 22, W - 96, y + 70), 4, None, 초록, 2)
            맞춰쓰기(dr, (W - 290, y + 26, W - 106, y + 66), g["단추"], "플렉스_굵게", 22, 초록, "m", 이름표="단추")
        y += 92
    return im


def 틀_화면_집지니_금액(g, W=1440, H=900):
    """금액 칸(형광펜 자리)의 상자는 대장 「자리」에 적는다."""
    im, dr, top = _노트북틀(W, H, g.get("주소", ""))
    둥근(dr, (130, 6, 470, 56), 8, (246, 247, 244))
    if g.get("단지"): 집지니표(dr, 148, 17, 26, False)
    맞춰쓰기(dr, (186, 14, 460, 50), g.get("단지", ""), "플렉스", 20, 먹, "l", 이름표="탭")
    둥근(dr, (130, 66, W - 40, 100), 17, 흰, 선색)
    맞춰쓰기(dr, (156, 68, W - 60, 98), g.get("주소", ""), "플렉스", 20, 연필, "l", 이름표="주소")
    dr.rectangle((0, top, W, H), fill=흰)
    집지니표(dr, 70, top + 26, 40)
    dr.line((0, top + 92, W, top + 92), fill=선색, width=2)
    맞춰쓰기(dr, (70, top + 126, W - 70, top + 186), g.get("단지", ""), "플렉스_굵게", 48, 먹, "l", 이름표="금액 단지")
    맞춰쓰기(dr, (70, top + 194, W - 70, top + 230), g.get("부제", ""), "플렉스", 22, 연필, "l", 이름표="금액 부제")
    칸 = g.get("금액칸", ["", "", ""])
    박스 = (70, top + 260, 760, top + 500)
    둥근(dr, 박스, 4, 옅은바탕, 선색, 2)
    맞춰쓰기(dr, (104, top + 284, 560, top + 330), 칸[0], "플렉스", 30, 연필, "l", 이름표="금액칸0")
    if 칸[1]:
        w = 글폭("플렉스_굵게", 20, 칸[1]) + 24
        둥근(dr, (104, top + 338, 104 + w, top + 370), 3, None, 연필, 2)
        쓰기(dr, (104 + w / 2, top + 354), 칸[1], "플렉스_굵게", 20, 연필, "mm")
    숫자상자 = (104, top + 386, 740, top + 476)
    k = 맞춰쓰기(dr, 숫자상자, 칸[2], "플렉스_굵게", 80, 먹, "l", 이름표="금액 숫자")
    숫자폭 = 글폭("플렉스_굵게", k, 칸[2]) if 칸[2] else 0
    가 = 글꼴("플렉스_굵게", k).getbbox("가", anchor="la"); 중 = (숫자상자[1] + 숫자상자[3]) / 2
    글위, 글아래 = int(중 - (가[3] - 가[1]) / 2), int(중 + (가[3] - 가[1]) / 2)
    # 오른쪽: 공종별 막대
    공 = g.get("공종", [])
    x0, x1 = 820, W - 70
    y = top + 262
    최대 = max([v for _, v in 공] or [1])
    for 이름, v in 공:
        맞춰쓰기(dr, (x0, y + 2, x0 + 150, y + 34), 이름, "플렉스", 20, 먹, "l", 이름표="공종")
        L = (x1 - x0 - 260) * v / 최대
        dr.rectangle((x0 + 160, y + 9, x0 + 160 + L, y + 27), fill=(31, 94, 46) if v == 최대 else (182, 198, 184))
        if 이름: 쓰기(dr, (x1, y + 18), f"{v:,}", "플렉스", 20, 연필, "rm")
        y += 30
    y = max(y, top + 500) + 28
    맞춰쓰기(dr, (70, y, 900, y + 34), g.get("주석", ""), "플렉스", 20, 연필, "l", 이름표="금액 주석")
    둥근(dr, (70, y + 60, 380, y + 120), 4, 초록)
    맞춰쓰기(dr, (80, y + 64, 370, y + 116), g.get("단추", ""), "플렉스_굵게", 26, 흰, "m", 이름표="금액 단추")
    im.info["자리"] = {"형광펜": [숫자상자[0] - 6, 글위 - 6, int(숫자상자[0] + 숫자폭) + 6, 글아래 + 6], "금액칸": list(박스)}
    return im


def 틀_화면_새벽_열린탭(g, W=1440, H=900):
    """새벽 3시 노트북 — 어두운 틀, 구석 탭 하나에 4,001만 원(복선). 탭 상자는 대장 「자리」에."""
    im, dr, top = _노트북틀(W, H, "", 어둡게=True)
    탭 = g.get("탭", [])
    x = 130; 자리 = {}
    폭들 = [150, 360, 300, 220]
    for i, s in enumerate(탭):
        w = 폭들[i] if i < len(폭들) else 220
        활성 = i == 0
        둥근(dr, (x, 8, x + w, 56), 8, (58, 64, 76) if 활성 else (40, 45, 54))
        if i == 1 and s:
            둥근(dr, (x + 12, 20, x + 36, 44), 4, 초록); 쓰기(dr, (x + 24, 32), "집", "플렉스_굵게", 15, 흰, "mm")
            맞춰쓰기(dr, (x + 46, 14, x + w - 14, 50), s, "플렉스_굵게", 20, (236, 238, 230), "l", 이름표="복선 탭")
            자리["복선탭"] = [x, 8, x + w, 56]
        else:
            맞춰쓰기(dr, (x + 16, 14, x + w - 14, 50), s, "플렉스", 19, (170, 176, 184), "l", 이름표="탭")
        x += w + 6
    둥근(dr, (130, 66, W - 40, 100), 17, (34, 38, 46), (70, 76, 88))
    맞춰쓰기(dr, (156, 68, W - 60, 98), g.get("주소", ""), "플렉스", 20, (150, 156, 166), "l", 이름표="주소")
    dr.rectangle((0, top, W, H), fill=(28, 32, 40))
    둥근(dr, (W // 2 - 380, H // 2 - 36, W // 2 + 380, H // 2 + 36), 36, (44, 49, 60), (70, 76, 88), 2)
    맞춰쓰기(dr, (W // 2 - 340, H // 2 - 26, W // 2 + 340, H // 2 + 26), g.get("검색칸", ""), "플렉스", 24, (128, 134, 146), "l", 이름표="검색칸")
    맞춰쓰기(dr, (W - 200, H - 60, W - 30, H - 24), g.get("시각", ""), "플렉스", 22, (128, 134, 146), "r", 이름표="시각")
    im.info["자리"] = 자리
    return im


def _폰틀(W, H, 시각, 어둡게=False):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    둥근(dr, (0, 0, W - 1, H - 1), 64, ((20, 22, 26) if 어둡게 else (252, 252, 250)) + (255,))
    색 = (236, 236, 236) if 어둡게 else 먹
    쓰기(dr, (70, 52), 시각, "나눔고딕_굵게", 30, 색, "lm")
    dr.rounded_rectangle((W - 120, 40, W - 70, 64), 6, outline=색, width=3); dr.rectangle((W - 114, 46, W - 86, 58), fill=색)
    dr.ellipse((W // 2 - 14, 38, W // 2 + 14, 66), fill=(20, 22, 26))   # 카메라 구멍
    return im, dr


def 틀_화면_계산기(g, W=720, H=1560):
    im, dr = _폰틀(W, H, g.get("시각", ""), 어둡게=True)
    맞춰쓰기(dr, (50, 300, W - 50, 380), g.get("식", ""), "나눔고딕", 54, (150, 154, 160), "r", 이름표="계산식")
    맞춰쓰기(dr, (40, 390, W - 50, 560), g.get("값", ""), "나눔고딕", 150, (246, 246, 246), "r", 이름표="계산값")
    # 둥근 네모 자판, 연산 칸은 탁한 청록(특정 휴대전화 계산기 모양을 따르지 않음)
    키 = [["AC", "( )", "%", "÷"], ["7", "8", "9", "×"], ["4", "5", "6", "-"], ["1", "2", "3", "+"], ["0", "00", ".", "="]]
    s = (W - 80) / 4
    for r_, row in enumerate(키):
        for c, k in enumerate(row):
            cx = 40 + s * c + s / 2; cy = 640 + r_ * (s + 4) + s / 2
            색 = (78, 136, 132) if c == 3 else ((88, 92, 98) if r_ == 0 else (50, 53, 58))
            둥근(dr, (cx - s / 2 + 8, cy - s / 2 + 8, cx + s / 2 - 8, cy + s / 2 - 8), 26, 색)
            if k == "-":
                dr.rounded_rectangle((cx - 20, cy - 3, cx + 20, cy + 3), 2, fill=(246, 246, 246))
            else:
                쓰기(dr, (cx, cy), k, "나눔고딕", 52 if len(k) < 2 else 40, (246, 246, 246), "mm")
    return im


카페색 = (214, 118, 62)   # 셀인 반상회 주황(지어낸 카페 색)


def 틀_화면_셀인카페_첫화면(g, W=720, H=1560):
    im, dr = _폰틀(W, H, g.get("시각", ""))
    dr.rectangle((0, 100, W, 420), fill=카페색 + (255,))
    맞춰쓰기(dr, (50, 170, W - 50, 260), g.get("카페", ""), "나눔고딕_아주", 64, 흰, "l", 이름표="카페 이름")
    맞춰쓰기(dr, (50, 270, W - 50, 320), g.get("부제", ""), "나눔고딕", 28, (252, 232, 214), "l", 이름표="카페 부제")
    if g.get("단추"):
        둥근(dr, (50, 340, 250, 396), 28, 흰); 맞춰쓰기(dr, (60, 344, 240, 392), g["단추"], "나눔고딕_굵게", 26, 카페색, "m", 이름표="가입")
    x = 50
    for i, s in enumerate(g.get("탭", [])):
        if not s: continue
        w = 글폭("나눔고딕_굵게", 30, s)
        쓰기(dr, (x, 470), s, "나눔고딕_굵게", 30, 먹 if i == 1 else 연필, "lm")
        if i == 1: dr.rectangle((x, 500, x + w, 506), fill=카페색)
        x += w + 46
    dr.line((0, 510, W, 510), fill=선색, width=2)
    y = 540
    for a, b in g.get("글", []):
        if not a and not b: y += 150; continue
        ls = 줄바꿈(a, "나눔고딕_굵게", 32, W - 100)[:2]
        for t in ls:
            쓰기(dr, (50, y), t, "나눔고딕_굵게", 32, 먹); y += 44
        쓰기(dr, (50, y + 6), b, "나눔고딕", 24, 연필); y += 60
        dr.line((50, y, W - 50, y), fill=선색, width=1); y += 30
        if y > H - 120: 기록.넘침.append(("카페 글 목록", y, H)); break
    return im


def 틀_화면_셀인카페_외계어글(g, W=720, H=1560):
    im, dr = _폰틀(W, H, g.get("시각", ""))
    dr.rectangle((0, 100, W, 190), fill=흰); dr.line((0, 190, W, 190), fill=선색, width=2)
    쓰기(dr, (50, 145), "‹", "나눔고딕_굵게", 52, 먹, "lm")
    맞춰쓰기(dr, (110, 115, W - 50, 175), g.get("카페", ""), "나눔고딕_굵게", 32, 카페색, "l", 이름표="카페")
    y = 230
    for t in 줄바꿈(g.get("제목", ""), "나눔고딕_아주", 40, W - 100) if g.get("제목") else []:
        쓰기(dr, (50, y), t, "나눔고딕_아주", 40, 먹); y += 54
    y += 8
    if g.get("글쓴이"):
        dr.ellipse((50, y, 100, y + 50), fill=(232, 214, 196)); 쓰기(dr, (116, y + 25), g["글쓴이"], "나눔고딕", 24, 연필, "lm")
    y += 80; dr.line((50, y, W - 50, y), fill=선색, width=1); y += 30
    for 문단 in g.get("본문", []):
        for t in 줄바꿈(문단, "나눔고딕", 30, W - 100) if 문단 else []:
            쓰기(dr, (50, y), t, "나눔고딕", 30, 먹); y += 46
        y += 22
    y += 10; dr.rectangle((0, y, W, y + 14), fill=옅은바탕); y += 44
    for a, b in g.get("댓글", []):
        if not a: continue
        dr.ellipse((50, y, 90, y + 40), fill=(214, 222, 228))
        for t in 줄바꿈(a, "나눔고딕", 28, W - 220)[:2]:
            쓰기(dr, (110, y + 4), t, "나눔고딕", 28, 먹); y += 40
        쓰기(dr, (110, y + 6), b, "나눔고딕", 22, 연필); y += 60
        if y > H - 60: 기록.넘침.append(("외계어 글", y, H)); break
    return im


# ───────────────────────── 셀 화면 양식(2차, 90년대 셀 그림체에 맞춘 화면) ─────────────────────────
# 왜: 요즘 웹 화면(가는 회색 글자·얇은 선·둥근 그림자)을 노트북에 납작하게 붙이니 그림과 따로 놀았다(대표 지적 2026-12-01).
# 규칙: ① 가는 먹선 테(셀 그림 선 굵기 — 화면이 화면 속에서 1/3~1/4 로 줄어드니 조판에선 5~6px)
#       ② 셀 물감처럼 제한된 색 5가지(크림·먹·집지니 초록·연초록·주홍) — 그러데이션·그림자 없음
#       ③ 글자는 굵고 큼직하게(멀리서도 읽힘, 본문 최소 34px@1440) — 가는 회색 글자 금지, 한 화면에 꼭 읽혀야 할 것만
#       ④ 둘레 18px 은 바탕색만(화면 가장자리 안쪽 여백 — 덮개가 테두리와 겹쳐도 글이 잘리지 않음)
셀크림 = (243, 235, 211); 셀먹 = (27, 27, 27); 셀초록 = (31, 94, 46); 셀연초록 = (169, 196, 154); 셀주홍 = (200, 71, 58); 셀밤 = (34, 40, 62); 셀밤밝 = (64, 74, 104)
셀선 = 6


def _셀틀(W, H, 바탕, 모=12):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    둥근(dr, (0, 0, W - 1, H - 1), 모, 바탕 + (255,))
    return im, dr


def _셀상자(dr, 상자, 채움, 굵기=셀선, r=6):
    둥근(dr, 상자, r, 채움, 셀먹, 굵기)


def 틀_셀화면_집지니_검색(g, W=1440, H=900):
    im, dr = _셀틀(W, H, 셀크림)
    dr.rectangle((0, 0, W, 120), fill=셀초록); dr.line((0, 120, W, 120), fill=셀먹, width=셀선)
    if g.get("제목"):
        _셀상자(dr, (60, 26, 128, 94), 셀크림, 4); 쓰기(dr, (94, 60), "집", "블랙한산스", 46, 셀초록, "mm")
        쓰기(dr, (150, 60), "집지니", "블랙한산스", 54, 셀크림, "lm")
    맞춰쓰기(dr, (60, 160, W - 60, 260), g.get("제목", ""), "블랙한산스", 84, 셀먹, "l", 이름표="셀 검색 제목")
    _셀상자(dr, (60, 290, W - 330, 400), (255, 252, 240))
    k = 맞춰쓰기(dr, (96, 300, W - 360, 390), g.get("검색", ""), "도현", 64, 셀먹, "l", 이름표="셀 검색칸")
    if g.get("검색"):
        x = 96 + 글폭("도현", k, g["검색"]) + 8; dr.rectangle((x, 316, x + 7, 374), fill=셀먹)
    _셀상자(dr, (W - 300, 290, W - 60, 400), 셀초록)
    맞춰쓰기(dr, (W - 290, 300, W - 70, 390), "찾기" if g.get("검색") else "", "블랙한산스", 60, 셀크림, "m", 이름표="셀 찾기")
    y = 440
    for i, (a, b) in enumerate(g.get("결과", [])[:3]):
        _셀상자(dr, (60, y, W - 60, y + 130), 셀연초록 if i == 0 else 셀크림, 셀선 if i == 0 else 4)
        맞춰쓰기(dr, (96, y + 10, 900 if i == 0 else W - 100, y + 70), a, "블랙한산스", 54, 셀먹, "l", 이름표="셀 결과")
        맞춰쓰기(dr, (96, y + 72, 900 if i == 0 else W - 100, y + 120), b.split(" · ")[0] + (" · " + b.split(" · ")[-1] if " · " in b else ""), "도현", 38, 셀먹, "l", 이름표="셀 결과 설명")
        if i == 0 and g.get("단추"):
            _셀상자(dr, (W - 400, y + 26, W - 96, y + 104), 셀주홍)
            맞춰쓰기(dr, (W - 390, y + 30, W - 106, y + 100), g["단추"], "블랙한산스", 46, 셀크림, "m", 이름표="셀 단추")
        y += 150
    return im


def 틀_셀화면_집지니_금액(g, W=1440, H=900):
    """한 화면에 꼭 읽혀야 할 것은 「4,001만 원」 하나 — 숫자를 화면 폭 절반 넘게. 공종 막대는 큰 넷만."""
    im, dr = _셀틀(W, H, 셀크림)
    dr.rectangle((0, 0, W, 120), fill=셀초록); dr.line((0, 120, W, 120), fill=셀먹, width=셀선)
    if g.get("단지"):
        _셀상자(dr, (60, 26, 128, 94), 셀크림, 4); 쓰기(dr, (94, 60), "집", "블랙한산스", 46, 셀초록, "mm")
        쓰기(dr, (150, 60), "집지니", "블랙한산스", 54, 셀크림, "lm")
    맞춰쓰기(dr, (60, 150, W - 60, 240), g.get("단지", ""), "블랙한산스", 76, 셀먹, "l", 이름표="셀 금액 단지")
    칸 = g.get("금액칸", ["", "", ""])
    박스 = (60, 270, 860, 640)
    _셀상자(dr, 박스, (255, 252, 240))
    맞춰쓰기(dr, (100, 290, 600, 370), 칸[0], "도현", 56, 셀먹, "l", 이름표="셀 금액칸0")
    if 칸[1]:
        w = 글폭("블랙한산스", 40, 칸[1]) + 36
        _셀상자(dr, (620, 298, 620 + w, 362), 셀주홍, 4); 쓰기(dr, (620 + w / 2, 330), 칸[1], "블랙한산스", 40, 셀크림, "mm")
    숫자상자 = (96, 400, 836, 610)
    k = 맞춰쓰기(dr, 숫자상자, 칸[2], "블랙한산스", 170, 셀먹, "l", 이름표="셀 금액 숫자")
    숫자폭 = 글폭("블랙한산스", k, 칸[2]) if 칸[2] else 0
    가 = 글꼴("블랙한산스", k).getbbox("가", anchor="la"); 중 = (숫자상자[1] + 숫자상자[3]) / 2
    글위, 글아래 = int(중 - (가[3] - 가[1]) / 2), int(중 + (가[3] - 가[1]) / 2)
    공 = list(g.get("공종", []))
    공 = sorted(공, key=lambda t: -t[1])[:4]   # 큰 넷만(작은 공종은 화면에서 읽히지 않음)
    x0, x1 = 910, W - 60; y = 280; 최대 = max([v for _, v in 공] or [1])
    for 이름, v in 공:
        맞춰쓰기(dr, (x0, y, x0 + 130, y + 60), 이름, "도현", 42, 셀먹, "l", 이름표="셀 공종")
        L = (x1 - x0 - 150) * v / 최대
        _셀상자(dr, (x0 + 140, y + 10, x0 + 140 + max(L, 20), y + 52), 셀초록 if v == 최대 else 셀연초록, 4, 3)
        y += 72
    if g.get("단추"):
        _셀상자(dr, (60, 690, 560, 800), 셀주홍)
        맞춰쓰기(dr, (70, 700, 550, 790), g["단추"], "블랙한산스", 56, 셀크림, "m", 이름표="셀 금액 단추")
    맞춰쓰기(dr, (600, 700, W - 60, 790), (g.get("주석", "").split(" · ")[0]), "도현", 44, 셀먹, "l", 이름표="셀 금액 주석")
    im.info["자리"] = {"형광펜": [숫자상자[0] - 6, 글위 - 6, int(숫자상자[0] + 숫자폭) + 6, 글아래 + 6], "금액칸": list(박스)}
    return im


def 틀_셀화면_새벽_열린탭(g, W=1440, H=900):
    """새벽 3시 — 어두운 남색 화면, 탭 둘만 크게(첫 탭 「새 탭」 + 복선 탭). 복선 탭만 밝은 칸이라 도장 없이도 눈이 간다."""
    im, dr = _셀틀(W, H, 셀밤)
    탭 = g.get("탭", []); 자리 = {}
    dr.rectangle((0, 0, W, 150), fill=(24, 28, 44)); dr.line((0, 150, W, 150), fill=셀먹, width=셀선)
    x = 40
    for i, s in enumerate(탭[:2]):
        if not s: continue
        w = [300, 900][i]
        if i == 1:
            _셀상자(dr, (x, 30, x + w, 150), 셀크림)
            _셀상자(dr, (x + 24, 62, x + 80, 118), 셀초록, 4); 쓰기(dr, (x + 52, 90), "집", "블랙한산스", 38, 셀크림, "mm")
            맞춰쓰기(dr, (x + 100, 40, x + w - 24, 140), s.split(" · ")[0], "블랙한산스", 64, 셀먹, "l", 이름표="셀 복선 탭")
            자리["복선탭"] = [x, 30, x + w, 150]
        else:
            _셀상자(dr, (x, 44, x + w, 150), 셀밤밝, 4)
            맞춰쓰기(dr, (x + 24, 54, x + w - 20, 140), s, "도현", 44, (200, 206, 222), "l", 이름표="셀 탭")
        x += w + 16
    _셀상자(dr, (W // 2 - 440, H // 2 - 40, W // 2 + 440, H // 2 + 70), 셀밤밝, 4, 50)
    맞춰쓰기(dr, (W // 2 - 380, H // 2 - 30, W // 2 + 380, H // 2 + 60), g.get("검색칸", ""), "도현", 48, (170, 178, 200), "l", 이름표="셀 검색칸")
    맞춰쓰기(dr, (W - 330, H - 120, W - 50, H - 40), g.get("시각", ""), "블랙한산스", 64, (170, 178, 200), "r", 이름표="셀 시각")
    im.info["자리"] = 자리
    return im


def 틀_셀화면_셀인카페_외계어글(g, W=720, H=1560):
    """휴대전화 — 머리 띠(카페 주홍) + 큰 제목 + 은어 줄은 세 줄만 크게. 화면 속에서 1/5 로 줄어드니 본문 40px 아래로는 안 씀."""
    im, dr = _셀틀(W, H, 셀크림, 8)   # 모서리는 편집에서 화면 마스크로 오림(그림의 둥근 화면에 맞춤)
    dr.rectangle((0, 0, W, 210), fill=카페색); dr.line((0, 210, W, 210), fill=셀먹, width=셀선)
    맞춰쓰기(dr, (50, 90, W - 50, 190), g.get("카페", ""), "블랙한산스", 76, 셀크림, "l", 이름표="셀 카페")
    y = 250
    for t in (줄바꿈(g.get("제목", ""), "블랙한산스", 64, W - 100)[:3] if g.get("제목") else []):
        쓰기(dr, (50, y), t, "블랙한산스", 64, 셀먹); y += 82
    y += 16
    본문 = g.get("본문", [])
    if 본문:
        첫 = [t.split("(")[0].strip() for t in 본문[0].split(" → ")]
        줄들 = [" → ".join(첫[i:i + 2]) for i in range(0, min(len(첫), 8), 2)] + ["…"]
        _셀상자(dr, (36, y, W - 36, y + 70 * len(줄들) + 40), (255, 252, 240))
        yy = y + 24
        for t in 줄들:
            맞춰쓰기(dr, (64, yy, W - 64, yy + 64), t, "도현", 50, 셀먹, "l", 이름표="셀 카페 본문"); yy += 70
        y = yy + 40
    for a, b in g.get("댓글", [])[:3]:
        if not a or y > H - 200: continue
        _셀상자(dr, (40, y, 120, y + 80), 셀연초록, 4, 40)
        for t in 줄바꿈(a, "도현", 44, W - 190)[:2]:
            쓰기(dr, (140, y + 4), t, "도현", 44, 셀먹); y += 58
        y += 40
    if y > H - 40: 기록.넘침.append(("셀 외계어 글", y, H))
    return im



# ───────────────────────── 대장(항목 목록) ─────────────────────────
# 갈래, 이름, 틀, 컷, 장면, 실물 크기(가로·세로 m), 비고
# 화면 넷(검색·금액·열린탭·외계어글)은 2차부터 「셀 화면」 양식(틀_셀화면_*). 웹 양식 틀(틀_화면_*)은 비교용으로 남겨 둠.
항목표 = [
    ("간판_부동산", "인쇄물", "부동산 가로 간판", 틀_간판_가로, ["k03a", "k03b", "k03f"], [3], [3.2, 0.7],
     "배경판의 글자 없는 청록 간판판(배치 「간판」 3.2×0.7m, 바닥 3.0m) 위에 원근 맞춰 얹음. 판 색 (90,150,150) 은 배치 색과 같음"),
    ("돌출간판_부동산", "인쇄물", "부동산 돌출(세로) 간판", 틀_간판_돌출, ["k03a", "k03f"], [3], [0.6, 0.9],
     "배치 「돌출간판」 0.6×0.9m(두께 0.08), 벽에서 직각으로 튀어나옴 — 옆면에서 보면 얇게 눌러 얹음"),
    ("준공표지_아파트", "인쇄물", "아파트 입구 준공 표지판", 틀_준공표지, ["k02b"], [2], [0.5, 0.35],
     "배치 「준공표지」 0.5×0.35m, 바닥 1.7m. 2장면 필인 컷 — 「1999년생」 도장 전에 나오는 근거"),
    ("도장_1999년생", "인쇄물", "「1999년생(27살)」 도장", 틀_도장_1999, ["k02a", "k04d"], [2, 4], None,
     "화면 위에 쾅 찍는 효과용(실물 아님). 4장면 금 간 벽 컷, 2장면 아파트 훑기 끝에 작게"),
    ("도장_복선", "인쇄물", "「(복선)」 도장", 틀_도장_복선, ["k11b"], [11], None, "11장면 열린 탭 끼워 넣기 위에 쿵"),
    ("계약서_매매", "인쇄물", "아파트 매매 계약서", 틀_계약서, ["k03c"], [3], [0.21, 0.297],
     "3장면 손에 쥔 계약서(A4). 화면에선 제목·표 줄만 읽힘. 매매대금·계약금은 각본에 없어 이야기용으로 정함 — 각본 담당 확인"),
    ("통장_표지", "인쇄물", "통장 앞표지", 틀_통장_표지, ["k01a", "k06a", "k06e", "k06i", "k02e"], [1, 2, 6, 7], [0.09, 0.15],
     "통장은 인물(얼굴 있음) — 가운데 300~1000px 은 얼굴 자리로 비움. 인물 설정표와 색 맞출 것(인물 담당)"),
    ("통장_속지", "인쇄물", "통장 속지(거래 내역)", 틀_통장_속지, ["k06d", "k06g"], [6], [0.17, 0.10],
     "6장면 「계약금 내고 나니 잔고가…」 — 새댁이 내려다보는 펼친 통장. 숫자는 도트 인자 느낌. 금액은 이야기용"),
    ("영수증_계약금", "인쇄물", "계약금 영수증(잔금 칸 빔)", 틀_영수증, ["k06f"], [6], [0.08, 0.20],
     "배치 「영수증」 0.08×0.2m, 책상 위 바로 위에서. 각본의 「잔고 칸이 빔」을 영수증의 잔금 칸 빈칸으로 그림 — 확인 필요"),
    ("출력물_예상공사비", "인쇄물", "집지니 예상 공사비 출력물(엄마 가방 아래)", 틀_출력물_예상공사비, ["k10f"], [10], [0.21, 0.297],
     "10장면 거실 탁자 위 서류를 엄마 가방이 눌러 가림 — 「서류는 후순위」. 배경 주문이 「서류」 상자를 뺌. 집지니 문서 양식(홈페이지 색·IBM Plex)"),
    ("화면_집지니_검색", "화면재생물", "노트북 — 집지니 단지 검색", 틀_셀화면_집지니_검색, ["k08b", "k08a"], [8], [0.30, 0.19],
     "각본 「실제 화면 사진 두 장」의 첫째. 실제 사이트(apt.html) 구성을 줄여 그림. 단지 이름은 지어냄"),
    ("화면_집지니_금액", "화면재생물", "노트북 — 집지니 예상 공사비(턴키 4,001만 원)", 틀_셀화면_집지니_금액, ["k08e", "k08b", "k09a", "k13c"], [8, 9, 13], [0.30, 0.19],
     "카메라가 금액 칸으로 다가가고 형광펜 선 — 형광펜 자리는 「자리.형광펜」(숫자 폭에 맞춤). 13장면 위에서 본 노트북도 이 화면(어둡게)"),
    ("화면_새벽_열린탭", "화면재생물", "노트북 — 새벽 3시 열린 탭(4,001만 원 복선)", 틀_셀화면_새벽_열린탭, ["k11a", "k11b", "k11c"], [11], [0.30, 0.19],
     "구석 탭에 「4,001만 원」 — 「자리.복선탭」 상자. 노트북 푸른 빛은 효과 담당"),
    ("화면_계산기", "화면재생물", "휴대전화 — 계산기 10,000,000(천만 원)", 틀_화면_계산기, ["k02d"], [2], [0.07, 0.15],
     "오프닝 새신랑 소개 「계산기 화면을 들고 안경 번쩍」 — 천만 원 믿음. 휴대전화 계산기로 그림(따로 계산기면 값만 옮김)"),
    ("화면_셀인카페_첫화면", "화면재생물", "휴대전화 — 셀인 카페 첫 화면", 틀_화면_셀인카페_첫화면, ["k12b", "k12e"], [12], [0.07, 0.15],
     "12장면 「셀인 카페라는 데가 있대」 — 새신랑이 내미는 폰. 카페 이름 「셀인 반상회」는 지어냄(포털 상표 없음)"),
    ("화면_셀인카페_외계어글", "화면재생물", "휴대전화 — 셀인 카페 「외계어」 글", 틀_셀화면_셀인카페_외계어글, ["k14a"], [14], [0.07, 0.15],
     "14장면 예고 「다들 외계어를 쓰니」 — 공정 은어 범벅 글. 다음 화(2화) 소재 미리보기"),
]


def 글읽기(화="s01L"):
    return json.load(open(os.path.join(인쇄폴더, f"{화}_글.json"), encoding="utf-8"))["항목"]


def 찍기(화="s01L", 말들=("ko",), 만=None, 저장=True):
    글 = 글읽기(화)
    out = {}
    od = os.path.join(인쇄폴더, 화); os.makedirs(od, exist_ok=True)
    for id_, 갈래, 이름, 틀, 컷, 장면, 실물, 비고 in 항목표:
        if 만 and id_ not in 만: continue
        for 말 in 말들:
            g = 글.get(id_, {}).get(말) or {}
            im = 틀(g)
            p = os.path.join(od, f"{id_}_{말}.png")
            if 저장: im.save(p, optimize=True)
            out[(id_, 말)] = (im, p)
    return out


def 대장쓰기(화, 결과):
    항목들 = []
    for id_, 갈래, 이름, 틀, 컷, 장면, 실물, 비고 in 항목표:
        r = 결과.get((id_, "ko"))
        if not r: continue
        im, p = r
        항목들.append({"id": id_, "갈래": 갈래, "이름": 이름, "장면": 장면, "컷": 컷, "실물크기_m": 실물, "그림크기": list(im.size),
                     "파일": {m: os.path.relpath(결과[(id_, m)][1], ROOT).replace(os.sep, "/") for m in ("ko", "ja", "en") if (id_, m) in 결과},
                     "자리": im.info.get("자리") or {}, "틀": 틀.__name__, "상태": "있음(정면 평면, 원근·낡힘은 합성 때)", "비고": 비고})
    쓴글꼴 = sorted(기록.글꼴)
    대장 = {"화": 화, "작성일": "2026-12-01", "도구": "tools/art/print_gen.py", "글": f"art/인쇄물/{화}_글.json",
          "설명": "정면 평면 그림(투명 배경). 원근 맞추기·낡힘·조명은 합성 단계 몫. ja·en 은 틀만(글 비움).",
          "글꼴": [{"이름": n, "가족": 글꼴표[n][3], "파일": f"art/글꼴/{글꼴표[n][2]}", "출처": f"노드 꾸러미 창고 @fontsource/{글꼴표[n][0]}",
                  "사용권": "SIL 오픈 글꼴 사용권 1.1(상업·수정 가능, 그림에 넣은 글자는 표기 의무 없음)", "사용권원문": f"art/글꼴/OFL_{글꼴표[n][0]}.txt"}
                 for n in 쓴글꼴 if n in 글꼴표],
          "지어낸이름": ["새봄 공인중개사", "새봄은행", "새봄종합건설(주)", "은행나무맨션", "셀인 반상회"],
          "요약": {"인쇄물": sum(1 for x in 항목들 if x["갈래"] == "인쇄물"), "화면재생물": sum(1 for x in 항목들 if x["갈래"] == "화면재생물")},
          "항목": 항목들}
    p = os.path.join(인쇄폴더, f"{화}_인쇄물.json")
    json.dump(대장, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # 점검 도구용 갈래 대장(art/점검/<대장>.json)
    for 갈래, 이름 in (("인쇄물", "화면 속 인쇄물"), ("화면재생물", "화면 재생물(노트북·휴대전화 화면)")):
        xs = [x for x in 항목들 if x["갈래"] == 갈래]
        q = os.path.join(ROOT, "art", "점검", f"{갈래}.json")
        json.dump({"갈래": 이름, "화": 화, "작성일": "2026-12-01", "근거자료": ["tools/art/애니1화/s01L_각본.json", "art/배치_동작/s01L_*.json", "art/주문/s01L_배경.json"],
                   "상세대장": os.path.relpath(p, ROOT).replace(os.sep, "/"),
                   "요약": {"필요": len(xs), "있음": len(xs), "빠짐": 0},
                   "메모": "자동 점검의 낱말 맞추기(통장 인물·도장 효과를 인쇄물로 셈)와 달리 컷 설명으로 확정한 목록. 「있음」은 정면 평면 그림 기준 — 원근 합성은 아직",
                   "필요": [{"id": x["id"], "이름": x["이름"], "컷": x["컷"], "상태": "있음", "파일": x["파일"].get("ko")} for x in xs]},
                  open(q, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return p


# ───────────────────────── 견본 ─────────────────────────
def 견본(결과, 출력):
    칸W, 칸H, 여 = 420, 420, 16
    열 = 4; 목록 = [(id_, 이름) for id_, 갈래, 이름, *_ in 항목표 if (id_, "ko") in 결과]
    행 = math.ceil(len(목록) / 열)
    W = 열 * (칸W + 여) + 여; H = 행 * (칸H + 60 + 여) + 70
    sheet = Image.new("RGB", (W, H), (244, 243, 238)); dr = ImageDraw.Draw(sheet)
    쓰기(dr, (여, 20), "1화 화면 속 인쇄물 10 · 화면 재생물 6 — 정면 평면(투명 배경은 바둑판으로 표시)", "나눔고딕_굵게", 24, 먹)
    for i, (id_, 이름) in enumerate(목록):
        im = 결과[(id_, "ko")][0]
        x = 여 + (i % 열) * (칸W + 여); y = 70 + (i // 열) * (칸H + 60 + 여)
        # 바둑판
        bg = Image.new("RGB", (칸W, 칸H), (255, 255, 255)); bd = ImageDraw.Draw(bg)
        for yy in range(0, 칸H, 20):
            for xx in range(0, 칸W, 20):
                if (xx // 20 + yy // 20) % 2: bd.rectangle((xx, yy, xx + 19, yy + 19), fill=(226, 226, 222))
        t = im.copy(); t.thumbnail((칸W - 20, 칸H - 20), Image.LANCZOS)
        bg.paste(t, ((칸W - t.width) // 2, (칸H - t.height) // 2), t)
        sheet.paste(bg, (x, y))
        dr.text((x, y + 칸H + 6), id_, font=글꼴("나눔고딕_굵게", 18), fill=먹)
        dr.text((x, y + 칸H + 30), f"{이름} · {im.width}×{im.height}", font=글꼴("나눔고딕", 15), fill=연필)
    os.makedirs(os.path.dirname(출력), exist_ok=True)
    sheet.save(출력, quality=92)
    return 출력


# ───────────────────────── 자체검사 ─────────────────────────
def 자체검사():
    실패 = []
    def must(c, m):
        print(("  통과 " if c else "  실패 ") + m); (None if c else 실패.append(m))
    없는 = [n for n, v in 글꼴표.items() if not os.path.exists(os.path.join(글꼴폴더, v[2]))]
    must(not 없는, f"글꼴 파일 {len(글꼴표) - len(없는)}/{len(글꼴표)} (없음: {없는})")
    if 없는: print("  → python print_gen.py 글꼴받기"); return False
    기록.깨짐.clear(); 기록.넘침.clear()
    r = 찍기("s01L", ("ko", "ja", "en"), 저장=False)
    must(len(r) == len(항목표) * 3, f"ko·ja·en 모두 찍힘 {len(r)}장")
    must(not 기록.깨짐, f"글자 깨짐 없음 {sorted(set(기록.깨짐))[:8]}")
    must(not 기록.넘침, f"글 넘침 없음 {기록.넘침[:6]}")
    # 글이 비면 틀만: ja 와 ko 그림이 달라야 하고, ja 는 글자 색 칸이 훨씬 적어야(간판 상호)
    a = np.asarray(r[("간판_부동산", "ko")][0]); b = np.asarray(r[("간판_부동산", "ja")][0])
    must(not np.array_equal(a, b) and a.shape == b.shape, "ja 는 같은 틀에 글만 빠짐")
    # 투명 배경
    for id_ in ("도장_1999년생", "도장_복선", "간판_부동산", "계약서_매매"):
        im = r[(id_, "ko")][0]; al = np.asarray(im)[..., 3]
        must(im.mode == "RGBA" and al[0, 0] == 0 and al.max() > (200 if id_.startswith("도장") else 254), f"{id_}: 모서리 투명")
    # 도장은 대부분 투명, 잉크 빠짐이 있어야
    al = np.asarray(r[("도장_1999년생", "ko")][0])[..., 3] > 0
    must(0.05 < al.mean() < 0.4, f"1999 도장 잉크 면적 {al.mean():.2f}")
    # 형광펜 자리
    자 = r[("화면_집지니_금액", "ko")][0].info.get("자리", {})
    must("형광펜" in 자 and 자["형광펜"][2] - 자["형광펜"][0] > 200, f"형광펜 자리 {자.get('형광펜')}")
    must("복선탭" in r[("화면_새벽_열린탭", "ko")][0].info.get("자리", {}), "복선 탭 자리")
    # 같은 글 → 같은 그림(도장 잉크 빠짐도 씨앗 고정)
    r2 = 찍기("s01L", ("ko",), 만={"도장_1999년생"}, 저장=False)
    h = lambda im: hashlib.md5(im.tobytes()).hexdigest()
    must(h(r2[("도장_1999년생", "ko")][0]) == h(r[("도장_1999년생", "ko")][0]), "같은 글 → 같은 그림")
    # 실제 상호·상표 낱말이 글에 없는지(흔한 은행·포털·브라우저 이름)
    금지 = ["국민은행", "신한", "우리은행", "하나은행", "농협", "카카오", "네이버", "구글", "크롬", "사파리", "삼성", "애플", "아이폰", "갤럭시", "레몬테라스", "직방", "다방", "호갱노노"]
    s = open(os.path.join(인쇄폴더, "s01L_글.json"), encoding="utf-8").read()
    must(not [w for w in 금지 if w in s], "실제 회사·상표 이름 없음")
    print("자체검사", "통과" if not 실패 else f"실패 {len(실패)}건")
    return not 실패


def main():
    ap = argparse.ArgumentParser(description="화면 속 인쇄물·화면 재생물 조판")
    sp = ap.add_subparsers(dest="cmd")
    k = sp.add_parser("글꼴받기"); k.add_argument("--강제", action="store_true")
    c = sp.add_parser("찍기"); c.add_argument("--화", default="s01L"); c.add_argument("--말", default="ko,ja,en"); c.add_argument("--만", default="")
    s = sp.add_parser("견본"); s.add_argument("--출력", default="/mnt/user-data/outputs/보고/print/print_견본.jpg")
    sp.add_parser("자체검사")
    a = ap.parse_args()
    if a.cmd == "글꼴받기":
        글꼴받기(a.강제)
    elif a.cmd == "찍기":
        r = 찍기(a.화, tuple(a.말.split(",")), set(a.만.split(",")) - {""} or None)
        if not a.만 and "ko" in a.말: print("대장", 대장쓰기(a.화, r))
        print(f"{len(r)}장 · 깨짐 {len(기록.깨짐)} · 넘침 {len(기록.넘침)}", 기록.넘침[:5])
    elif a.cmd == "견본":
        r = 찍기("s01L", ("ko", "ja", "en")); print("대장", 대장쓰기("s01L", r)); print(견본(r, a.출력))
        print(f"깨짐 {sorted(set(기록.깨짐))[:10]} · 넘침 {기록.넘침[:6]}")
    elif a.cmd == "자체검사":
        sys.exit(0 if 자체검사() else 1)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
