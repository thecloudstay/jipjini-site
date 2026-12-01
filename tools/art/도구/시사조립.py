# -*- coding: utf-8 -*-
r"""1화 시사용 영상 조립 — 새 그림을 그리지 않고, 있는 그림만 골라 시간표대로 이어 붙인다.
(2026-12-01 촬영·편집. 근거: art/편집/s01L_편집목록.json, art/점검/검수_s01L_컷별.json, art/효과음/s01L.md)

미술팀 요청 처리기 「실행」으로 창 없이 돈다(인자는 글자·숫자만).
  {"작업": "실행", "파일": "시사조립", "인자": ["자체검사"]}        ← 가짜 그림 임시 폴더로 짧게 시험 조립(대표 폴더는 건드리지 않음)
  {"작업": "실행", "파일": "시사조립", "인자": ["점검", "s01L"]}     ← 그림 고르기만 하고 컷 목록 JSON 만 냄(영상 없음)
  {"작업": "실행", "파일": "시사조립", "인자": ["첫장", "s01L"]}     ← 앞 12초만 조립해 시험(작업방식 표준 「첫 장 먼저」)
  {"작업": "실행", "파일": "시사조립", "인자": ["돌기", "s01L"]}     ← 자체검사 → 첫 장 → 통과하면 288초 전체
  {"작업": "실행", "파일": "시사조립", "인자": ["돌기", "s01L", "--칸단위", "1"]}  ← 칸단위를 전체 컷에 강제(1·2·3). 없으면 컷마다 자동

칸단위(옛 90년대 TV 애니식 「같은 그림 몇 칸 유지」) — 영상은 늘 24칸·같은 길이·같은 소리, 만드는 칸 수만 줄인다
  근거: 옛 TV 애니는 초당 새 그림이 평균 8장(3칸 단위), 눈에 띄게 움직이는 곳만 2칸, 충격·번쩍임은 1칸(총감독 결정 2026-12-01).
  컷마다 자동으로 정하는 기준(위에서부터 먼저 걸리는 것):
    1칸 : 편집목록 효과가 흔들림·번쩍·집중선·도장·LightWash90·QBlink90 인 컷 / 카메라 「단계」 이동 /
          카메라 이동 속도 0.08(그림 폭 대비·초) 이상 / 들어옴·나감(암전·바랜색·닦기) 칸 구간(그 구간만 1칸, 나머지는 컷 단위)
          편집목록이 없으면 갈래 「개그터짐」 컷(흔들림·번쩍이 몰린 갈래 — 편집목록 기준 개그터짐 7컷 중 6컷이 큰 효과)을 1칸으로 본다
    2칸 : 카메라가 움직이는 컷(밀기·훑기, 보통 속도) / 작은 효과(눈물·땀·유리 반짝·화면 글) 컷 / 갈래 「감정」·「반응」(표정 변화)
    3칸 : 그 밖의 정지·일반 컷
  읽는 필드: 컷표 갈래·카메라(종류·path·s0·s1·kind)·들어옴·나감, 편집목록 컷별 효과[].부품 (D:\art_train\시사\s01L_편집목록.json 또는 저장소 art\편집\)
  내놓는 이름: 자동 s01L_시사용_3단.mp4 · 강제 N → s01L_시사용_강제N단.mp4 (기존 s01L_시사용.mp4 는 덮어쓰지 않음)
  기록: 「칸단위 … · 단위별 컷 수 · 만든 칸 N / 영상 칸 6915 · 걸린 초」. 컷목록 JSON 에 컷마다 칸단위와 까닭.
  만든 칸 = 화면을 새로 합성한 칸 수(같은 그림·같은 자막이 이어지는 칸은 이미 앞에서 만든 것을 다시 씀).

읽는 것
  시간표 : D:\art_train\시사\s01L_시사_컷표.json (없으면 저장소 art\편집\ 의 같은 이름) — 컷 시각·길이·틀·카메라·자막·효과음 17건
  검수표 : D:\art_train\점검\검수_s01L_컷별.json (있으면 컷표 안의 사본보다 우선)
  그림   : D:\art_train\결과\<판 폴더>\완성\<컷번호>.png , 조정본은 D:\art_train\결과\s01L_조정본\<컷번호>.png
  소리   : D:\art_train\소리\효과음90\<이름>.wav (없으면 D:\art_train\시사\효과음\ 의 같은 이름)
그림 고르기: 컷마다 통과 > 조정 > 그 밖(미검수 최신판 > 미검수 구판 > 다시 그리기 > 교체 예정) 순으로 가장 나은 기존 그림.
  파일이 하나도 없는 컷은 같은 장면(없으면 앞뒤 가까운 컷)의 그림을 천천히 확대하는 정지 화면(구분 「정지대체」).
  그림 없는 글자 카드 컷(다음 화 카드)은 구분 「글자카드」.
내놓는 것
  D:\art_train\결과\s01L_시사용\s01L_시사용[꼬리].mp4   (꼬리 = _3단 / _강제N단 / 칸단위 1 은 없음. 1440x1080, 24칸, 무음 대사 + 한글 자막 + 효과음 17건)
  D:\art_train\결과\s01L_시사용\s01L_시사용_컷목록.json (컷, 쓴 그림 경로, 구분, 비고 + 요약 개수)
  D:\art_train\기록\시사조립.txt
"""
import json, os, re, subprocess, sys, tempfile, time, wave, shutil, traceback
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
ART = os.environ.get("JJ_ART", r"D:\art_train")
NOWIN = 0x08000000 if os.name == "nt" else 0
W, H, FPS = 1440, 1080, 24
RANK = {"통과": 0, "조정": 1, "미검수최신": 2, "미검수구판": 3, "다시 그리기": 4, "교체 예정": 5}
FIRST_SEC = 12.0
FAST_SPEED = 0.08          # 카메라 이동 속도 기준(그림 폭 대비 · 초)
BIG_FX = {"흔들림", "번쩍", "집중선", "도장", "LightWash90", "QBlink90"}
SMALL_FX = {"Tears90", "Sweat90", "GlassGlint90", "화면글", "Freeze90"}
FORCE = None               # --칸단위 로 강제한 값(없으면 컷마다 자동)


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
    ART = p; log.path = os.path.join(ART, "기록", "시사조립.txt")


set_art(ART)


def P(*a): return os.path.join(ART, *a)


# ── 재료 찾기 ────────────────────────────────────────────────────
def load_table():
    for p in (P("시사", "s01L_시사_컷표.json"), os.path.join(HERE, "..", "..", "art", "편집", "s01L_시사_컷표.json"),
              os.path.join(HERE, "..", "..", "..", "art", "편집", "s01L_시사_컷표.json"), os.path.join(HERE, "s01L_시사_컷표.json")):
        if os.path.exists(p):
            t = json.load(open(p, encoding="utf-8")); t["_경로"] = p
            for kp in (P("점검", "검수_s01L_컷별.json"),):
                if os.path.exists(kp):
                    try:
                        ks = json.load(open(kp, encoding="utf-8")); mp = ks.get("판_출처_뜻", {})
                        for gid, v in ks["컷"].items():
                            t["검수"][gid] = {"판": mp.get(v["판"], v["판"]), "등급": v["등급"]}
                        t["_검수표"] = kp
                    except Exception as e: log("검수표 읽기 실패(컷표 안 사본 사용)", e)
            return t
    raise SystemExit("컷표 없음: D:\\art_train\\시사\\s01L_시사_컷표.json 을 먼저 옮길 것")


def load_edit():
    """편집목록(컷별 효과 부품). 없으면 None."""
    for p in (P("시사", "s01L_편집목록.json"), os.path.join(HERE, "..", "..", "art", "편집", "s01L_편집목록.json"),
              os.path.join(HERE, "..", "..", "..", "art", "편집", "s01L_편집목록.json"), os.path.join(HERE, "s01L_편집목록.json")):
        if os.path.exists(p):
            try:
                e = json.load(open(p, encoding="utf-8"))
                return {c["컷"]: [x.get("부품") for x in (c.get("효과") or [])] for c in e["컷"]}
            except Exception as ex: log("편집목록 읽기 실패(갈래로 대신)", ex)
    return None


def cam_speed(cam):
    k = cam.get("종류", "고정")
    if k == "밀기": return abs(cam.get("s1", 1.0) - cam.get("s0", 1.0)) / 1.0
    if k == "훑기":
        p0, p1 = cam["path"]; return abs(p1[0] - p0[0]) + abs(p1[1] - p0[1])
    return 0.0


def decide_unit(c, fx, force=None):
    """컷의 칸단위(1·2·3)와 까닭. fx = 편집목록 효과 부품 이름 목록(없으면 None)."""
    if force: return force, f"강제 {force}"
    cam = c.get("카메라") or {"종류": "고정"}; k = cam.get("종류", "고정")
    sp = cam_speed(cam) / max(0.5, c["길이초"])
    big = sorted(set(fx or []) & BIG_FX)
    if big: return 1, "큰 효과 " + "·".join(big)
    if fx is None and c.get("갈래") == "개그터짐": return 1, "갈래 개그터짐(편집목록 없음)"
    if k != "고정" and (cam.get("kind") == "단계" or sp >= FAST_SPEED): return 1, f"빠른 카메라 {cam.get('kind') or k} 속도 {sp:.3f}"
    if k != "고정": return 2, f"카메라 {k} 속도 {sp:.3f}"
    sm = sorted(set(fx or []) & SMALL_FX)
    if sm: return 2, "작은 효과 " + "·".join(sm)
    if c.get("갈래") in ("감정", "반응"): return 2, f"갈래 {c['갈래']}(표정)"
    return 3, "정지·일반"


def scan(gid, t):
    """이 그림 번호의 파일 후보 [(순위, 구분, 경로)] — 좋은 순."""
    res = os.path.join(ART, "결과"); cand = []
    if not os.path.isdir(res): return cand
    jd = t["검수"].get(gid, {}); jfold = jd.get("판"); jg = jd.get("등급")
    for fold in sorted(os.listdir(res)):
        full = os.path.join(res, fold)
        if not os.path.isdir(full) or not fold.startswith("s01L") or "시사용" in fold or "비교" in fold: continue
        hit = None
        for sub in ("완성", ""):
            q = os.path.join(full, sub, gid + ".png")
            if os.path.isfile(q): hit = q; break
        if not hit: continue
        if "조정본" in fold:
            if jg == "조정": cand.append((RANK["조정"] - 0.5, "조정", hit))     # 조정본은 이미 잘라 키운 판 — 같은 등급 안에서 먼저
            continue
        if fold == jfold and jg in RANK: cand.append((RANK[jg], jg, hit))
        elif fold in t.get("새판폴더", []) or "본편4" in fold: cand.append((RANK["미검수최신"], "그밖(미검수 최신판)", hit))
        else: cand.append((RANK["미검수구판"], "그밖(미검수 구판)", hit))
    cand.sort(key=lambda x: x[0])
    return cand


def plan(t):
    cuts = t["컷"]; out = []
    for c in cuts:
        e = {"컷": c["컷"], "시작초": c["시작초"], "길이초": c["길이초"], "그림번호": c["그림"], "원본등급": c["등급"], "경로": None, "구분": None, "비고": ""}
        if not c["그림"]:
            e["구분"] = "글자카드"; e["비고"] = "그림 없는 글자 카드"
        else:
            cand = scan(c["그림"], t)
            if cand:
                rk, lab, path = cand[0]; e["경로"] = path
                e["구분"] = {"통과": "통과", "조정": "조정", "다시 그리기": "그밖(다시 그리기)", "교체 예정": "그밖(교체 예정)"}.get(lab, lab)
                if "조정본" in path: e["조정본"] = True
        out.append(e)
    # 그림 없는 컷 → 같은 장면, 없으면 시간상 가까운 컷의 그림
    for i, e in enumerate(out):
        if e["구분"] is not None: continue
        scene = e["컷"].split("-")[0]
        best = None
        for j, f in enumerate(out):
            if f["경로"] and j != i:
                d = abs(j - i) + (0 if f["컷"].split("-")[0] == scene else 100)
                if best is None or d < best[0]: best = (d, j)
        if best:
            f = out[best[1]]; e["경로"] = f["경로"]; e["구분"] = "정지대체"; e["대체그림"] = f["그림번호"]; e["대체컷"] = f["컷"]
            e["비고"] = f"그림 파일 없음 → {f['컷']}({f['그림번호']}) 그림을 천천히 확대"
        else:
            e["구분"] = "글자카드"; e["비고"] = "쓸 그림이 하나도 없음 — 글자 카드"
    return out


def summary(pl):
    from collections import Counter
    return dict(Counter(e["구분"] for e in pl))


# ── 글꼴·글자 ────────────────────────────────────────────────────
_FC = {}


def font(sz):
    if sz in _FC: return _FC[sz]
    cands = [P("글꼴", "NanumMyeongjo-ExtraBold.ttf"), os.path.join(HERE, "..", "글꼴", "NanumMyeongjo-ExtraBold.ttf"),
             os.path.join(HERE, "..", "..", "art", "글꼴", "NanumMyeongjo-ExtraBold.ttf"), r"C:\Windows\Fonts\malgunbd.ttf",
             "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"]
    for p in cands:
        try: _FC[sz] = ImageFont.truetype(p, sz); return _FC[sz]
        except Exception: continue
    raise SystemExit("글꼴 없음")


def text_rgba(lines, sz, fills, stroke, w=W, pad=14, gap=1.28):
    if w is None: w = int(max(ImageDraw.Draw(Image.new("RGBA", (4, 4))).textlength(x, font=font(sz)) for x in lines)) + 2 * (pad + stroke)
    lh = int(sz * gap); h = lh * len(lines) + pad * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, (ln, fl) in enumerate(zip(lines, fills)):
        f = font(sz); tw = d.textlength(ln, font=f)
        d.text(((w - tw) / 2, pad + i * lh), ln, font=f, fill=fl, stroke_width=stroke, stroke_fill=(10, 10, 10, 255))
    return np.asarray(im)


KIND_COL = {"해설": (245, 235, 200, 255), "대사": (255, 255, 255, 255), "속말": (190, 226, 255, 255)}


def blend(frame, ov, x, y):
    h, w = ov.shape[:2]; y1 = min(H, y + h); x1 = min(W, x + w)
    ov = ov[:y1 - y, :x1 - x]; a = ov[:, :, 3:4].astype(np.uint16)
    reg = frame[y:y1, x:x1]
    reg[:] = ((reg.astype(np.uint16) * (255 - a) + ov[:, :, :3].astype(np.uint16) * a) // 255).astype(np.uint8)


# ── 카메라 ───────────────────────────────────────────────────────
def ease(u): return u * u * (3 - 2 * u)


def view(c, u, kind_override=None):
    """보이는 창 (x0, y0, 폭비율) — 그림 폭·높이에 대한 비율(4:3 그림이라 가로세로 같음). u = 0~1 컷 안 진행."""
    bx0, bx1, by0, by1 = c.get("_box") or (0.0, 1.0, 0.0, 1.0)
    m = min(bx1 - bx0, by1 - by0)
    cam = kind_override or c.get("카메라") or {"종류": "고정"}
    k = cam.get("종류", "고정")
    if k == "밀기":
        s = cam.get("s0", 1.0) + (cam.get("s1", 1.04) - cam.get("s0", 1.0)) * ease(u)
        vw = m / s; to = cam.get("to", [0.5, 0.5])
        cx = (bx0 + vw / 2) + (bx1 - bx0 - vw) * to[0]; cy = (by0 + vw / 2) + (by1 - by0 - vw) * to[1]
    elif k == "훑기":
        s = cam.get("s", 1.06); vw = m / s; p0, p1 = cam["path"]; e = ease(u)
        px = p0[0] + (p1[0] - p0[0]) * e; py = p0[1] + (p1[1] - p0[1]) * e
        cx = (bx0 + vw / 2) + (bx1 - bx0 - vw) * px; cy = (by0 + vw / 2) + (by1 - by0 - vw) * py
    else:
        vw = m; cx = (bx0 + bx1) / 2; cy = (by0 + by1) / 2
    return cx - vw / 2, cy - vw / 2, vw


def is_moving(c):
    return (c.get("_cam") or {}).get("종류", "고정") in ("밀기", "훑기")


def render_view(im, x0, y0, vw):
    iw, ih = im.size; pw = vw * iw; ph = pw * H / W
    return np.asarray(im.transform((W, H), Image.EXTENT, (x0 * iw, y0 * ih, x0 * iw + pw, y0 * ih + ph), resample=(Image.BICUBIC if os.environ.get('JJ_고화질')=='1' else Image.BILINEAR)))


def card_frame(text, frame_no=0, mark=True):
    im = Image.new("RGB", (W, H), (28, 34, 38)); fr = np.array(im)
    blend(fr, text_rgba([text], 110, [(245, 235, 200, 255)], 6), 0, 400)
    if (frame_no // 12) % 2 == 0: blend(fr, text_rgba(["?"], 260, [(255, 220, 120, 255)], 8, w=300), 1010, 150)
    return fr


# ── 효과음 ───────────────────────────────────────────────────────
def read_wav(path):
    w = wave.open(path, "rb"); n = w.getnframes(); raw = w.readframes(n); ch = w.getnchannels(); sw = w.getsampwidth(); sr = w.getframerate(); w.close()
    if sw != 2: raise ValueError("16비트 아님: " + path)
    a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1: a = a.reshape(-1, ch).mean(axis=1)
    return a, sr


def find_wav(name):
    for p in (P("소리", "효과음90", name + ".wav"), P("시사", "효과음", name + ".wav")):
        if os.path.isfile(p): return p
    return None


def build_audio(t, t0, t1, sr=44100):
    n = int(round((t1 - t0) * sr)); mix = np.zeros(n, dtype=np.float32); used = []; miss = []
    for s in t["효과음"]:
        p = find_wav(s["이름"])
        if not p: miss.append(s["이름"]); continue
        a, fsr = read_wav(p)
        if fsr != sr: a = np.interp(np.arange(int(len(a) * sr / fsr)) / sr * fsr, np.arange(len(a)), a).astype(np.float32)
        if s.get("끝초"):            # 이어 붙이기(시계 초침) — 끝에서 0.5초 줄임
            need = int((s["끝초"] - s["초"]) * sr); a = np.tile(a, need // len(a) + 1)[:need].copy()
            fo = min(len(a), int(0.5 * sr)); a[-fo:] *= np.linspace(1, 0, fo)
        a = a * float(s.get("음량", 0.8)); i = int(round((s["초"] - t0) * sr))
        lo = max(0, i); hi = min(n, i + len(a))
        if hi > lo: mix[lo:hi] += a[lo - i:hi - i]; used.append(s["이름"])
    pk = float(np.max(np.abs(mix))) if n else 0
    if pk > 0.95: mix *= 0.95 / pk
    return mix, sr, used, miss


# ── 조립 ─────────────────────────────────────────────────────────
def ffmpeg():
    try:
        import layer_motion
        e = layer_motion.ffmpeg_exe()
        if e: return e
    except Exception: pass
    return shutil.which("ffmpeg")


def prep_cuts(t, pl):
    """컷표 + 고른 그림 → 렌더 준비 목록."""
    cuts = []; edit = load_edit()
    for c, e in zip(t["컷"], pl):
        c = dict(c); c["_e"] = e; c["_im"] = None
        c["_unit"], c["_why"] = decide_unit(c, None if edit is None else edit.get(c["컷"], []), FORCE)
        e["칸단위"] = c["_unit"]; e["칸단위까닭"] = c["_why"]
        cam = dict(c.get("카메라") or {"종류": "고정"}); box = c.get("네모")
        if e["구분"] == "정지대체":
            cam = {"종류": "밀기", "to": [0.5, 0.5], "s0": 1.0, "s1": 1.10}; box = None
        elif e.get("조정본"):
            box = None      # 조정본은 이미 잘라 키운 판
        c["_cam"] = cam; c["카메라"] = cam
        if box: c["_box"] = tuple(box)
        else: c["_box"] = None
        cuts.append(c)
    return cuts


def open_img(c, cache):
    p = c["_e"]["경로"]
    if not p: return None
    if p not in cache:
        if len(cache) > 6: cache.pop(next(iter(cache)))
        cache[p] = Image.open(p).convert("RGB")
    return cache[p]


def label_overlays(c):
    e = c["_e"]; lab = f"{c['컷']} {e['구분']}"
    left = text_rgba([lab], 22, [(255, 255, 255, 230)], 3, w=None, pad=6)
    right = text_rgba(["시사용"], 22, [(255, 255, 255, 230)], 3, w=None, pad=6)
    return left, right


def fade_zone(c, fi, nf):
    a = c.get("들어옴"); b = c.get("나감")
    return bool((a and fi < a["칸"]) or (b and nf - fi <= b["칸"]))


def fade_amount(c, fi, nf):
    """(밝기배율, 흑백비율)"""
    mul = 1.0; gray = 0.0
    a = c.get("들어옴"); b = c.get("나감")
    if a:
        n = a["칸"]
        if fi < n:
            u = fi / n
            if a["종류"] == "암전": mul = u
            elif a["종류"] == "바랜색": gray = 1 - u; mul = 0.75 + 0.25 * u
            elif a["종류"] == "닦기": mul = 0.4 + 0.6 * u
    if b:
        n = b["칸"]; k = nf - fi
        if k <= n:
            u = k / n
            if b["종류"] == "암전": mul = min(mul, u)
    return mul, gray


def render(t, cuts, t0, t1, out, tag="", video_only=False):
    fresh = 0
    ex = ffmpeg()
    if not ex: raise SystemExit("ffmpeg 없음")
    f0 = int(round(t0 * FPS)); f1 = int(round(t1 * FPS)); total = f1 - f0
    starts = [int(round(c["시작초"] * FPS)) for c in cuts] + [int(round(t["총초"] * FPS))]
    subs = t["자막"]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    wavp = out + ".tmp.wav"; used, miss = [], []
    if not video_only:
        mix, sr, used, miss = build_audio(t, t0, t1)
        ww = wave.open(wavp, "wb"); ww.setnchannels(1); ww.setsampwidth(2); ww.setframerate(sr)
        ww.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes()); ww.close()
    errp = out + ".ffmpeg기록.txt"; ef = open(errp, "w", encoding="utf-8", errors="replace")
    th = os.environ.get("JJ_THREADS", "4")
    venc = video_encoder(ex, th)
    cmd = [ex, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if not video_only: cmd += ["-i", wavp]
    cmd += venc
    cmd += ["-an"] if video_only else ["-c:a", "aac", "-b:a", "160k"]
    cmd += ["-movflags", "+faststart", "-t", f"{total / FPS:.4f}", out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=ef, creationflags=NOWIN)
    cache = {}; sub_cache = {}; lab_cache = {}; last_key = None; last_bytes = None; ci = 0; t_start = time.time(); stats = {"밝기": []}
    try:
        for f in range(f0, f1):
            while ci + 1 < len(cuts) and f >= starts[ci + 1]: ci += 1
            c = cuts[ci]; fi = f - starts[ci]; nf = max(1, starts[ci + 1] - starts[ci])
            un = c.get("_unit", 1)
            if not FORCE and fade_zone(c, fi, nf): un = 1       # 암전·바랜색·닦기 칸 구간은 1칸
            fi = fi - fi % un                                    # 컷 처음부터 세어 같은 그림을 un 칸 유지
            u = fi / max(1, nf - 1)
            sec = f / FPS
            act = tuple(i for i, s in enumerate(subs) if s["시작초"] <= sec < s["끝초"])
            title = c.get("제목") if (c.get("제목") and c["제목"]["시작초"] <= sec < c["제목"]["끝초"]) else None
            mul, gray = fade_amount(c, fi, nf)
            moving = is_moving(c); card = not c["_e"]["경로"]
            blink = ((f - starts[ci]) // 12) % 2 if card else 0
            key = (ci, act, bool(title), mul, gray, fi if moving else -1, blink)
            if key == last_key: pr.stdin.write(last_bytes); continue
            fresh += 1
            if card:
                fr = card_frame(" ".join(c.get("글자") or ["다음 이 시간에!"])[:20], f - starts[ci])
            else:
                im = open_img(c, cache)
                if moving or c.get("_still") is None or c["_still"][0] != id(im):
                    x0, y0, vw = view(c, u)
                    base = render_view(im, x0, y0, vw)
                    if not moving: c["_still"] = (id(im), base)
                else: base = c["_still"][1]
                fr = base.copy()
            if title:
                blend(fr, text_rgba([title["글"]], 120, [(255, 236, 170, 255)], 7), 0, 380)
            for i in act:
                s = subs[i]
                if i not in sub_cache:
                    sub_cache[i] = text_rgba(s["행"], 52, [KIND_COL.get(s["종류"], KIND_COL["대사"])] * len(s["행"]), 5)
                ov = sub_cache[i]; blend(fr, ov, 0, H - ov.shape[0] - 40)
            if gray > 0:
                g = fr.mean(axis=2, keepdims=True); fr = (fr * (1 - gray) + g * gray).astype(np.uint8)
            if mul < 1.0: fr = (fr.astype(np.float32) * mul).astype(np.uint8)
            if ci not in lab_cache: lab_cache[ci] = label_overlays(c)
            L, R = lab_cache[ci]; blend(fr, L, 16, 12); blend(fr, R, W - R.shape[1] - 16, 12)
            last_bytes = fr.tobytes(); last_key = key
            pr.stdin.write(last_bytes)
            if len(stats["밝기"]) < 400 and (f - f0) % 24 == 0: stats["밝기"].append(float(fr.std()))
            if (f - f0) % 480 == 0 and f > f0: log(f"{tag}진행 {f - f0}/{total}칸 · {time.time() - t_start:.0f}초")
        pr.stdin.close(); rc = pr.wait()
    except Exception:
        try: pr.kill()
        except Exception: pass
        ef.close(); raise
    ef.close()
    try: os.remove(wavp)
    except Exception: pass
    if rc != 0: raise SystemExit(f"ffmpeg 실패 {rc}: {open(errp, encoding='utf-8', errors='replace').read()[-300:]}")
    try: os.remove(errp)
    except Exception: pass
    return {"칸": total, "소리": used, "소리없음": miss, "화면표준편차최소": min(stats["밝기"]) if stats["밝기"] else 0, "만든칸": fresh, "걸린초": round(time.time() - t_start, 1)}


_ENC = {}
def video_encoder(ex, th):
    """그래픽카드 압축(엔비디아) 가능하면 그것, 아니면 컴퓨터 압축. 환경값 JJ_ENC=cpu 로 강제."""
    if "v" not in _ENC:
        v = None
        if os.environ.get("JJ_ENC", "gpu") != "cpu":
            try:
                r = subprocess.run([ex, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.2", "-c:v", "h264_nvenc",
                                    "-pix_fmt", "yuv420p", "-f", "null", "-"], capture_output=True, creationflags=NOWIN, timeout=60)
                if r.returncode == 0: v = ["-c:v", "h264_nvenc", "-preset", "p1", "-rc", "vbr", "-cq", os.environ.get("JJ_CQ", "26"), "-b:v", "0", "-pix_fmt", "yuv420p"]
            except Exception: v = None
        _ENC["v"] = v
    if _ENC["v"]: return list(_ENC["v"])
    return ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", os.environ.get("JJ_CRF", "23"), "-preset", os.environ.get("JJ_PRESET", "ultrafast"), "-threads", th]


def split_points(t, k):
    """컷 경계에서 칸 수가 비슷하게 k 조각으로 나눈 시각(초) 목록."""
    starts = [c["시작초"] for c in t["컷"]] + [t["총초"]]; tot = t["총초"]; pts = [0.0]
    for i in range(1, k):
        goal = tot * i / k; b = min(starts[1:-1], key=lambda x: abs(x - goal))
        if b > pts[-1] + 1: pts.append(b)
    pts.append(tot); return pts


def render_parallel(t, dst, k):
    """조각마다 따로 그려(여러 코어) 붙인 뒤 소리를 한 번에 얹는다."""
    ex = ffmpeg(); pts = split_points(t, k); segs = []; procs = []; t_start = time.time()
    th = str(max(1, (os.cpu_count() or 2) // max(1, len(pts) - 1)))
    for i in range(len(pts) - 1):
        sp = os.path.join(OUTDIR(), f"_조각{i}.mp4"); segs.append(sp)
        env = dict(os.environ, JJ_THREADS=th)
        ex_a = ["--칸단위", str(FORCE)] if FORCE else []
        procs.append(subprocess.Popen([sys.executable, os.path.abspath(__file__)] + ex_a + ["조각", "s01L", f"{pts[i]:.4f}", f"{pts[i+1]:.4f}", sp], env=env, creationflags=NOWIN))
    rcs = [p.wait() for p in procs]
    if any(rcs): raise SystemExit(f"조각 실패 {rcs}")
    lst = os.path.join(OUTDIR(), "_조각목록.txt")
    open(lst, "w", encoding="utf-8").write("".join("file '" + sp.replace("\\", "/") + "'\n" for sp in segs))
    cat = os.path.join(OUTDIR(), "_붙임.mp4")
    r = subprocess.run([ex, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", cat], capture_output=True, creationflags=NOWIN)
    if r.returncode: raise SystemExit("붙이기 실패 " + r.stderr.decode("utf-8", "replace")[-300:])
    mix, sr, used, miss = build_audio(t, 0.0, t["총초"]); wavp = dst + ".tmp.wav"
    ww = wave.open(wavp, "wb"); ww.setnchannels(1); ww.setsampwidth(2); ww.setframerate(sr)
    ww.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes()); ww.close()
    r = subprocess.run([ex, "-y", "-loglevel", "error", "-i", cat, "-i", wavp, "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                        "-t", f"{t['총초']:.4f}", dst], capture_output=True, creationflags=NOWIN)
    made = 0
    for sp in segs:
        try: made += json.load(open(sp + ".json", encoding="utf-8"))["만든칸"]
        except Exception: pass
    for f in segs + [sp + ".json" for sp in segs] + [lst, cat, wavp]:
        try: os.remove(f)
        except Exception: pass
    if r.returncode: raise SystemExit("소리 얹기 실패 " + r.stderr.decode("utf-8", "replace")[-300:])
    return {"칸": int(round(t["총초"] * FPS)), "만든칸": made, "소리": used, "소리없음": miss, "화면표준편차최소": 99, "걸린초": round(time.time() - t_start, 1), "조각수": len(segs)}


def probe(path):
    ex = ffmpeg(); r = subprocess.run([ex, "-hide_banner", "-i", path], capture_output=True, text=True, errors="replace", creationflags=NOWIN)
    s = r.stderr; m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", s)
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0
    v = re.search(r"Video: h264.*?(\d{3,4})x(\d{3,4})", s); fps = re.search(r"(\d+(?:\.\d+)?) fps", s)
    return {"길이": dur, "영상": bool(v), "크기": [int(v.group(1)), int(v.group(2))] if v else None, "초당칸": float(fps.group(1)) if fps else 0, "소리": "Audio: aac" in s}


def check_out(path, secs, tol=0.15):
    if not os.path.isfile(path) or os.path.getsize(path) < 10000: return ["결과 파일 없음·너무 작음"]
    p = probe(path); bad = []
    if abs(p["길이"] - secs) > tol + 0.05: bad.append(f"길이 {p['길이']:.2f}초 ≠ {secs:.2f}초")
    if p["크기"] != [W, H]: bad.append(f"크기 {p['크기']}")
    if abs(p["초당칸"] - FPS) > 0.5: bad.append(f"초당칸 {p['초당칸']}")
    if not p["소리"]: bad.append("소리 줄 없음")
    return bad


def check_table(t):
    bad = []; cs = t["컷"]; end = 0.0
    for c in cs:
        if abs(c["시작초"] - end) > 0.06: bad.append(f"{c['컷']} 앞에 틈/겹침 {c['시작초'] - end:.2f}초")
        end = c["시작초"] + c["길이초"]
    if abs(end - t["총초"]) > 0.1: bad.append(f"끝 {end:.2f} ≠ 총초 {t['총초']}")
    if len(t["효과음"]) < 10: bad.append("효과음 10건 미만(컷표 효과음 건수 이상)")
    return bad


def write_list(t, pl, path):
    rows = [{"컷": e["컷"], "시작초": e["시작초"], "길이초": e["길이초"], "그림번호": e["그림번호"], "쓴그림경로": e["경로"], "구분": e["구분"],
             "비고": e["비고"], "칸단위": e.get("칸단위"), "칸단위까닭": e.get("칸단위까닭")} for e in pl]
    units = {}
    for e in pl:
        if e.get("칸단위"): units[str(e["칸단위"])] = units.get(str(e["칸단위"]), 0) + 1
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump({"화": "s01L", "작성": _now(), "컷수": len(rows), "구분별": summary(pl), "단위별컷수": units, "칸단위강제": FORCE, "컷표": t.get("_경로"), "검수표": t.get("_검수표"), "컷": rows},
              open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


OUTDIR = lambda: P("결과", "s01L_시사용")


def tail():
    """영상 이름 꼬리 — 기존 영상(꼬리 없음)을 덮어쓰지 않게."""
    return "" if FORCE == 1 else (f"_강제{FORCE}단" if FORCE else "_3단")


def unit_note(pl):
    n = {}
    for e in pl: n[e.get("칸단위")] = n.get(e.get("칸단위"), 0) + 1
    return "단위별 컷 수 " + ", ".join(f"{k}칸 {v}컷" for k, v in sorted(n.items(), key=lambda x: str(x[0])))


def unit_log(r, total):
    log(f"칸단위 {FORCE or '자동(3·2·1)'} · 만든 칸 {r['만든칸']} / 영상 칸 {total} · 걸린 {r['걸린초']}초")


def run_real(mode):
    t = load_table(); bad = check_table(t)
    if bad: raise SystemExit("컷표 걸림: " + "; ".join(bad))
    pl = plan(t); lst = os.path.join(OUTDIR(), f"s01L_시사용{tail()}_컷목록.json"); write_list(t, pl, lst)
    log("그림 고르기", summary(pl), "→", lst)
    cuts = prep_cuts(t, pl); write_list(t, pl, lst); log("칸단위 정함", unit_note(pl))
    if mode == "점검": return 0
    if mode in ("첫장", "돌기"):
        fp = os.path.join(OUTDIR(), f"s01L_시사용{tail()}_첫장.mp4"); r = render(t, cuts, 0.0, FIRST_SEC, fp, "첫장 ")
        b = check_out(fp, FIRST_SEC); log("첫 장", r, "걸림:", b or "없음"); unit_log(r, int(round(FIRST_SEC * FPS)))
        if b or r["화면표준편차최소"] < 3: log("첫 장이 걸려 전체를 돌리지 않음"); return 1
        if mode == "첫장": return 0
    dst = os.path.join(OUTDIR(), f"s01L_시사용{tail()}.mp4")
    k = int(os.environ.get("JJ_WORKERS", str(max(1, min(4, os.cpu_count() or 2)))))
    r = render_parallel(t, dst, k) if k > 1 else render(t, cuts, 0.0, t["총초"], dst, "전체 ")
    b = check_out(dst, t["총초"]); log("전체", r, "걸림:", b or "없음"); unit_log(r, int(round(t["총초"] * FPS)))
    if not b: log("완료", dst)
    return 1 if b else 0


# ── 자체검사 ─────────────────────────────────────────────────────
def selftest():
    src = load_table(); tmp = tempfile.mkdtemp(prefix="시사자체검사_")
    try:
        set_art(tmp); log.path = os.path.join(tmp, "기록", "시사조립.txt")
        t = json.loads(json.dumps(src)); ok = True
        def must(c, m):
            nonlocal ok
            log(("통과 " if c else "걸림 ") + m)
            if not c: ok = False
        must(not check_table(t), "컷표 틈 없음·총초·효과음 건수: " + str(check_table(t)))
        # 가짜 그림: 번호마다 색 다른 4:3 그림. k02b·k05b·k13a 는 일부러 뺀다(정지 대체 시험), 한 판은 구판 폴더에 둔다
        ids = sorted({c["그림"] for c in t["컷"] if c["그림"]}); skip = {"k02b", "k05b", "k13a"}
        for n, gid in enumerate(ids):
            if gid in skip: continue
            fold = t["검수"][gid]["판"] if gid in t["검수"] else "s01L본편_화그림_평가용"
            d = os.path.join(tmp, "결과", fold, "완성"); os.makedirs(d, exist_ok=True)
            arr = np.zeros((864, 1152, 3), np.uint8); xx = np.linspace(0, 255, 1152, dtype=np.uint8)
            arr[:, :, 0] = xx[None, :]; arr[:, :, 1] = (n * 29) % 200 + 30; arr[:, :, 2] = np.linspace(40, 200, 864, dtype=np.uint8)[:, None]
            im = Image.fromarray(arr); ImageDraw.Draw(im).text((500, 400), gid, font=font(120), fill=(255, 255, 255)); im.save(os.path.join(d, gid + ".png"))
        # 가짜 조정본 한 장(조정본이 우선인지 시험)
        gid = next(c["그림"] for c in t["컷"] if c["그림"] and t["검수"].get(c["그림"], {}).get("등급") == "조정" and c["그림"] not in skip)
        d = os.path.join(tmp, "결과", "s01L_조정본"); os.makedirs(d); Image.new("RGB", (1152, 864), (200, 60, 60)).save(os.path.join(d, gid + ".png"))
        # 가짜 소리: 이름마다 사인파(실제 소리 파일이 있으면 그것을 씀)
        sd = os.path.join(tmp, "소리", "효과음90"); os.makedirs(sd)
        for s in t["효과음"]:
            q = find_wav_real(s["이름"])
            if q: shutil.copy(q, os.path.join(sd, s["이름"] + ".wav")); continue
            w = wave.open(os.path.join(sd, s["이름"] + ".wav"), "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
            x = (np.sin(np.arange(22050) * 2 * np.pi * 440 / 44100) * 12000).astype("<i2"); w.writeframes(x.tobytes()); w.close()
        pl = plan(t); sm = summary(pl)
        must(sm.get("정지대체", 0) >= 3, f"그림 없는 컷은 정지대체: {sm}")
        must(all(e["경로"] or e["구분"] == "글자카드" for e in pl), "모든 컷에 그림 또는 글자 카드가 있음")
        must(any(e.get("조정본") for e in pl), "조정본이 있으면 조정본을 씀")
        must(len(pl) == len(t["컷"]), "컷 수 일치")
        lst = os.path.join(OUTDIR(), "s01L_시사용_컷목록.json"); write_list(t, pl, lst); must(os.path.isfile(lst), "컷 목록 JSON 씀")
        cuts = prep_cuts(t, pl)
        for (a, b, nm) in ((0.0, 4.0, "앞(삑 정지음·자막)"), (22.0, 27.0, "오프닝 제목→바랜색 회상"), (113.5, 116.5, "암전"), (283.0, t["총초"], "끝 카드")):
            o = os.path.join(OUTDIR(), f"시험_{int(a)}.mp4"); r = render(t, cuts, a, b, o, nm + " ")
            bad = check_out(o, b - a); must(not bad and r["화면표준편차최소"] >= 3, f"{nm} {a}~{b}초 조립: {bad or '이상 없음'} 표준편차 {r['화면표준편차최소']:.1f} 소리 {r['소리']}")
        # 칸단위: 영상 칸 수 6915 · 같은 구간 길이·소리 일치 · 단위 규칙
        global FORCE
        must(int(round(t["총초"] * FPS)) == 6915, f"영상 칸 수 {int(round(t['총초'] * FPS))} = 6915")
        us = [c["_unit"] for c in cuts]; must(set(us) <= {1, 2, 3} and 3 in us and 2 in us and 1 in us, f"칸단위 1·2·3 모두 쓰임 {sorted(set(us))}")
        must(all(c["_unit"] == 1 for c in cuts if c.get("들어옴") is None and c["컷"] in ("01-1", "09-2") ) or load_edit() is None, "큰 효과 컷은 1칸")
        a, b2 = 60.0, 75.0; res = {}
        for fo in (1, 3, None):
            FORCE = fo; cs = prep_cuts(t, pl); o = os.path.join(OUTDIR(), f"단위_{fo}.mp4"); res[fo] = (render(t, cs, a, b2, o, f"칸단위{fo} "), probe(o))
        FORCE = None
        must(all(v[0]["칸"] == int(round(b2 * FPS)) - int(round(a * FPS)) for v in res.values()), "칸단위가 달라도 영상 칸 수 같음: " + str([v[0]["칸"] for v in res.values()]))
        must(abs(res[1][1]["길이"] - res[3][1]["길이"]) < 0.05 and abs(res[1][1]["길이"] - res[None][1]["길이"]) < 0.05, f"같은 구간 길이 일치 {[round(v[1]['길이'], 2) for v in res.values()]}")
        must(res[1][0]["소리"] == res[3][0]["소리"] == res[None][0]["소리"] and all(v[1]["소리"] for v in res.values()), "같은 구간 소리 일치")
        must(res[3][0]["만든칸"] <= res[1][0]["만든칸"], f"만든 칸 줄어듦: 1칸 {res[1][0]['만든칸']} → 3칸 {res[3][0]['만든칸']}")
        r = build_audio(t, 0.0, t["총초"]); must(len(r[2]) == len(t["효과음"]) and not r[3], f"효과음 컷표 {len(t['효과음'])}건 모두 자리 잡음: {len(r[2])}건, 없음 {r[3]}")
    except Exception:
        log("자체검사 오류", traceback.format_exc()); ok = False
    finally:
        set_art(os.environ.get("JJ_ART", r"D:\art_train"))
        shutil.rmtree(tmp, ignore_errors=True)
    log("자체검사", "통과" if ok else "걸림"); return 0 if ok else 1


def find_wav_real(name):
    for p in (os.path.join(os.environ.get("JJ_ART", r"D:\art_train"), "소리", "효과음90", name + ".wav"),
              os.path.join(os.environ.get("JJ_ART", r"D:\art_train"), "시사", "효과음", name + ".wav"),
              os.path.join(HERE, "..", "..", "art_train", "시사", "효과음", name + ".wav")):
        if os.path.isfile(p): return p
    return None


def main(a):
    global FORCE
    a = list(a)
    if "--칸단위" in a:
        i = a.index("--칸단위")
        try: FORCE = int(a[i + 1])
        except Exception: raise SystemExit("--칸단위 뒤에는 1·2·3 중 하나")
        if FORCE not in (1, 2, 3): raise SystemExit("--칸단위 는 1·2·3")
        del a[i:i + 2]
    mode = a[0] if a else "자체검사"
    if mode == "자체검사": return selftest()
    if mode in ("점검", "첫장"): return run_real(mode)
    if mode == "조각":
        t = load_table(); pl = plan(t); cuts = prep_cuts(t, pl)
        r = render(t, cuts, float(a[2]), float(a[3]), a[4], f"조각{a[2]} ", video_only=True)
        json.dump(r, open(a[4] + ".json", "w", encoding="utf-8"), ensure_ascii=False); log("조각", a[2], a[3], r); return 0
    if mode == "돌기":
        if selftest() != 0: log("자체검사가 걸려 멈춤"); return 1
        return run_real("돌기")
    print(__doc__); return 2


if __name__ == "__main__":
    try: sys.exit(main(sys.argv[1:]))
    except SystemExit as e:
        log("멈춤", e); sys.exit(e.code if isinstance(e.code, int) else 1)
    except Exception:
        log("오류", traceback.format_exc()); sys.exit(1)
