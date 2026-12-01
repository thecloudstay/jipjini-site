# -*- coding: utf-8 -*-
r"""눈 깜빡임·입모양 자동 합성 — 컷 그림 1장 위에 눈 층·입 층을 시간표대로 바꿔 끼워 24칸 영상 조각을 만든다.
(2026-12-01 촬영·편집. 90년대 셀식: 입은 2칸 단위로 유지, 눈은 2~3칸 깜빡임, 눈 사이 3~5초 무작위(씨앗 고정))

미술팀 요청 처리기 「실행」으로 창 없이 돈다(인자는 글자·숫자만 — 설정 파일 이름만 넘긴다).
  {"작업": "실행", "파일": "눈입합성", "인자": ["자체검사"]}     ← 가짜 그림·가짜 시간표로 짧게 시험(대표 폴더는 건드리지 않음)
  {"작업": "실행", "파일": "눈입합성", "인자": ["첫장", "k01a"]}  ← 앞 2초만 합성해 시험(작업방식 표준 「첫 장 먼저」)
  {"작업": "실행", "파일": "눈입합성", "인자": ["돌기", "k01a"]}  ← 자체검사 → 첫 장 → 통과하면 컷 전체
  {"작업": "실행", "파일": "눈입합성", "인자": ["간이", "k01a"]}  ← 층 파일이 없을 때: 그림에서 눈·입을 잘라 간이 층을 만들어 시험(자체검사 뒤 첫 장 + 전체)

읽는 것: D:\art_train\눈입\<이름>_설정.json  (경로는 이 파일 기준 상대 경로 가능)
  {"그림": "...png", "길이초": 4.0, "씨앗": 7, "성격": "보통|대사|감정", "입칸": 2,
   "눈마스크": {"박스": [x, y, 너비, 높이], "파일": "마스크.png(흰=눈층 적용, 없으면 박스 전체)"},
   "눈층": {"뜸": "...png", "반쯤": "...png", "감음": "...png"},        ← 박스 크기로 맞춰 붙임(투명 가능). 뜸이 없으면 원그림 그대로
   "입위치": {"중심": [x, y], "배율": 1.0},
   "입층": {"A": "...png", ... "H": "...png", "X": "...png"},           ← 9종 또는 기본 6종(A~F). 빠진 모양은 대신할 모양으로 대체
   "입시간표": "...json"}                                              ← {"입":[{"시작초":0.0,"끝초":0.12,"모양":"X"},...]} (루바브 출력 변환본과 같은 꼴)
내놓는 것: D:\art_train\결과\눈입\<이름>.mp4 (무음, 24칸) + <이름>_눈입.json (칸수·입이 바뀐 칸·깜빡임 칸)

시사조립.py 와 합치기: 컷 하나의 층 합성은 「합성컷(그림, 설정, 칸수, 컷이름)」 → 프레임 배열 목록(칸마다 H×W×3 uint8, 같은 모습은 같은 배열을 공유).
  시사조립 render() 안에서 `base = render_view(im, ...)` 하기 전의 그림 im(PIL)을 `눈입합성.합성컷` 이 돌려준 fi 번째 프레임으로 바꾸면 된다(카메라 이동 전 단계에 끼움).
  설정에 없는 컷은 건드리지 않는다. 시사조립의 3단계 규칙(통과>조정>그 밖)은 그림 고르기 쪽이라 여기서는 쓰지 않고, 칸 단위 규칙(입 2칸 기본)만 이 도구가 가진다.
"""
import json, os, random, shutil, subprocess, sys, tempfile, time, traceback, zlib
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.environ.get("JJ_ART", r"D:\art_train")
NOWIN = 0x08000000 if os.name == "nt" else 0
FPS = 24
FIRST_SEC = 2.0
# 빠진 입 모양을 대신할 모양(앞에서부터 있는 것을 씀). 기본 6종(A~F)만 있어도 돈다.
SUBST = {"G": ["D", "C"], "H": ["C", "B"], "X": ["A"], "A": ["X"], "B": ["A"], "C": ["B"], "D": ["C"], "E": ["C"], "F": ["B"]}
SHAPES = "ABCDEFGHX"


def _now(): return time.strftime("%Y-%m-%d %H:%M:%S")


class Log:
    def __init__(self): self.path = None
    def __call__(self, *a):
        s = f"[{_now()}] " + " ".join(str(x) for x in a)
        if self.path:
            try:
                os.makedirs(os.path.dirname(self.path), exist_ok=True)
                with open(self.path, "a", encoding="utf-8") as f: f.write(s + "\n")
            except Exception: pass
        try: print(s, flush=True)
        except Exception: pass


log = Log()


def set_art(p):
    global ART
    ART = p; log.path = os.path.join(ART, "기록", "눈입합성.txt")


set_art(ART)


def P(*a): return os.path.join(ART, *a)


# ── 눈 깜빡임 시간표 ─────────────────────────────────────────────
def blink_plan(nf, 씨앗, 이름="", 성격="보통"):
    """칸 번호 → 눈 상태('반쯤'/'감음'). 간격 3~5초 무작위(씨앗+컷이름으로 고정). 감정 컷은 간격 ×1.6·2칸, 대사 컷은 ×1.2·3칸, 보통은 3칸."""
    rnd = random.Random(zlib.crc32(f"{씨앗}|{이름}".encode("utf-8")))
    mul = {"감정": 1.6, "대사": 1.2}.get(성격, 1.0)
    seq = {"감정": ["반쯤", "감음"], "대사": ["반쯤", "감음", "반쯤"]}.get(성격, ["반쯤", "감음", "반쯤"])
    out = {}; f = int(rnd.uniform(1.0, 2.5) * FPS)   # 첫 깜빡임은 컷 머리에서 조금 뒤
    while f + len(seq) <= nf - 2:
        for k, s in enumerate(seq): out[f + k] = s
        f += int(rnd.uniform(3.0, 5.0) * mul * FPS) + len(seq)
    return out


# ── 입 시간표 ────────────────────────────────────────────────────
def load_mouth_table(path):
    d = json.load(open(path, encoding="utf-8"))
    rows = d["입"] if isinstance(d, dict) else d
    out = []
    for r in rows:
        m = str(r["모양"]).strip().upper()[:1]
        if m not in SHAPES: raise ValueError(f"입 모양 이름이 이상함: {r['모양']}")
        out.append((float(r["시작초"]), float(r["끝초"]), m))
    return sorted(out)


def mouth_plan(rows, nf, 단위=2):
    """칸마다 입 모양. 시간을 '단위'칸 묶음으로 나누고 묶음 안에서 가장 오래 걸친 모양을 고른다(그래서 입은 최소 단위칸 유지). 빈 곳은 X."""
    단위 = max(2, min(3, int(단위)))
    seq = []
    for b0 in range(0, nf, 단위):
        b1 = min(nf, b0 + 단위); t0, t1 = b0 / FPS, b1 / FPS; acc = {}
        for s, e, m in rows:
            ov = min(e, t1) - max(s, t0)
            if ov > 0: acc[m] = acc.get(m, 0) + ov
        if acc and sum(acc.values()) < t1 - t0: acc["X"] = acc.get("X", 0) + (t1 - t0) - sum(acc.values())   # 빈 틈은 X
        m = max(acc, key=acc.get) if acc else "X"
        seq += [m] * (b1 - b0)
    return seq


# ── 층 읽기·붙이기 ───────────────────────────────────────────────
def _open_rgba(p): return Image.open(p).convert("RGBA")


def paste_rgba(base, layer, x, y):
    """base(RGB 배열)에 RGBA 층을 (x,y) 왼쪽 위로 알파 합성. 그림 밖은 잘라낸다."""
    h, w = base.shape[:2]; lh, lw = layer.shape[:2]
    x0, y0 = max(0, x), max(0, y); x1, y1 = min(w, x + lw), min(h, y + lh)
    if x1 <= x0 or y1 <= y0: return
    sub = layer[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32); a = sub[..., 3:4] / 255.0
    dst = base[y0:y1, x0:x1].astype(np.float32)
    base[y0:y1, x0:x1] = (dst * (1 - a) + sub[..., :3] * a).astype(np.uint8)


def prepare(cfg, root):
    """설정에서 층을 읽어 합성에 쓸 모양으로 정리. 반환: dict(그림, 눈박스, 눈마스크, 눈층, 입층, 입위치)"""
    def R(p): return p if os.path.isabs(p) else os.path.join(root, p)
    base = np.array(Image.open(R(cfg["그림"])).convert("RGB"))
    H, W = base.shape[:2]
    ex, ey, ew, eh = [int(v) for v in cfg["눈마스크"]["박스"]]
    mk = np.ones((eh, ew), np.float32)
    if cfg["눈마스크"].get("파일"):
        mk = np.array(Image.open(R(cfg["눈마스크"]["파일"])).convert("L").resize((ew, eh), Image.BILINEAR), np.float32) / 255.0
    eyes = {}
    for k, p in (cfg.get("눈층") or {}).items():
        if p: eyes[k] = np.array(_open_rgba(R(p)).resize((ew, eh), Image.LANCZOS))
    for k in eyes:   # 마스크를 알파에 곱함 — 마스크 밖은 원그림 그대로
        eyes[k][..., 3] = (eyes[k][..., 3].astype(np.float32) * mk).astype(np.uint8)
    cx, cy = cfg["입위치"]["중심"]; sc = float(cfg["입위치"].get("배율", 1.0))
    mouths = {}
    for k, p in (cfg.get("입층") or {}).items():
        if not p: continue
        im = _open_rgba(R(p))
        if sc != 1.0: im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.LANCZOS)
        mouths[k.upper()[:1]] = np.array(im)
    return {"그림": base, "눈박스": (ex, ey, ew, eh), "눈층": eyes, "입층": mouths, "입중심": (int(cx), int(cy))}


def pick_mouth(mouths, m):
    if m in mouths: return mouths[m]
    for s in SUBST.get(m, []):
        if s in mouths: return mouths[s]
    return None


# ── 컷 하나 합성(시사조립 render() 와 합칠 때 쓰는 함수) ─────────────
def 합성컷(자료, 칸수, 입시간표행, 씨앗=1, 컷이름="", 성격="보통", 입칸=2):
    """컷 하나의 눈·입 층을 합성해 프레임 배열 목록(칸수 개, 각 H×W×3 uint8)과 설명을 돌려준다.
    자료=prepare() 결과, 입시간표행=[(시작초,끝초,모양)...]. 같은 모습의 칸은 같은 배열 객체를 공유(메모리 절약)."""
    base = 자료["그림"]; ex, ey, ew, eh = 자료["눈박스"]
    bl = blink_plan(칸수, 씨앗, 컷이름, 성격); mo = mouth_plan(입시간표행, 칸수, 입칸)
    cache = {}; frames = []
    for f in range(칸수):
        key = (bl.get(f, "뜸"), mo[f])
        if key not in cache:
            fr = base.copy()
            if key[0] in 자료["눈층"] or (key[0] == "뜸" and "뜸" in 자료["눈층"]): paste_rgba(fr, 자료["눈층"][key[0]], ex, ey)
            ml = pick_mouth(자료["입층"], key[1])
            if ml is not None:
                cx, cy = 자료["입중심"]; paste_rgba(fr, ml, cx - ml.shape[1] // 2, cy - ml.shape[0] // 2)
            cache[key] = fr
        frames.append(cache[key])
    changed = sum(1 for f in range(1, 칸수) if mo[f] != mo[f - 1])
    info = {"칸수": 칸수, "입바뀐칸": changed, "깜빡임칸": sorted(bl), "깜빡임횟수": sum(1 for f in bl if bl[f] == "감음"),
            "입모양": "".join(mo), "다른모습": len(cache)}
    return frames, info


# ── 간이 층(시험 모드): 그림에서 눈·입을 잘라 만든다 ────────────────
def make_simple_layers(base_rgb, 눈박스, 입중심, 입크기=(120, 60)):
    ex, ey, ew, eh = 눈박스; im = Image.fromarray(base_rgb)
    crop = im.crop((ex, ey, ex + ew, ey + eh)).convert("RGBA")
    skin = tuple(int(v) for v in np.array(im.crop((ex, max(0, ey - 4), ex + ew, ey))).reshape(-1, 3).mean(0)) if ey >= 4 else (230, 200, 180)
    eyes = {}
    for k, f in (("뜸", 1.0), ("반쯤", 0.5), ("감음", 0.12)):
        sq = crop.resize((ew, max(1, int(eh * f))), Image.LANCZOS)
        out = Image.new("RGBA", (ew, eh), skin + (255,)); out.paste(sq, (0, (eh - sq.height) // 2), sq)
        if k == "감음": ImageDraw.Draw(out).line([(2, eh // 2), (ew - 3, eh // 2)], fill=(40, 25, 25, 255), width=max(2, eh // 12))
        eyes[k] = out
    mouths = {}; mw, mh = 입크기
    hs = {"A": .12, "B": .3, "C": .55, "D": .85, "E": .65, "F": .35, "G": .3, "H": .5, "X": .1}
    ws = {"A": .8, "B": .8, "C": .8, "D": .9, "E": .55, "F": .4, "G": .8, "H": .7, "X": .6}
    for k in SHAPES:
        m = Image.new("RGBA", (mw, mh), (0, 0, 0, 0)); d = ImageDraw.Draw(m)
        w, h = int(mw * ws[k]), max(3, int(mh * hs[k]))
        d.ellipse([(mw - w) // 2, (mh - h) // 2, (mw + w) // 2, (mh + h) // 2], fill=(90, 25, 35, 255), outline=(40, 15, 15, 255))
        mouths[k] = m
    return eyes, mouths


def build_simple_data(base_rgb, 눈박스, 입중심, 입크기=(120, 60)):
    eyes, mouths = make_simple_layers(base_rgb, 눈박스, 입중심, 입크기)
    return {"그림": base_rgb, "눈박스": tuple(눈박스), "눈층": {k: np.array(v) for k, v in eyes.items()},
            "입층": {k: np.array(v) for k, v in mouths.items()}, "입중심": tuple(입중심)}


# ── 영상으로 내보내기 ────────────────────────────────────────────
def ffmpeg():
    for c in ("ffmpeg", os.path.join(ART, "도구", "ffmpeg.exe"), r"D:\croll\코드\도구\ffmpeg.exe"):
        p = shutil.which(c) or (c if os.path.isfile(c) else None)
        if p: return p
    return None


def write_video(frames, out):
    ex = ffmpeg()
    if not ex: raise SystemExit("ffmpeg 없음")
    h, w = frames[0].shape[:2]; os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = [ex, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
           "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "veryfast",
           "-movflags", "+faststart", out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN)
    last = None; lb = None
    for fr in frames:
        if fr is not last: lb = fr.tobytes(); last = fr
        pr.stdin.write(lb)
    pr.stdin.close(); err = pr.stderr.read().decode("utf-8", "replace"); rc = pr.wait()
    if rc != 0: raise SystemExit("ffmpeg 실패: " + err[-300:])


def probe(path):
    ex = ffmpeg(); r = subprocess.run([ex, "-i", path, "-f", "null", "-"], capture_output=True, creationflags=NOWIN)
    s = r.stderr.decode("utf-8", "replace")
    import re
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", s); dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0
    n = re.findall(r"frame=\s*(\d+)", s)
    fps = re.search(r"([\d.]+) fps", s)
    return {"길이": dur, "칸": int(n[-1]) if n else 0, "초당칸": float(fps.group(1)) if fps else 0}


# ── 실제 실행 ────────────────────────────────────────────────────
def run_one(name, 간이=False, 초=None):
    cp = P("눈입", name + "_설정.json")
    if not os.path.isfile(cp): raise SystemExit("설정 파일 없음: " + cp)
    cfg = json.load(open(cp, encoding="utf-8")); root = os.path.dirname(cp)
    sec = float(cfg.get("길이초", 4.0)) if 초 is None else min(float(cfg.get("길이초", 4.0)), 초); nf = int(round(sec * FPS))
    if 간이 or not cfg.get("눈층") or not cfg.get("입층"):
        log("층 파일 없음 또는 간이 요청 → 간이 층(그림에서 잘라 만듦)")
        base = np.array(Image.open(cfg["그림"] if os.path.isabs(cfg["그림"]) else os.path.join(root, cfg["그림"])).convert("RGB"))
        자료 = build_simple_data(base, cfg["눈마스크"]["박스"], cfg["입위치"]["중심"])
    else:
        자료 = prepare(cfg, root)
    tp = cfg["입시간표"]; rows = load_mouth_table(tp if os.path.isabs(tp) else os.path.join(root, tp))
    frames, info = 합성컷(자료, nf, rows, int(cfg.get("씨앗", 1)), name, cfg.get("성격", "보통"), int(cfg.get("입칸", 2)))
    out = P("결과", "눈입", name + ("_첫장" if 초 is not None else "") + ".mp4")
    write_video(frames, out); pr = probe(out)
    info["영상"] = out; info["영상길이초"] = pr["길이"]
    json.dump(info, open(out[:-4] + "_눈입.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(f"{name} {nf}칸 입 바뀐 {info['입바뀐칸']}칸 깜빡임 {info['깜빡임횟수']}번 → {out}")
    return info


# ── 자체검사 ─────────────────────────────────────────────────────
def selftest():
    tmp = tempfile.mkdtemp(prefix="눈입자체검사_"); ok = True
    try:
        set_art(tmp)
        def must(c, m):
            nonlocal ok
            log(("통과 " if c else "걸림 ") + m)
            if not c: ok = False
        # 가짜 그림 640x480, 가짜 입 시간표(0.5초마다 바뀜 + 아주 짧은 0.04초 모양 + 빈 틈)
        xx = np.linspace(60, 220, 640, dtype=np.uint8)
        arr = np.zeros((480, 640, 3), np.uint8); arr[..., 0] = xx[None, :]; arr[..., 1] = 160; arr[..., 2] = 120
        d = os.path.join(tmp, "눈입"); os.makedirs(d)
        Image.fromarray(arr).save(os.path.join(d, "그림.png"))
        rows = [{"시작초": 0.0, "끝초": 0.5, "모양": "X"}, {"시작초": 0.5, "끝초": 1.0, "모양": "C"}, {"시작초": 1.0, "끝초": 1.04, "모양": "D"},
                {"시작초": 1.5, "끝초": 2.0, "모양": "B"}, {"시작초": 2.5, "끝초": 3.0, "모양": "G"}, {"시작초": 3.0, "끝초": 4.0, "모양": "X"}]
        json.dump({"입": rows}, open(os.path.join(d, "시간표.json"), "w", encoding="utf-8"), ensure_ascii=False)
        json.dump({"그림": "그림.png", "길이초": 8.0, "씨앗": 3, "성격": "보통", "눈마스크": {"박스": [200, 150, 240, 50]}, "입위치": {"중심": [320, 340]},
                   "입시간표": "시간표.json"}, open(os.path.join(d, "시험_설정.json"), "w", encoding="utf-8"), ensure_ascii=False)
        # 1) 시간표 규칙: 입은 모두 2칸 이상 유지
        mp = mouth_plan(load_mouth_table(os.path.join(d, "시간표.json")), 96, 2)
        runs = []; c = 1
        for i in range(1, 96):
            if mp[i] == mp[i - 1]: c += 1
            else: runs.append(c); c = 1
        runs.append(c)
        must(min(runs) >= 2, f"입 유지 최소 {min(runs)}칸(2칸 이상)")
        must(len(mp) == 96 and mp[12:24].count("C") == 12, "시간표대로 0.5~1초 C 유지")
        # 2) 깜빡임: 같은 씨앗 같은 결과·간격 3~5초
        b1 = blink_plan(24 * 30, 3, "t"); b2 = blink_plan(24 * 30, 3, "t"); b3 = blink_plan(24 * 30, 4, "t")
        must(b1 == b2 and b1 != b3, "씨앗 고정 재현·씨앗이 다르면 다름")
        st = sorted(f for f in b1 if b1[f] == "감음")
        gaps = [(st[i + 1] - st[i]) / FPS for i in range(len(st) - 1)]
        must(len(st) >= 5 and all(3.0 <= g <= 5.5 for g in gaps), f"30초에 {len(st)}번, 간격 {min(gaps):.1f}~{max(gaps):.1f}초")
        must(len(blink_plan(24 * 30, 3, "t", "감정")) < len(b1), "감정 컷은 깜빡임이 더 드묾")
        # 3) 합성 + 영상(간이 층): 길이 8초=192칸
        set_art(tmp)
        info = run_one("시험", 간이=True)
        pr = probe(info["영상"])
        must(info["칸수"] == 192 and abs(pr["길이"] - 8.0) < 0.15, f"칸수 {info['칸수']} · 영상 길이 {pr['길이']:.2f}초")
        must(abs(pr["초당칸"] - 24) < 0.5, f"초당 {pr['초당칸']}칸")
        must(info["입바뀐칸"] >= 5, f"입이 바뀐 칸 {info['입바뀐칸']}")
        must(info["깜빡임횟수"] >= 1, f"깜빡임 {info['깜빡임횟수']}번")
        # 4) 칸마다 실제로 그림이 바뀌었는지(입·눈 자리 화소가 다름)
        自 = build_simple_data(arr, [200, 150, 240, 50], [320, 340])
        fr, inf = 합성컷(自, 96, load_mouth_table(os.path.join(d, "시간표.json")), 3, "t")
        mouthdiff = sum(1 for i in range(1, 96) if not np.array_equal(fr[i][320 - 60:320 + 60, 300:340], fr[i - 1][320 - 60:320 + 60, 300:340]))
        must(mouthdiff >= 3, f"입 자리 화소가 실제로 바뀐 칸 {mouthdiff}")
        must(len(fr) == 96 and fr[0].shape == (480, 640, 3), "프레임 배열 모양")
        # 5) 눈 마스크 밖은 원그림 그대로
        out = fr[next(i for i in range(96) if i in inf["깜빡임칸"])]
        must(np.array_equal(out[:100], arr[:100]), "눈·입 자리 밖은 원그림 그대로")
        # 6) 기본 6종(A~F)만 있어도 G·H·X 대체
        six = {k: v for k, v in 自["입층"].items() if k in "ABCDEF"}
        must(all(pick_mouth(six, m) is not None for m in SHAPES), "기본 6종만 있어도 9종 모두 대체")
    except Exception:
        log("자체검사 오류", traceback.format_exc()); ok = False
    finally:
        set_art(os.environ.get("JJ_ART", r"D:\art_train")); shutil.rmtree(tmp, ignore_errors=True)
    log("자체검사", "통과" if ok else "걸림"); return 0 if ok else 1


def main(a):
    mode = a[0] if a else "자체검사"
    if mode == "자체검사": return selftest()
    if mode in ("첫장", "간이", "돌기") and len(a) > 1:
        name = a[1]
        if mode == "첫장": run_one(name, 초=FIRST_SEC); return 0
        if selftest() != 0: log("자체검사가 걸려 멈춤"); return 1
        run_one(name, 간이=(mode == "간이"), 초=FIRST_SEC); log("첫 장 통과 → 전체")
        run_one(name, 간이=(mode == "간이")); return 0
    print(__doc__); return 2


if __name__ == "__main__":
    try: sys.exit(main(sys.argv[1:]))
    except SystemExit as e:
        log("멈춤", e); sys.exit(e.code if isinstance(e.code, int) else 1)
    except Exception:
        log("오류", traceback.format_exc()); sys.exit(1)
