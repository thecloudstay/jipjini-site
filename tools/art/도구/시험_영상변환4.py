# -*- coding: utf-8 -*-
r"""1화 「사람 빠진 11컷」 영상째 변환 — 감독 지시 기록\영상째_11컷_지시.md (2026-12-02 06:05).
3차 프로그램(시험_영상변환3.py)·2차·1차·시사조립은 고치지 않고 가져다 부르기만 한다.

  요청 줄로만(그래픽 카드, 새치기):
    {"작업":"그리기","회차":"영상째11-배경","단계":"완성","새치기":true}          ← 배경주문 으로 쓴 센 칠(0.65) 덧칠 배경 10장
    {"작업":"실행","파일":"시험_영상변환4","인자":["찍기","03-5","03-7",...],"새치기":true}   ← 블렌더(사람 컷 지도, 장소별 한 번)
    {"작업":"실행","파일":"시험_영상변환4","인자":["변환","<컷>","<판>"],"새치기":true}        ← 영상째 변환 832(토막 컷은 ["변환","<컷>","<판>","1"|"2"])
  카드 안 쓰는 일(직접):  py 시험_영상변환4.py 배경주문 / 정지 <컷> / 묶기 <컷> <판> / 고름 <컷> <판>
판: a = 지시어·빼는말로 규격서 어긋남(안경·큰 머리)을 잡은 기본 / f = a + 얼굴 자리 깊이를 약하게 / 3차b·3차1 = 03-8 3차 결과
내는 것: D:\art_train\결과\영상째_11컷\<컷>.mp4 (1440×1080·24칸·컷표 길이 정확히) · <컷>_모음.jpg · <컷>\ (조건·칸·잰값) · 진행.txt
"""
import glob, json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, CODE)
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

B = r"D:\art_train"
OUT = os.path.join(B, "결과", "영상째_11컷")
LOG = os.path.join(OUT, "진행.txt")
TABLE = os.path.join(B, "시사", "s01L_시사_컷표.json")
MAPS = os.path.join(B, "입체", "컷그리기")              # 컷그리기 때 찍은 지금 카메라 지도(3차 k03i 새로 찍은 것과 색차 0.0)
ROUND = "영상째11-배경"                                  # 덧칠 배경 회차
PAINT = 0.65
FPS = 16; OFPS = 24; W0, H0 = 832, 624
OVL = 9                                                  # 토막 이음: 앞 토막 끝 9장을 다음 토막 처음 9장으로 고정(가림 0)
BREATH = 0.007
NOWIN = 0x08000000 if os.name == "nt" else 0
EP = "s01L"
SCENE = {"부동산앞": "a quiet street in front of a small real estate agency shop, bright daylight, static camera",
         "아파트앞": "in front of an old shabby apartment building at dawn, cool pale early morning light, static camera",
         "식탁": "a small cozy dining room at night with a wooden dining table and a laptop, warm indoor lamp light, static camera"}
BGDESC = {"부동산앞": "a quiet street in front of a small real estate agency shop, bright daylight",
          "아파트앞": "an old shabby apartment building at dawn, cool pale early morning light",
          "식탁": "a small cozy dining room at night, warm indoor lamp light"}
# 컷 → 그림·장소·시간·사람·움직임·지시어(사람 컷). %(sin)s %(sae)s 는 2차 규격서 글.
CUTS = {
    "04-4": {"pic": "k04d", "place": "아파트앞", "t": "새벽", "people": False, "bg": "close-up of a cracked old concrete apartment wall with a long crack, at dawn"},
    "04-6": {"pic": "k04f", "place": "아파트앞", "t": "새벽", "people": False, "bg": "close-up of a crooked tilted old metal balcony railing on an apartment building, at dawn"},
    "13-2": {"pic": "k13c", "place": "식탁", "t": "밤", "people": False, "bg": "top-down view of a wooden dining table with an open silver laptop, a yellow highlighter pen and a small measuring tape, at night"},
    "14-1": {"pic": "k14a", "place": "식탁", "t": "밤", "people": False, "bg": "a smartphone lying on a wooden dining table, seen from above at an angle, at night"},
    "03-8": {"pic": "k03i", "place": "부동산앞", "t": "낮", "people": True},
    "03-5": {"pic": "k03e", "place": "부동산앞", "t": "낮", "people": True, "motion": {"누구": "sin", "동작": "손흔들기", "동작기록": "13_26", "가운데": 1353, "칸걸음": 15, "칸수": 27},
             "desc": "Waist-up shot from slightly below. %(sin)s raises one arm high and waves it, shouting happily, looking to the left at his wife who is off-screen."},
    "03-7": {"pic": "k03h", "place": "부동산앞", "t": "낮", "people": True,
             "desc": "Chest-up shot with a tilted camera. %(sae)s sniffles with teary eyes, both hands clasped together in front of her chest, looking at her husband."},
    "04-7": {"pic": "k04g", "place": "아파트앞", "t": "새벽", "people": True,
             "desc": "Over-the-shoulder shot. In the foreground, the back of the head and shoulder of %(sae)s, glancing sideways. Beyond her shoulder, %(sin)s smiles brightly and innocently."},
    "09-3": {"pic": "k09d", "place": "식탁", "t": "밤", "people": True, "n": {"f": 65}, "핑퐁": {"f"},
             "desc": "Close-up insert shot at eye level of %(sin)s at night indoors; he pushes up his rectangular black-framed glasses and the lenses flash with a bright glint."},
    "03-4": {"pic": "k03d", "place": "부동산앞", "t": "낮", "people": True, "segs": 2,
             "desc": "Close-up of the face of %(sae)s, tears welling up and spreading in her eyes, looking at her husband to the right, breathing softly."},
    "03-1": {"pic": "k03a", "place": "부동산앞", "t": "낮", "people": True, "n": {"a": 49}, "핑퐁": {"a"},   # 시간이 모자라 토막 둘 대신 한 번 + 되감기(09:25 결정)
             "desc": "Far wide establishing shot of the street. A young couple stands small in the middle of the street facing each other: on the left %(sae)s, on the right %(sin)s."},
}
ORDER = ["04-4", "04-6", "13-2", "14-1", "03-8", "03-5", "03-7", "04-7", "09-3", "03-4", "03-1"]
FIX_POS = " The woman does NOT wear glasses. Normal head size, natural hair volume, same proportions as the reference image."
FIX_NEG = ", woman wearing glasses, big head, huge hair, helmet hair, oversized head"


def log(m):
    os.makedirs(OUT, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f: f.write(time.strftime("%H:%M ") + m + "\n")
    print(m, flush=True)


def table():
    return json.load(open(TABLE, encoding="utf-8"))


def cut_row(cut):
    t = table(); cs = t["컷"]
    for i, c in enumerate(cs):
        if c["컷"] == cut:
            nxt = cs[i + 1]["시작초"] if i + 1 < len(cs) else t["총초"]
            return c, int(round(c["시작초"] * OFPS)), int(round(nxt * OFPS))
    raise KeyError(cut)


def n_frames(cut):
    """컷 칸 수(24칸) 와 변환 장수(초당 16, 4k+1)."""
    _, f0, f1 = cut_row(cut); F = f1 - f0; need = F * FPS / OFPS
    return F, need


def cdir(cut, *a): return os.path.join(OUT, cut, *a)
def pdir(cut, var, *a): return os.path.join(OUT, cut, var + "판", *a)
def paint_path(cut):
    if cut == "03-8": return os.path.join(B, "결과", "시험영상변환3-k03i", "완성", "시험영상변환3-k03i-배경.png")
    return os.path.join(B, "결과", ROUND, "완성", "%s-%s.png" % (ROUND, CUTS[cut]["pic"]))
def mapf(cut, sfx):
    c = CUTS[cut]; return os.path.join(MAPS, "%s_%s_%s" % (EP, c["place"], c["t"]), "%s_컷%s_%s" % (c["place"], c["pic"], sfx))
def L(p, W, H, mode="RGB", rs=Image.LANCZOS): return Image.open(p).convert(mode).resize((W, H), rs)


def grow(m, n):
    if n <= 0: return m
    m = np.asarray(m, bool); a = m.copy()
    for ax in (0, 1):
        b = a.copy()
        for d in range(1, n + 1):
            if ax == 0: b[d:] |= a[:-d]; b[:-d] |= a[d:]
            else: b[:, d:] |= a[:, :-d]; b[:, :-d] |= a[:, d:]
        a = b
    return a


# ---------- 1. 덧칠 배경 주문(카드 안 씀, 그리기는 요청 줄로) ----------
def bg_order():
    import set_build as SB
    rel = lambda q: os.path.relpath(q, B).replace(os.sep, "/"); out = []
    for cut in ORDER:
        if cut == "03-8": continue
        c = CUTS[cut]
        o = {"id": "%s-%s" % (ROUND, c["pic"]), "종류": "배경", "단계": "완성", "씨앗": 52001, "배경": "꽉 채움", "인물": [], "걸음": 20,
             "장면": "영상째 11컷 %s %s 덧칠 배경(칠 %.2f, 지금 컷 카메라)" % (cut, c["pic"], PAINT), "학습파일": [], "크기": [1152, 864],
             "지시어_추가": "%s. Keep every object exactly where it is in the base image; repaint everything as hand-painted poster color background art with visible brush texture, painted outlines and subtle color variation." % (c.get("bg") or BGDESC[c["place"]]),
             "색밑그림": {"그림": rel(mapf(cut, "배경_셀.png")), "세기": PAINT},
             "깊이": {"그림": rel(mapf(cut, "배경_깊이8.png")), "세기": 0.7, "끝": 0.8},
             "윤곽": {"그림": rel(mapf(cut, "배경_윤곽.png")), "세기": 0.6, "끝": 0.7}, "먼저": False, "쓰는곳": "영상째 11컷",
             "공통": SB.STYLE, "빼는말_통째": SB.NEG}
        if c["place"] == "부동산앞":
            o["참고들"] = [{"그림": os.path.join(B, "결과", "s01L_세트일괄1201_211127", "완성", "s01L_세트부동산앞낮-부동산앞_가까이-칠50.png"), "방식": "전신", "세기": 0.3, "끝": 0.6}]
        for k in ("색밑그림", "깊이", "윤곽"):
            if not os.path.exists(os.path.join(B, o[k]["그림"])): log("배경주문: 지도 없음 %s" % o[k]["그림"]); return 3
        out.append(o)
    json.dump({"회차": ROUND, "설명": "영상째 11컷 — 같은 카메라 센 칠(0.65) 덧칠 배경", "주문": out},
              open(os.path.join(B, "주문", ROUND + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("덧칠 배경 주문 씀(회차 %s, %d장: %s)" % (ROUND, len(out), ", ".join(o["id"].split("-")[-1] for o in out)))
    return 0


# ---------- 2. 블렌더 찍기(사람 컷) ----------
def poses_of(cut):
    m = CUTS[cut].get("motion")
    if not m: return [None]
    st = m["가운데"] - (m["칸수"] // 2) * m["칸걸음"]
    return [st + i * m["칸걸음"] for i in range(m["칸수"])]


def shoot(cuts):
    import set_build as SB
    by = {}
    for cut in cuts: by.setdefault((CUTS[cut]["place"], CUTS[cut]["t"]), []).append(cut)
    rc = 0
    for (place, T), cl in by.items():
        sp = os.path.join(B, "세트", "%s_%s.json" % (EP, place)); S = SB._load(sp)
        act = SB._load(os.path.join(B, "배치_동작", "%s_%s.json" % (EP, place)))
        scenes, cams, ids = [], [], {}
        for cut in cl:
            pic = CUTS[cut]["pic"]; base = next(s for s in act["장"] if s["id"] == pic); c = S["컷카메라"][pic]
            for k, fr in enumerate(poses_of(cut), 1):
                s = json.loads(json.dumps(base)); s["id"] = "%s_m%02d" % (pic, k)
                mo = CUTS[cut].get("motion")
                if mo and fr is not None:
                    for p in s["인물"]:
                        if p["누구"] == mo["누구"]: p["자세"] = {"동작": mo["동작"], "동작기록": mo["동작기록"], "칸": fr}
                scenes.append(s)
                cid = "%s_컷%s_m%02d" % (place, pic, k); ids.setdefault(cut, []).append(cid)
                cams.append({"자리": c["자리"], "보는점": c["보는점"], "세로화각": c["세로화각"], "기울기": c.get("기울기") or 0.0, "화면": [SB.W0, SB.H0], "id": cid,
                             "각도": "컷 %s" % pic, "컷": s["id"], "배치인물": [dict(p) for p in s["인물"]], "보는대상": list((base.get("카메라") or {}).get("보는대상") or [])})
        md = os.path.join(OUT, "_지도_%s_%s" % (place, T)); os.makedirs(md, exist_ok=True)
        act_p = os.path.join(md, "배치.json")
        json.dump({"설명": "영상째 11컷 — %s (배치_동작 그대로, 움직임 컷은 동작 기록 칸마다)" % ",".join(cl), "공통": act.get("공통"), "장": scenes}, open(act_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        J = SB.shoot_order(S, ["중간"], ["sae"], T); J["배우표시"] = ["sae"]; J["카메라"] = cams
        jp = os.path.join(md, "촬영.json"); SB._dump(jp, J)
        led = os.path.join(B, "자산창고", "자산창고_대장.json"); t0 = time.time()
        r = SB.shoot(sp, jp, md, "블렌더", led if os.path.exists(led) else None, {"맵핑표": None, "배치": act_p})
        sec = round(time.time() - t0, 1)
        log("[찍기 %s_%s] %s — %s %s초, 카메라 %d, 건너뜀 %s" % (place, T, ",".join(cl), r.get("엔진"), sec, len(cams), len(r.get("건너뛴컷") or [])))
        if r.get("엔진") != "블렌더": rc = 1; continue
        for cut in cl:
            try: make_cond(cut, md, ids[cut], sec)
            except Exception as e: log("[%s] 조건 만들기 실패: %s" % (cut, e)); rc = 1
    return rc


def make_cond(cut, md, cids, sec):
    cond = cdir(cut, "조건"); os.makedirs(cond, exist_ok=True)
    I = lambda q, m=None: np.asarray(Image.open(q).convert(m) if m else Image.open(q))
    info = []
    for k, cid in enumerate(cids, 1):
        p = os.path.join(md, cid)
        A = I(p + "_배우A.png", "RGB"); vis = (A[..., 0] >= 1) & (A[..., 1] >= 1)
        bd = I(p + "_깊이.png").astype(np.float64); ad = I(p + "_배우깊이.png").astype(np.float64)
        lo = min(bd[bd > 0].min(), ad[ad > 0].min() if (ad > 0).any() else bd.max()); hi = max(bd.max(), ad.max())
        dd = np.where(vis & (ad > 0), ad, bd); d8 = np.clip((dd - lo) / (hi - lo) * 234 + 20, 0, 255).astype(np.uint8); d8[dd == 0] = 0
        Image.fromarray(np.dstack([d8] * 3)).save(os.path.join(cond, "m%02d_깊이8.png" % k))
        Image.fromarray((vis * 255).astype(np.uint8)).save(os.path.join(cond, "m%02d_실루엣.png" % k))
        if os.path.exists(p + "_부위.png"): shutil.copyfile(p + "_부위.png", os.path.join(cond, "m%02d_부위.png" % k))
        if k == 1:
            for sfx in ("_셀.png", "_깊이8.png", "_윤곽.png"): shutil.copyfile(p + sfx, os.path.join(cond, "배경" + sfx))
            cel = I(p + "_셀.png", "RGB").copy(); cel[vis] = (200, 196, 190); Image.fromarray(cel).save(os.path.join(cond, "인형_셀.png"))
        info.append(round(float(vis.mean()), 4))
    json.dump({"초": sec, "칸수": len(cids), "인형비율": info}, open(cdir(cut, "잰값_찍기.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("[%s] 조건 지도 %d칸 (인형 비율 %s~%s)" % (cut, len(cids), min(info), max(info)))


# ---------- 3. 영상째 변환(카드) ----------
HEADCOL = ("머리카락", "얼굴", "눈", "코")


def head_mask(cut, k, W, H):
    p = cdir(cut, "조건", "m%02d_부위.png" % k); jp = None
    if not os.path.exists(p): return np.zeros((H, W), bool)
    md = os.path.join(OUT, "_지도_%s_%s" % (CUTS[cut]["place"], CUTS[cut]["t"]))
    for f in glob.glob(os.path.join(md, "*_컷%s_m%02d_부위.json" % (CUTS[cut]["pic"], k))): jp = f
    cols = json.load(open(jp, encoding="utf-8"))["부위색"] if jp else {}
    a = np.asarray(Image.open(p).convert("RGB").resize((W, H), Image.NEAREST)).astype(np.int16); m = np.zeros((H, W), bool)
    for nm in HEADCOL:
        if nm in cols: m |= (np.abs(a - np.array(cols[nm])).sum(-1) < 6)
    return m


def layers(cut, W, H, t0, n, var):
    """전체 시간축 t0..t0+n-1(초당 16) → [(깊이 조건 RGB, 인물 가림)] — 움직임 컷은 칸마다 자세, 서기 컷은 숨쉬기(±0.7%, 2.5초)."""
    cond = cdir(cut, "조건"); bgd = np.asarray(L(os.path.join(cond, "배경_깊이8.png"), W, H))
    P = len(poses_of(cut)); cache = {}
    def pose(k):
        if k not in cache:
            dep = np.asarray(L(os.path.join(cond, "m%02d_깊이8.png" % k), W, H)).copy()
            sil = np.asarray(Image.open(os.path.join(cond, "m%02d_실루엣.png" % k)).convert("L").resize((W, H), Image.NEAREST)) > 127
            if var == "f":                                   # 얼굴 자리 깊이를 약하게: 회색(127) 쪽으로 65% 당김
                hm = grow(head_mask(cut, k, W, H), 4) & sil
                d = dep.astype(np.float32); d[hm] = 127 + (d[hm] - 127) * 0.35; dep = d.astype(np.uint8)
            cache[k] = (dep, sil)
        return cache[k]
    out = []
    for t in range(t0, t0 + n):
        if P > 1:
            k = min(P, t // 2 + 1); dep, sil = pose(k)
            dd = bgd.copy(); dd[sil] = dep[sil]; out.append((dd, sil)); continue
        dep, sil = pose(1)
        cols = np.where(sil.any(0))[0]
        if not len(cols): out.append((bgd.copy(), sil)); continue
        xs = sil.any(0); gaps = [x for x in range(cols.min(), cols.max()) if not xs[x]]
        cut_x = int(np.median(gaps)) if gaps else int(np.median(cols)); parts = []
        for side, ph in (("왼", 0.0), ("오", 1.7)):
            m = sil.copy()
            if side == "왼": m[:, cut_x:] = False
            else: m[:, :cut_x] = False
            if m.any(): parts.append((m, ph))
        dd = bgd.copy(); mm = np.zeros((H, W), bool)
        for m, ph in parts:
            s = 1.0 + BREATH * np.sin(2 * np.pi * t / (FPS * 2.5) + ph)
            y1 = np.where(m.any(1))[0].max()
            lay = np.dstack([dep, m[..., None].astype(np.uint8) * 255])
            li = Image.fromarray(lay).resize((W, max(1, int(round(H * s)))), Image.BILINEAR)
            off = int(round(y1 * s)) - y1
            can = Image.new("RGBA", (W, H)); can.paste(li, (0, -off))
            c = np.asarray(can); mk = c[..., 3] > 127
            dd[mk] = c[..., :3][mk]; mm |= mk
        out.append((dd, mm))
    return out


def seg_plan(cut, var="a"):
    """[(시작칸, 장수)] 초당 16 — 한 토막 최대 89장(4k+1), 토막 컷은 앞 토막 끝 OVL 장을 겹침."""
    F, need = n_frames(cut); segs = CUTS[cut].get("segs", 1)
    def up(x): x = int(np.ceil(x)); return x + ((1 - x) % 4)
    if (CUTS[cut].get("n") or {}).get(var): return [(0, CUTS[cut]["n"][var])]
    if segs == 1: return [(0, min(89, up(need)))]
    n1 = 81; rest = need - n1 + OVL; n2 = min(89, up(rest))
    return [(0, n1), (n1 - OVL, n2)]


DESC_B = {   # b판: a판에서 인물이 뒤바뀐 컷(04-7 — 정면 인물을 안경 쓴 여자로, 앞 뒷모습을 남자로 그림)
    "04-7": "Over-the-shoulder shot. The MAN faces the camera on the right side and smiles brightly and innocently: %(sin)s. "
            "In the left foreground only the back of a woman's head is seen from behind: brown bob cut hair and the shoulder of a cream knit sweater, her face is not visible."}


def prompt(cut, var="a"):
    import 시험_영상변환2 as V2
    d = (DESC_B.get(cut) if var == "b" else None) or CUTS[cut]["desc"]
    d = d % {"sin": V2.SIN, "sae": V2.SAE}
    return "%s. %s %s. The characters look exactly like the reference image: the man on the right and the woman on the left." % (V2.STYLE_STRONG, d, SCENE[CUTS[cut]["place"]]) + FIX_POS


def convert(cut, var="a", seg=0):
    import comfy
    import 시험_영상변환 as V1, 시험_영상변환2 as V2, 시험_영상변환3 as V3
    W, H = W0, H0; plan = seg_plan(cut, var); si = max(0, seg - 1); t0, n = plan[si]
    d = pdir(cut, var); os.makedirs(d, exist_ok=True); tag = "%s_%s%s" % (cut.replace("-", ""), var, ("_s%d" % seg) if seg else "")
    name = "v11_" + tag
    paint = paint_path(cut)
    if not os.path.exists(paint): log("[%s] 덧칠 배경 없음: %s" % (cut, paint)); return 3
    log("[%s] 변환 시작 — 판 %s%s · %dx%d · %d장(시간 %d~%d, 초당 16)" % (cut, var, (" 토막 %d" % seg) if seg else "", W, H, n, t0, t0 + n - 1))
    if not comfy.start(): log("[%s] 그림 프로그램이 안 켜짐" % cut); return 2
    bgc = np.asarray(L(paint, W, H)); ims, ms = [], []
    mdir = os.path.join(d, "가림%s" % (("_s%d" % seg) if seg else "")); shutil.rmtree(mdir, ignore_errors=True); os.makedirs(mdir)
    prev = None
    if seg == 2:
        prev = sorted(glob.glob(os.path.join(d, "칸_s1", "f*.png")))[-OVL:]
        if len(prev) < OVL: log("[%s] 앞 토막 칸 없음" % cut); return 5
    for i, (dd, mm) in enumerate(layers(cut, W, H, t0, n, var)):
        Image.fromarray((mm * 255).astype(np.uint8)).save(os.path.join(mdir, "m%03d.png" % i))
        if prev is not None and i < OVL:                  # 앞 토막이 그린 칸을 그대로(가림 0)
            ims.append(Image.open(prev[i]).convert("RGB").resize((W, H))); ms.append(Image.new("RGB", (W, H), (0, 0, 0))); continue
        m = grow(mm, 8); a = bgc.copy(); dx = dd.copy(); dx[dx.max(-1) < 12] = 127; a[m] = dx[m]
        ims.append(Image.fromarray(a)); ms.append(Image.fromarray((m * 255).astype(np.uint8)).convert("RGB"))
    def wr(imgs, nm):
        tmp = os.path.join(d, "_임시_" + nm); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
        for i, im in enumerate(imgs): im.save(os.path.join(tmp, "c%04d.png" % i))
        V1.make_mp4(os.path.join(tmp, "c%04d.png"), os.path.join(comfy.COMFY, "input", nm + ".mp4"), FPS); shutil.rmtree(tmp, ignore_errors=True); return nm + ".mp4"
    vids = {"inpaint": wr(ims, name + "_inpaint"), "mask": wr(ms, name + "_mask")}
    refimg = V3.ref_canvas(W, H); comfy.free(); time.sleep(3)
    wf = V2.workflow(name, W, H, "나", "둘", "강", vids, refimg, 1203)
    wf["4"]["inputs"]["text"] = prompt(cut, var)
    wf["5"]["inputs"]["text"] += FIX_NEG
    for nid in list(wf):
        if wf[nid]["class_type"] == "WanVaceToVideo": wf[nid]["inputs"]["length"] = n
    wf["14"]["inputs"]["filename_prefix"] = "vace11/%s" % name
    mw = V1.MemWatch(); base = mw.read(); mw.start(); tt = time.time(); err = None; outs = None
    try: outs = comfy.run(wf, timeout=7200)
    except Exception as e: err = str(e)
    wall = time.time() - tt; mw.stop = True; time.sleep(1.2)
    rec = {"컷": cut, "판": var, "토막": seg, "시작칸": t0, "장수": n, "크기": [W, H], "초당": FPS, "씨앗": 1203, "지시어": wf["4"]["inputs"]["text"], "빼는말": wf["5"]["inputs"]["text"],
           "걸린초": round(wall, 1), "시간나눔": dict(comfy.LAST), "카드메모리_시작MB": base, "카드메모리_최대MB": mw.mx, "오류": err, "덧칠배경": paint,
           "얼굴깊이약하게": var == "f"}
    rp = os.path.join(d, "잰값_변환%s.json" % (("_s%d" % seg) if seg else ""))
    if err:
        rec["그림프로그램_기록끝"] = comfy.log_tail(30); json.dump(rec, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        log("[%s] 실패(%.0f초): %s" % (cut, wall, err[:200])); comfy.free(); return 4
    files = sorted(comfy.out_path(it) for v in outs.values() for it in (v.get("images") or []) if it.get("type", "output") == "output" and str(it.get("filename", "")).startswith(name + "_"))
    raw = os.path.join(d, "칸" + (("_s%d" % seg) if seg else "")); shutil.rmtree(raw, ignore_errors=True); os.makedirs(raw)
    for i, f in enumerate(files): shutil.copyfile(f, os.path.join(raw, "f%03d.png" % i))
    rec["나온장수"] = len(files); comfy.free(); json.dump(rec, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("[%s] 변환 끝 — 판 %s%s %.0f초(실행 %s초), 카드 최대 %dMB(시작 %dMB), %d장" % (cut, var, (" 토막 %d" % seg) if seg else "", wall, comfy.LAST.get("실행초"), mw.mx, base, len(files)))
    if seg in (0, len(seg_plan(cut, var))):                     # 마지막 토막까지 끝나면 카드 없이 묶기 + 바꿔 끼우기(줄을 붙잡지 않게 따로 띄움)
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "묶기", cut, var], creationflags=NOWIN, cwd=HERE)   # 대표 확정 12-02 09:27: 시사판(바꿔끼우기) 안 만듦 — 묶기만
    return 0


# ---------- 4. 덮기·카메라·영상(카드 안 씀) ----------
def ff():
    import 시사조립 as SJ
    return SJ.ffmpeg()


def raw_list(cut, var):
    """(날것 칸 경로, 가림 경로) 전체 시간축 차례. 03-8 은 3차 결과(3차b·3차1)."""
    if var.startswith("3차"):
        d = os.path.join(B, "결과", "시험_영상변환", "3차", "컷_k03i") + (os.sep + "b판" if var == "3차b" else "")
        return sorted(glob.glob(os.path.join(d, "칸", "f*.png"))), None
    d = pdir(cut, var); segs = len(seg_plan(cut, var))
    if segs == 1:
        return sorted(glob.glob(os.path.join(d, "칸", "f*.png"))), sorted(glob.glob(os.path.join(d, "가림", "m*.png")))
    r1 = sorted(glob.glob(os.path.join(d, "칸_s1", "f*.png"))); r2 = sorted(glob.glob(os.path.join(d, "칸_s2", "f*.png")))
    m1 = sorted(glob.glob(os.path.join(d, "가림_s1", "m*.png"))); m2 = sorted(glob.glob(os.path.join(d, "가림_s2", "m*.png")))
    return r1 + r2[OVL:], m1 + m2[OVL:]


def masks_03_8(n, W, H):
    import 시험_영상변환3 as V3
    return [mm for _, mm in V3.cut_layers("k03i", W, H, n)]


def cam_frames(cut, frames_rgb, F):
    """832 그림들(초당 16) → 컷표 카메라를 넣은 1440×1080 칸 F 장(24칸) 만들개."""
    import 시사조립 as SJ
    c, _, _ = cut_row(cut); cc = {"카메라": c.get("카메라") or {"종류": "고정"}, "_box": None}
    n = len(frames_rgb)
    for i in range(F):
        j = min(n - 1, int(i * FPS / OFPS)); u = i / max(1, F - 1)
        x0, y0, vw = SJ.view(cc, u)
        im = frames_rgb[j] if isinstance(frames_rgb[j], Image.Image) else Image.open(frames_rgb[j]).convert("RGB")
        if im.size != (SJ.W, SJ.H): im = im.resize((SJ.W, SJ.H), Image.LANCZOS)
        yield SJ.render_view(im, x0, y0, vw)


def write_mp4(gen, F, dst):
    tmp = dst + ".tmp.mp4"
    cmd = [ff(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1440x1080", "-r", str(OFPS), "-i", "-",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "medium", "-frames:v", str(F), "-movflags", "+faststart", tmp]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN); k = 0
    for fr in gen: pr.stdin.write(np.ascontiguousarray(fr, dtype=np.uint8).tobytes()); k += 1
    pr.stdin.close(); err = pr.stderr.read().decode("utf-8", "replace"); rc = pr.wait()
    if rc: raise RuntimeError("ffmpeg 실패: " + err[-300:])
    os.replace(tmp, dst); return k


def sheet(paths_or_imgs, dst, labels):
    tw, th = 320, 240; n = len(paths_or_imgs); cols = 6; rows = (n + cols - 1) // cols
    S = Image.new("RGB", (tw * cols, th * rows))
    for i, p in enumerate(paths_or_imgs):
        im = p if isinstance(p, Image.Image) else Image.open(p).convert("RGB")
        im = im.resize((tw, th)); dr = ImageDraw.Draw(im); dr.rectangle((0, 0, 64, 16), fill=(0, 0, 0)); dr.text((3, 2), labels[i], fill=(255, 255, 0))
        S.paste(im, ((i % cols) * tw, (i // cols) * th))
    S.save(dst, quality=90)


def probe(path):
    import 시사조립 as SJ
    return SJ.probe(path)


def finish_cut(cut, var, t_start, how, extra=None):
    F, _ = n_frames(cut); dst = os.path.join(OUT, cut + ".mp4"); p = probe(dst)
    rec = {"컷": cut, "판": var, "방법": how, "칸": F, "길이초_컷표": round(F / OFPS, 3), "영상": p, "묶기초": round(time.time() - t_start, 1), "때": time.strftime("%Y-%m-%d %H:%M:%S")}
    rec.update(extra or {})
    json.dump(rec, open(os.path.join(OUT, cut + "_기록.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("[%s] 컷 영상 — %s · %d칸 %.2f초 · %s · 판 %s" % (cut, how, F, p.get("길이", 0), p.get("크기"), var))


def overlay_fit(raw, masks, bgc, W, H):
    """맞춤 덮기(3차 최선): 가림 8화소 넓힘 + 모델이 가림 밖으로 그린 몸(배경판과 RGB 차 > 40, 인물 둘레 40화소 안, 4화소 넓힘), 가장자리 흐림 3."""
    out = []; half = []
    for j, p in enumerate(raw):
        g = np.asarray(Image.open(p).convert("RGB").resize((W, H)), dtype=np.float32)
        mm = masks[min(j, len(masks) - 1)]
        if isinstance(mm, str): mm = np.asarray(Image.open(mm).convert("L")) > 127
        mk = grow(mm, 8); mk = mk | grow((np.abs(g - bgc).mean(-1) > 40) & grow(mk, 40), 4)
        a = (np.asarray(Image.fromarray((mk * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255.0)[..., None]
        o = np.clip(g * a + bgc * (1 - a), 0, 255)
        if j % 8 == 0: half.append(float(((np.abs(o - g).mean(-1) > 25) & (np.abs(o - bgc).mean(-1) > 25)).sum()))
        out.append(Image.fromarray(o.astype(np.uint8)))
    return out, half


def bind(cut, var, then_swap=False):
    t_start = time.time(); W, H = W0, H0
    raw, masks = raw_list(cut, var)
    if not raw: log("[%s] 묶기: 날것 칸 없음(판 %s)" % (cut, var)); return 3
    paint = paint_path(cut); bgc = np.asarray(L(paint, W, H), dtype=np.float32)
    if masks is None: masks = masks_03_8(len(raw), W, H)
    comp, half = overlay_fit(raw, masks, bgc, W, H)
    F0, need0 = n_frames(cut)
    if var in (CUTS.get(cut, {}).get("핑퐁") or ()):          # 되감기: 앞으로·뒤로 번갈아 컷 길이(초당 16 장수)까지 채움
        base = list(comp); seq = list(comp)
        while len(seq) < need0: seq += base[-2::-1] if len(seq) // max(1, len(base) - 1) % 2 else base[1:]
        comp = seq[:int(np.ceil(need0))]
    od = pdir(cut, var) if not var.startswith("3차") else cdir(cut, var); os.makedirs(od, exist_ok=True)
    cd = os.path.join(od, "덮음_칸"); shutil.rmtree(cd, ignore_errors=True); os.makedirs(cd)
    for i, im in enumerate(comp): im.save(os.path.join(cd, "f%03d.png" % i))
    # 떨림(인물 가림 밖) — 덮은 판은 배경판 그대로라 0 에 가까워야 함
    allm = np.zeros((H, W), bool)
    for mm in masks[::4]: allm |= (np.asarray(Image.open(mm).convert("L")) > 127) if isinstance(mm, str) else mm
    sm = ~grow(allm, 12)
    g = [np.asarray(Image.open(p).convert("L").resize((W, H)), dtype=np.float32) for p in raw[::2]]
    jit_raw = round(float(np.mean([np.abs(g[i + 1] - g[i])[sm].mean() for i in range(len(g) - 1)])), 2) if len(g) > 1 else 0
    F, _ = n_frames(cut)
    write_mp4(cam_frames(cut, comp, F), F, os.path.join(OUT, cut + ".mp4"))
    picks = [int(i * (len(comp) - 1) / 11) for i in range(12)]
    sheet([comp[i] for i in picks], os.path.join(OUT, cut + "_모음.jpg"), ["%d" % (i + 1) for i in picks])
    finish_cut(cut, var, t_start, "영상째 변환 832 · 맞춤 덮기 · 컷표 카메라", {"날것장수": len(raw), "떨림_날것_가림밖": jit_raw, "반쯤지운화소_평균": round(float(np.mean(half)), 1) if half else None,
                                                                 "덧칠배경": paint})
    if then_swap: log("바꿔끼우기 부르지 않음 — 대표 확정(12-02 09:27) 시사판 안 만들기")
    return 0


# ---------- 5. 사람 없는 컷: 센 칠 정지 그림 + 컷표 카메라 ----------
ALIEN = ["새댁들의 수다방", "ㅅㅐㄷㅐㄱ ㄴㅏㄹㅏ ㅇㅔ 오신걸 ㅎㅘㄴ영ㅎㅐ용~^^*", "1999ㄴㅕㄴ생 ㅅㅐㅇ방 ㅂㅏㄹㅏ보ㄱㅣ★", "ㄱㅏ구ㄴㅡㄴ ㅎㅏㄴㄷㅐ만 ㅅㅏ도 ㄷㅚ남요??",
         "☞ ㄷㅐㅅ글 쓰ㄱㅣ ☜", "ㅋㅋㅋ 다ㅇㅠ ㄲㅓ 같ㅇㅏ요 >_<", "ㅅㅣㄴ혼집 ㅈㅏ랑 ㄱㅔ시판 ♬"]


def phone_layer(cut, im):
    """14-1: 휴대전화 화면에 외계어 카페 글(그림 모델이 글을 못 써 2D 글자 층으로 얹음). 휴대전화 자리는 블렌더 셀의 회색 판."""
    import 시사조립 as SJ
    W, H = im.size
    cel = np.asarray(Image.open(mapf(cut, "배경_셀.png")).convert("RGB").resize((W, H), Image.NEAREST)).astype(np.int16)
    cy, cx = H // 2, W // 2; c0 = cel[int(H * 0.6), cx]                           # 화면 가운데 아래쪽 = 휴대전화 판
    m = (np.abs(cel - c0).sum(-1) < 10)
    from scipy import ndimage
    lab, nl = ndimage.label(m); m = lab == lab[int(H * 0.6), cx]
    ys, xs = np.where(m); x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    inner = ~grow(~m, max(4, (x1 - x0) // 14))                                      # 테두리(베젤) 남김
    scr = Image.new("RGB", (W, H), (226, 238, 246)); d = ImageDraw.Draw(scr)
    d.rectangle((x0, y0, x1, y0 + (y1 - y0) * 0.11), fill=(255, 170, 190))
    fs = max(12, int((x1 - x0) / 10)); y = y0 + (y1 - y0) * 0.025; lx = x0 + (x1 - x0) * 0.12; maxw = (x1 - x0) * 0.76
    for i, ln in enumerate(ALIEN):
        f = SJ.font(fs if i else int(fs * 0.9)); rows, cur = [], ""
        for ch in ln:                                                               # 화면 폭에 맞춰 글자 단위로 줄바꿈
            if d.textlength(cur + ch, font=f) > maxw: rows.append(cur); cur = ch
            else: cur += ch
        rows.append(cur)
        for r in rows:
            if y + fs > y1 - (y1 - y0) * 0.04: break
            d.text((lx if i else x0 + (x1 - x0) * 0.1, y), r, font=f, fill=(60, 40, 90) if i else (255, 255, 255)); y += fs * 1.25
        y += fs * (0.6 if i == 0 else 0.35)
    a = np.asarray(Image.fromarray((inner * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32)[..., None] / 255.0
    o = np.asarray(im, dtype=np.float32) * (1 - a * 0.92) + np.asarray(scr, dtype=np.float32) * a * 0.92
    return Image.fromarray(o.astype(np.uint8)), {"화면자리": [int(x0), int(y0), int(x1), int(y1)], "글줄": len(ALIEN)}


def still(cut):
    t_start = time.time(); p = paint_path(cut)
    if not os.path.exists(p): log("[%s] 덧칠 배경 없음: %s" % (cut, p)); return 3
    im = Image.open(p).convert("RGB").resize((1440, 1080), Image.LANCZOS); extra = {"덧칠배경": p}
    if cut == "14-1": im, info = phone_layer(cut, im); extra["글자층"] = info
    F, _ = n_frames(cut)
    write_mp4(cam_frames(cut, [im], F), F, os.path.join(OUT, cut + ".mp4"))
    fr = list(cam_frames(cut, [im], F)); picks = [int(i * (F - 1) / 5) for i in range(6)]
    sheet([Image.fromarray(fr[i]) for i in picks], os.path.join(OUT, cut + "_모음.jpg"), ["%d" % (i + 1) for i in picks])
    old = np.asarray(Image.open(mapf(cut, "배경_셀.png")).convert("RGB").resize((640, 480)), dtype=np.float32)
    new = np.asarray(Image.open(p).convert("RGB").resize((640, 480)), dtype=np.float32); extra["원화면대비색차"] = round(float(np.abs(old - new).mean()), 1)
    finish_cut(cut, "정지", t_start, "센 칠(0.65) 정지 그림 + 컷표 카메라" + (" + 2D 글자 층" if cut == "14-1" else ""), extra)
    return 0


def swap():
    log("바꿔끼우기 막힘 — 대표 확정(12-02 09:27) 시사판 안 만들기"); return 0


def _swap_old():
    r = subprocess.run([sys.executable, os.path.join(HERE, "영상째_바꿔끼우기.py")], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN)
    log("바꿔 끼운 시사판 다시 만듦 — 끝코드 %s %s" % (r.returncode, (r.stdout or "").strip().splitlines()[-1:] if r.stdout else (r.stderr or "")[-200:]))
    return r.returncode


def main(a):
    if not a: print(__doc__); return 1
    try:
        if a[0] == "배경주문": return bg_order()
        if a[0] == "찍기": return shoot(a[1:])
        if a[0] == "변환": return convert(a[1], a[2] if len(a) > 2 else "a", int(a[3]) if len(a) > 3 else 0)
        if a[0] == "묶기": return bind(a[1], a[2] if len(a) > 2 else "a", len(a) > 3 and a[3] == "끼우기")
        if a[0] == "정지": return still(a[1])
        if a[0] == "끼우기": return swap()
    except Exception as e:
        import traceback; log("오류(%s): %s" % (" ".join(a[:3]), str(e)[:300]))
        os.makedirs(OUT, exist_ok=True)
        open(os.path.join(OUT, "오류_%s.txt" % "_".join(a[:3])), "w", encoding="utf-8").write(traceback.format_exc()); return 9
    print(__doc__); return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
