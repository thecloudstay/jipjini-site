# -*- coding: utf-8 -*-
r"""배경판 공유 규칙 · 본편 주문 틀 만들기 · 공유 판 비틀어 맞추기 · 장소 재질 문장. ★ 「다」 방식(흰 바탕 인물 → 오려 배경판 위 합성)

2026-11-30 대표 결정: 「다」 방식 채택. 조건 「배경의 벽과 바닥을 구분한 뒤, 인물은 바닥에 서 있어야 함」.
이 파일은 그림 프로그램 없이 돈다(저장소 쪽에서 주문을 만들고, 대표 컴퓨터에서는 qwen_edit.py·painter.py 가 불러 씀).

1) 배경판 공유 규칙(컷 → 배경판)
   같은 장소(배치 파일) · 같은 시간대 이고, 카메라 자리가 0.3m 안이며, 공유 판을 이 컷 카메라로 돌려 맞췄을 때(카메라 회전만으로 보는 비틀기)
   이 컷 화면의 99% 이상이 판 안에 들어오면 판 하나를 같이 쓴다. 판은 묶음에서 화각이 가장 넓은 컷의 카메라로 그린다.
   자리 0.3m 를 넘으면 공유하지 않는다 — 「다」는 인물 발을 이 컷 카메라의 바닥 위 점에 맞추므로, 카메라 자리가 다르면 바닥·가구 원근이 어긋나
   인물이 떠 보이거나 크기가 틀린다(설계서 2항의 「방위 ±12도·높이 ±0.35m」만 보는 규칙은 자리가 1.2~1.3m 다른 컷도 묶어 「다」에 못 씀).
2) 본편 주문 틀: 컷마다 ① 배경판 1장(공유 묶음이면 묶음에 1장) ② 인물 합성 1장(사람·소품이 없는 풍경 컷은 배경판이 곧 열쇠 그림).
3) 공유 판 비틀어 맞추기 warp_plate(): 판 카메라 → 컷 카메라, 회전·화각만(자리 차이는 무시하고 기록).
4) 장소 재질 문장 material_say(): 벽과 바닥 재질·색을 영어 지시문으로(배경카메라.json 「재질」 → 배치 파일 「재질」 → 안의 표).

  python bg_orders.py 주문 --화그림 /home/claude/work/s01L_화그림.json --배치 /home/claude/work/배치 --입체 <scene3d 결과 폴더>
                          [--배경주문 /home/claude/work/s01L_배경주문.json] [--회차 s01L본편] [--출력 <폴더>]
  python bg_orders.py 공유 --입체 <폴더> [--배경주문 …]          → 공유 묶음과 판 수만 찍음
  python bg_orders.py 자체검사
"""
import glob, json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 걸음표   # 세트·배경 걸음 수 한 자리(2026-12-02 정9)

HERE = os.path.dirname(os.path.abspath(__file__))
ART = r"D:\art_train"
W0, H0 = 1152, 864
SHARE_POS = 0.30     # 카메라 자리 차(미터) 상한
SHARE_COVER = 0.99   # 비튼 판이 컷 화면을 덮는 비율 하한
UP = (0.0, 0.0, 1.0)


# ───────────────────────── 카메라(scene3d.Cam 과 같은 계산) ─────────────────────────
def _sub(a, b): return [a[i] - b[i] for i in range(3)]
def _dot(a, b): return sum(a[i] * b[i] for i in range(3))
def _cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
def _nrm(a):
    n = math.sqrt(_dot(a, a)) or 1e-9; return [x / n for x in a]

def cam_basis(c):
    """카메라 사전(자리·보는점·세로화각·기울기) → (앞, 오른, 위, 초점px). scene3d.Cam.update 와 같은 식(기울기 = 화면 돌림 도)."""
    f = _nrm(_sub(c["보는점"], c["자리"]))
    upr = list(UP) if abs(_dot(f, UP)) < 0.985 else [0.0, 1.0, 0.0]
    r = _nrm(_cross(f, upr)); u = _cross(r, f)
    a = math.radians(float(c.get("기울기") or 0.0))
    if a:
        r, u = [r[i] * math.cos(a) + u[i] * math.sin(a) for i in range(3)], [-r[i] * math.sin(a) + u[i] * math.cos(a) for i in range(3)]
    W, H = (c.get("화면") or [W0, H0])[:2]
    fp = (H / 2) / math.tan(math.radians(float(c["세로화각"])) / 2)
    return f, r, u, fp, W, H

def cam_of(path_or_dict):
    """배경카메라.json 또는 검수.json(「카메라」 칸) → 카메라 사전(화면 포함)."""
    d = path_or_dict
    if isinstance(d, str):
        with open(d, encoding="utf-8") as fh: d = json.load(fh)
    c = dict(d.get("카메라") or d)
    c.setdefault("화면", d.get("화면") or [W0, H0])
    return c if ("자리" in c and "보는점" in c and "세로화각" in c) else None

def warp_map(cam_src, cam_dst, step=1):
    """컷(cam_dst) 화면 칸마다 판(cam_src) 화면의 어느 자리를 읽을지 → (x 표, y 표, 덮는 비율). 넘파이."""
    import numpy as np
    fs, rs, us, fps, Ws, Hs = cam_basis(cam_src); fd, rd, ud, fpd, Wd, Hd = cam_basis(cam_dst)
    yy, xx = np.mgrid[0:Hd:step, 0:Wd:step].astype(np.float64)
    x = (xx + 0.5 - Wd / 2) / fpd; y = -(yy + 0.5 - Hd / 2) / fpd
    D = np.asarray(fd)[None, None] + x[..., None] * np.asarray(rd)[None, None] + y[..., None] * np.asarray(ud)[None, None]
    z = D @ np.asarray(fs)
    with np.errstate(divide="ignore", invalid="ignore"):
        sx = Ws / 2 + fps * (D @ np.asarray(rs)) / z - 0.5
        sy = Hs / 2 - fps * (D @ np.asarray(us)) / z - 0.5
    ok = (z > 1e-6) & (sx >= -0.5) & (sx <= Ws - 0.5) & (sy >= -0.5) & (sy <= Hs - 0.5)
    return sx, sy, float(ok.mean())

def warp_plate(src_png, cam_src, cam_dst, out_png):
    """공유 판을 이 컷 카메라로 비틀어 저장(쌍선형). → 덮는 비율. 판 밖 자리는 가장 가까운 가장자리 색."""
    import numpy as np
    from PIL import Image
    cs, cd = cam_of(cam_src), cam_of(cam_dst)
    im = np.asarray(Image.open(src_png).convert("RGB")).astype(np.float32)
    Hs, Ws = im.shape[:2]
    cs = dict(cs, 화면=[Ws, Hs])
    sx, sy, cover = warp_map(cs, cd)
    sx = np.clip(np.nan_to_num(sx, nan=0.0), 0, Ws - 1.001); sy = np.clip(np.nan_to_num(sy, nan=0.0), 0, Hs - 1.001)
    x0 = np.floor(sx).astype(int); y0 = np.floor(sy).astype(int); ax = (sx - x0)[..., None]; ay = (sy - y0)[..., None]
    out = (im[y0, x0] * (1 - ax) * (1 - ay) + im[y0, x0 + 1] * ax * (1 - ay) + im[y0 + 1, x0] * (1 - ax) * ay + im[y0 + 1, x0 + 1] * ax * ay)
    os.makedirs(os.path.dirname(out_png) or ".", exist_ok=True)
    Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8)).save(out_png)
    return cover


# ───────────────────────── 공유 규칙 ─────────────────────────
def place_of(item):
    """화그림 항목 → 장소 이름(배치 파일 s01L_<장소>.json 의 <장소>)."""
    p = ((item.get("입체") or {}).get("배치파일") or "")
    m = re.search(r"_([^_/\\]+)\.json$", p)
    return m.group(1) if m else None

def times_from_bg(bg_order):
    """배경 주문(s01L_배경주문.json) → {컷: (장소, 시간대, 판 주문 항목)}. 주문 id 「s01L-배경-<장소>-<시간>-<컷>」."""
    out = {}
    for o in (bg_order or {}).get("주문") or []:
        parts = o.get("id", "").split("-")
        if len(parts) < 5: continue
        for k in o.get("컷") or []: out[k] = (parts[2], parts[3], o)
    return out

def share_groups(cams, keyf, pos=SHARE_POS, cover=SHARE_COVER):
    """cams: {컷: 카메라}, keyf(컷) → 같은 장소·시간 열쇠. → [{"판": 원판 컷, "컷": [...], "덮음": {컷: 비율}, "자리차": {컷: m}}]
    묶음마다 화각이 가장 넓은 컷이 원판. 넓은 화각부터 차례로 원판 후보로 삼아 붙임(탐욕)."""
    order = sorted(cams, key=lambda k: (keyf(k), -float(cams[k]["세로화각"]), k))
    groups = []
    for k in order:
        placed = False
        for g in groups:
            if keyf(g["판"]) != keyf(k): continue
            d = math.dist(cams[g["판"]]["자리"], cams[k]["자리"])
            if d > pos: continue
            try: _, _, cv = warp_map(cams[g["판"]], cams[k], step=8)
            except Exception: continue
            if cv < cover: continue
            g["컷"].append(k); g["덮음"][k] = round(cv, 4); g["자리차"][k] = round(d, 3); placed = True; break
        if not placed: groups.append({"판": k, "컷": [k], "덮음": {k: 1.0}, "자리차": {k: 0.0}})
    return groups


# ───────────────────────── 장소 재질 문장 ─────────────────────────
# 배치 파일 「공통.재질」(한국어) → 영어 지시문. 2026-11-30 배치 7곳 값 그대로 옮김. 새 장소는 여기에 한 줄 더하거나 「재질」에 「영어」 칸을 적는다.
MAT_EN = {
    "꽃무늬 벽지(위쪽 체리색 상부장)": "faded floral wallpaper with cherry-colored wall cabinets along the top",
    "누런 비닐 장판": "a yellowish-brown glossy vinyl floor sheet",
    "꽃무늬 벽지, 체리색 몰딩": "floral wallpaper with cherry-colored wooden molding",
    "누런 비닐 장판(네모 무늬 없음)": "a plain yellowish-brown vinyl floor sheet without any tile pattern",
    "단색 판(오프닝 양식, 사선·큰 원은 지시문)": "a plain flat-color backdrop panel",
    "벽보다 한 톤 어두운 단색 바닥 면 + 둥근 받침대": "a flat floor one tone darker than the backdrop, with a round low platform",
    "크림색 미장 상가 벽(옆 건물은 붉은 벽돌)": "cream plastered shop walls, the next building in red-brown brick",
    "회청색 아스팔트 길 + 연회색 네모 보도블록 인도": "a blue-gray asphalt road and a light gray square paving-block sidewalk",
    "금 가고 얼룩진 콘크리트 미장 벽, 철제 파이프 난간": "plastered apartment walls with a few simple drawn cracks and stain shapes, steel pipe railings",
    "회색 아스팔트 주차장 + 건물 앞 회백색 보도블록": "a gray asphalt parking lot and an off-white paving-block sidewalk in front of the building",
    "누런 꽃무늬 벽지, 체리색 신발장": "yellowish floral wallpaper and a cherry-colored shoe cabinet",
    "회색 시멘트 바닥 + 한 단 높은 타일 마루 턱": "a gray cement entrance floor with a one-step raised tiled floor edge",
}
COL_EN = {"빛바랜 크림·연녹": "faded cream and pale green", "황갈색": "yellowish brown", "따뜻한 베이지": "warm beige", "연한 황갈색": "light yellowish brown",
          "연한 민트": "light mint", "탁한 민트": "dull mint", "연한 크림": "light cream", "크림·붉은 갈색": "cream and red-brown",
          "회청색": "blue-gray", "크림·살구색": "cream and apricot", "중간 회색": "medium gray", "누런 크림": "yellowish cream", "회색·연갈색": "gray and light brown"}
# 장소 이름 → 저장소 art/배경/<파일>.md (설정표). 재질 칸을 못 찾을 때 이름만이라도 맞추려고.
PLACE_MD = {"식탁": "식탁", "거실": "거실", "방": "방_책상", "현관": "새집_현관", "무대": "무대", "부동산앞": "부동산앞_길", "아파트앞": "낡은아파트_앞"}

def _luma(rgb): return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]

def _en(part, kind):
    if not part: return None
    if part.get("영어"): return str(part["영어"]).strip().rstrip(".")
    m = MAT_EN.get((part.get("재질") or "").strip())
    c = COL_EN.get((part.get("색") or "").strip())
    if m: return (re.sub(r"^(a|an) ", "", m) + f", painted {c}") if c else m
    return (f"a {c} {kind}" if c else None)

def material_from_md(md_text):
    """설정표 md 에서 「- 벽:」「- 바닥:」 줄(있으면) → {"벽": {"재질": …}, "바닥": {…}}. 없으면 None."""
    out = {}
    for line in (md_text or "").splitlines():
        m = re.match(r"\s*-\s*(벽|바닥)\s*(재질)?\s*[:：]\s*(.+)$", line)
        if m: out[m.group(1)] = {"재질": m.group(3).strip()}
    return out or None

def _said(text, part):
    """지시어에 이미 그 재질의 중심 낱말(벽지·장판·아스팔트 …)이 있나. 있으면 재질 문장에서 같은 말을 되풀이하지 않는다."""
    t = (text or "").lower(); m = (part or {}).get("재질") or ""
    keys = [en for ko, en in MAT_KEY if ko in m]
    return bool(keys) and all(k in t for k in keys)
MAT_KEY = (("벽지", "wallpaper"), ("장판", "vinyl floor"), ("아스팔트", "asphalt"), ("보도블록", "paving"), ("미장", "wall"), ("벽돌", "brick"), ("시멘트", "cement"))

def material_say(mat, prompt=None):
    """{"벽": {재질, 색, 색값}, "바닥": {…}} → 영어 지시문(없으면 ""). 벽과 바닥 밝기 차가 작으면 「바닥을 한 톤 다르게」를 더한다.
    2026-12-01 고침(식탁 배경판이 22시 판보다 못해진 원인 중 하나): 긴 재질 문장(약 60 낱말, 「painted faded cream and pale green」)을 지시어 끝에 덧붙여
    이미 있던 「yellowed floral wallpaper」를 칠한 단색 벽으로 끌고 감 → 지시어(prompt)에 이미 있는 재질은 되풀이하지 않고, 「painted」 없이 짧게."""
    if not mat: return ""
    w, f = _en(mat.get("벽"), "wall"), _en(mat.get("바닥"), "floor")
    if not (w or f): return ""
    if prompt is not None:
        if _said(prompt, mat.get("벽")): w = None
        if _said(prompt, mat.get("바닥")): f = None
    w = w.replace(", painted ", ", ") if w else w; f = f.replace(", painted ", ", ") if f else f
    s = " Walls and floor must be clearly different:" if (w or f) else ""
    if w: s += f" the walls are {w}"
    if f: s += ("," if w else "") + f" the floor is {f}"
    s += (", with a" if s else " A") + " clear drawn line where the floor meets the walls or the building."
    cw, cf = (mat.get("벽") or {}).get("색값"), (mat.get("바닥") or {}).get("색값")
    if cw and cf:
        d = _luma(cf) - _luma(cw)
        if abs(d) < 40: s += f" Paint the floor a clearly {'lighter' if d >= 0 else 'darker'} tone than the walls."
    return s


# ───────────────────────── 하늘·창밖·빈 자리(2026-12-01 대표 「외부 환경 — 건물 외부, 날씨나 다른 아파트로 채워야」) ─────────────────────────
# 바깥 배경판에 흰 빈 자리가 생기지 않게: 배경 주문 id 의 시간대(s01L-배경-<장소>-<시간대>-<컷>)와 주문 「날씨」로 하늘 문장을 붙이고,
# 깊이 그림의 하늘(맞은 것 없음 = 0) 자리는 하늘·구름·먼 단지로 채우게 한다. 실내 컷은 창 안쪽을 시간대에 맞는 바깥으로.
SKY = {"오후": "warm late-afternoon sky in pale blue fading to cream near the horizon, a few flat hard-edged clouds",
       "낮": "clear pale blue daytime sky with a few flat white clouds",
       "아침": "fresh pale morning sky, light blue with a few thin flat clouds",
       "동트기전": "pre-dawn sky in deep blue-lavender, brighter pale lavender near the horizon, a few faint stars",
       "새벽": "dawn sky in navy blue turning pale blue near the horizon",
       "새벽3시": "dark navy night sky with a few small stars",
       "밤": "deep navy blue night sky with a few small stars",
       "일출": "sunrise sky, pale orange and pink near the horizon fading to light blue above, flat clouds lit from below",
       "저녁": "evening sky, orange and pink near the horizon fading to dusky blue"}
WEATHER = {"맑음": "", "흐림": "overcast sky covered with flat gray-blue clouds", "비": "rainy gray sky, thin diagonal rain lines", "눈": "pale gray snowy sky, a few snowflakes"}
OUTDOOR_FILL = ("Fill the whole frame with the outdoor neighborhood: {sky} above the rooftops, "
                "the neighboring apartment blocks at the sides and more apartment blocks far away, utility poles with electric wires, "
                "a few trees and a small flower bed, a parked car and a bicycle, the sidewalk and asphalt on the ground.")
WINDOW_FILL = "Through the window the outside is visible: {sky} and the wall of the opposite apartment block with a few small windows."
TIME_ALIAS = {"동트기 전": "동트기전", "새벽 3시": "새벽3시", "해뜰녘": "일출", "해 질 녘": "저녁"}
BLANK_MAX = 0.08     # 배경판에서 흰색에 가까운 칸이 이어진 면적이 화면의 8% 이상이면 「빈 하늘·빈 자리」

def time_of(o):
    """배경 주문 항목 → 시간대(주문 「시간대」 → id 넷째 칸)."""
    t = o.get("시간대")
    if not t:
        parts = (o.get("id") or "").split("-")
        t = parts[3] if len(parts) >= 5 else None
    return TIME_ALIAS.get(t, t)

def sky_say(o, outdoor, prompt=""):
    """하늘·창밖 문장(영어). outdoor: 배경카메라.json 「야외」. 실내는 지시어에 창(window)이 있을 때만. 무대처럼 시간대가 하늘이 아니면 ""."""
    t = time_of(o); sky = SKY.get(t)
    w = WEATHER.get(o.get("날씨") or "맑음", "")
    if w and sky: sky = w + ", " + sky.split(",")[0].replace("sky", "light")
    elif w: sky = w
    if not sky: return ""
    if outdoor: return " " + OUTDOOR_FILL.format(sky=sky)
    if "window" in (prompt or "").lower(): return " " + WINDOW_FILL.format(sky=sky)
    return ""

def blank_ratio(img, block=24, white=236, flat=14, fill=0.92):
    """흰색에 가까운 빈 자리 면적(화면 대비). block 칸마다 「가장 어두운 채널 ≥ white · 채널 차 ≤ flat」 화소가 fill 이상이면 빈 칸,
    빈 칸 중 서로 이어진 가장 큰 덩어리의 면적을 돌려준다(띄엄띄엄 흰 창틀·구름 조각은 안 셈). img: 경로 또는 넘파이 배열."""
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(img).convert("RGB")).astype(int) if isinstance(img, str) else np.asarray(img).astype(int)
    H, W = a.shape[:2]; nb_y, nb_x = H // block, W // block
    if not nb_y or not nb_x: return 0.0
    m = (a.min(-1) >= white) & ((a.max(-1) - a.min(-1)) <= flat)
    g = m[:nb_y * block, :nb_x * block].reshape(nb_y, block, nb_x, block).mean((1, 3)) >= fill
    best, seen = 0, np.zeros_like(g)
    for y0, x0 in zip(*np.nonzero(g)):
        if seen[y0, x0]: continue
        st, n = [(y0, x0)], 0; seen[y0, x0] = True
        while st:
            y, x = st.pop(); n += 1
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < nb_y and 0 <= xx < nb_x and g[yy, xx] and not seen[yy, xx]: seen[yy, xx] = True; st.append((yy, xx))
        best = max(best, n)
    return best / float(nb_y * nb_x)

# 장소별 붙박이 가구 문장(2026-12-01 식탁 배경판: 깊이의 식탁 상자가 바닥까지 막힌 상자라 타일 붙은 수납장처럼 그려짐 → 식탁보가 덮어 내려온 식탁으로 읽히게).
# 붙박이 가구(식탁·의자)는 배경판에 남기고, 인물 앞에 오는 부분은 3D 앞가림이 처리한다. 손에 든 것·탁자 위 작은 물건만 인물과 함께 그린다.
PLACE_FURN = {"식탁": "The dining table is a square wooden table covered with a pale vinyl tablecloth that hangs down over its edges, with simple wooden chairs that have low backs; "
                      "its top is at waist height and its edge is clearly drawn."}
# 그림 모델(SDXL)은 「not …」을 못 알아듣고 그 낱말을 오히려 그리므로, 빼고 싶은 것은 지시어가 아니라 빼는 말로(아래 PLACE_NEG, 바깥 빈 자리는 painter 가 빼는 말에 「blank white sky」).
PLACE_NEG = {"식탁": "tiled counter, tiles on the table, kitchen island"}   # 「cabinet」은 상부장(지시어)과 부딪혀 뺌
# 2026-12-01 0020 재시험: 식탁 판이 휑함(깊이·윤곽에 식탁 상자 하나뿐 — 배치 파일에 부엌 살림 뼈대를 더함) · 아파트앞 땅이 한 가지 황토색 평면.
PLACE_FURN.update({
    "식탁": PLACE_FURN["식탁"] + " Behind it a real lived-in kitchen: a white refrigerator in the corner, a long sink counter under the window with a stainless sink, "
                                 "a dish rack with bowls, a small gas stove, rice cooker and kettle, cherry-colored upper cabinets on both sides of the window.",
    "아파트앞": "The ground is clearly divided: a light gray square paving-block sidewalk with a low curb along the building, low brick flower beds with small shrubs, "
               "and gray asphalt with faded white parking lines in the foreground."})

# 소품 영어 이름(3D 가구 「종류」 → 그림 지시문). 「노트북화면」은 본체와 한 물건이라 따로 말하지 않음.
PROP_EN = {"노트북본체": "an open laptop", "노트북화면": None, "형광펜": "a highlighter pen", "줄자": "a small tape measure", "휴대폰": "a black smartphone with a dark screen",
           "통장": "a bankbook", "서류": "a few papers", "컵": "a mug", "리모컨": "a TV remote", "열쇠": "a key", "볼펜": "a ballpoint pen", "도면": "a floor plan sheet"}

def props_en(names):
    out = []
    for n in names or []:
        e = PROP_EN.get(n, n if re.match(r"^[ -~]+$", str(n)) else None)
        if e and e not in out: out.append(e)
    if not out: return ""
    return out[0] if len(out) == 1 else ", ".join(out[:-1]) + " and " + out[-1]

# ───────────────────────── 장소 색표 · 시간대 색 기울임(2026-12-01 0230) ─────────────────────────
# 원인(0110 식탁 판: 올리브 벽·보라 냉장고 / 뼈대만 판: 자주 벽·파란 찬장): 깊이·윤곽 조건은 모양만 정하고 색은 정하지 않아 그림 모델이 씨앗마다 색을 고름.
# → ① 3D 가 장소 색표로 칠한 「배경색」 그림을 밑그림으로(painter 「색밑그림」, 잡음 제거 세기 1 미만) ② 같은 색을 글로도 ③ 시간대 빛은 그린 뒤 색 보정으로 한 번만.
PLACE_COLORS = {
    "식탁": "Colors of this kitchen: faded cream wallpaper with a pale green floral pattern, a white refrigerator, cherry-brown wooden cabinets and counter fronts, "
            "a light beige counter top, a light brown wooden dining table under a pale cream vinyl tablecloth, a yellowish-brown vinyl floor; no purple, no magenta, no saturated blue furniture.",
    "부동산앞": "Colors of this street: a cream plastered shop front with a teal-green blank signboard, red-brown brick buildings beside it, gray utility poles, "
              "a light gray square paving-block sidewalk, a medium gray asphalt road with white edge lines, a yellow center line and a white zebra crosswalk, "
              "parked cars at the curb, cream and pale apricot buildings with rows of windows behind, a green roadside tree; no neon, no purple, no dark navy road.",
    "아파트앞": "Colors of this place: cream and pale apricot concrete walls with brown stains, gray steel railings, brown wooden doors, a light gray sidewalk, medium gray asphalt, "
              "small green shrubs, parked cars on white parking lines, neighboring apartment blocks with rows of windows and balconies; no neon, no saturated teal."}
# 2026-12-01 0300 대원경 「낮인데 푸르고 어둡다」: 시간대 색 기울임은 낮에 없음(TIME_GRADE 「낮」 = None, 그대로가 맞음)을 확인 — 원인은 색 밑그림(회청색 길 한 장·회색 건물)과
# 문장 「blue-gray asphalt」. 길·건물 색은 scene3d_bg 거리 꾸밈이 고치고, 바깥 낮 컷에는 햇빛 문장을 더한다.
DAY_SAY = {"낮": "Bright neutral midday sunlight, sunlit warm facades, light gray road, no blue color cast, not dark.",
           "오후": "Warm afternoon sunlight on the facades, light gray road, no blue color cast, not dark."}
COLOR_INIT = 0.9   # 색 밑그림 잡음 제거 세기(1 = 밑그림 무시). 낮을수록 색 배치를 더 붙잡고 붓 맛은 줄어듦
# 2026-12-01 0330 판정: 0.9 판이 서랍 선 등 세부가 가장 좋고(0.8 본 판보다 질감·선이 살아 있음), 0.45 는 민무늬 → 기본 0.9(밑그림 힘 절반).
# 2026-12-01 0330: 0230 식탁 판 「색 밑그림 켬 = 색 안정·민무늬 / 끔 = 꽃무늬·질감 살아 있음」. 주문의 「세기」는 잡음 제거 값이라 낮추면 3D 민무늬 색판을 더 붙잡는다
# (0.45 로 낮추면 더 민무늬). 밑그림 힘을 절반으로 = 잡음 제거 0.9(밑그림이 남기는 몫 0.2 → 0.1). 비교판 「-색밑그림중간」이 이 값.
COLOR_INIT_MID = 0.9
# 시간대 색 기울임(그린 뒤 한 번, 배경판과 합성한 인물 층에 같은 값).
#   채도: 회색 쪽으로 당김(1 = 그대로) · 곱: 채널별 밝기 · 섞음: (색, 비율) · 창빛: (창 둘레 곱, 세기) — 창 마스크를 넓게 번진 빛 지도로 바꿔 창 쪽만 덜 어둡게.
# 2026-12-01 0330 원인(0230 식탁 「동트기 전」인데 대낮처럼 밝은 초록 벽): 0230 값은 「지시어 빛 낱말과 겹쳐 두 번 어두워지지 않게」 일부러 약하게(곱 0.84~1.0, 섞음 12%) —
#   밝기 약 10% 내림·채도 그대로·방 전체 고르게라 눈으로는 안 걸린 것과 같았음. 동트기 전 = 밝기 약 40% 내림 + 채도 절반 + 푸른 쪽, 창 쪽만 밝게.
TIME_GRADE = {
    "동트기전": {"채도": 0.55, "곱": (0.64, 0.68, 0.84), "섞음": ((40, 48, 96), 0.12), "창빛": ((0.90, 0.90, 1.00), 0.85)},
    "새벽": {"채도": 0.65, "곱": (0.70, 0.74, 0.88), "섞음": ((56, 66, 110), 0.12), "창빛": ((0.94, 0.94, 1.02), 0.75)},
    "새벽3시": {"채도": 0.6, "곱": (0.52, 0.56, 0.74), "섞음": ((24, 30, 66), 0.18), "창빛": None},
    # 2026-12-01 본편 1차 k01c 방(밤): 0.52~0.74 곱 + 남색 18% 는 인물 층에도 같이 걸려 얼굴이 안 보일 만큼 어두움 → 불 켠 실내 밤(밝기 약 25% 내림 + 푸른 쪽)
    "밤": {"채도": 0.75, "곱": (0.74, 0.77, 0.90), "섞음": ((30, 36, 72), 0.10), "창빛": None},
    "아침": {"채도": 1.0, "곱": (1.0, 1.0, 1.02), "섞음": None, "창빛": None},
    "낮": None,
    "오후": {"채도": 1.0, "곱": (1.04, 1.0, 0.93), "섞음": ((255, 226, 180), 0.05), "창빛": None},
    "저녁": {"채도": 0.9, "곱": (1.0, 0.88, 0.80), "섞음": ((240, 150, 110), 0.10), "창빛": ((1.04, 0.95, 0.86), 0.6)},
    "일출": {"채도": 0.85, "곱": (0.92, 0.86, 0.84), "섞음": ((255, 190, 150), 0.08), "창빛": ((1.04, 0.98, 0.94), 0.7)},
}
GLOW_REACH = 0.45   # 창빛이 번지는 거리(화면 긴 변 대비)

def window_glow(mask, reach=GLOW_REACH):
    """창 마스크(bool H×W) → 창빛 지도(0~1, 창 안 1, 멀어질수록 0). 작게 줄여 넓게 흐린 뒤 키움(빠름)."""
    import numpy as np
    from PIL import Image, ImageFilter
    m = np.asarray(mask, bool)
    if not m.any(): return None
    H, W = m.shape; k = 8
    sm = Image.fromarray((m * 255).astype(np.uint8)).resize((max(1, W // k), max(1, H // k)), Image.BILINEAR)
    g = np.asarray(sm.filter(ImageFilter.GaussianBlur(max(1.0, reach * max(W, H) / k / 2.5)))).astype(np.float32)
    g = g / max(1.0, float(g.max()))
    g = np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)).astype(np.float32) / 255.0
    g = np.maximum(g, m.astype(np.float32))
    return np.clip(g, 0, 1) ** 0.8

def grade_arr(a, t, glow=None):
    """RGB 배열(float, 0~255) 에 시간대 색 기울임 → 같은 꼴 배열. 인물 층(qwen_edit 합성)도 이것으로 배경판과 같은 빛을 받는다."""
    import numpy as np
    g = TIME_GRADE.get(TIME_ALIAS.get(t, t))
    if not g: return a
    a = np.asarray(a, np.float32)
    if g.get("채도", 1.0) != 1.0:
        L = (a * np.array((0.299, 0.587, 0.114), np.float32)).sum(-1, keepdims=True); a = L + (a - L) * float(g["채도"])
    m0 = np.array(g["곱"], np.float32)
    if g.get("창빛") and glow is not None:
        m1, k = np.array(g["창빛"][0], np.float32), float(g["창빛"][1]); w = (np.asarray(glow, np.float32) * k)[..., None]
        a = a * (m0 * (1 - w) + m1 * w)
    else: a = a * m0
    if g.get("섞음"): c, k = g["섞음"]; a = a * (1 - k) + np.array(c, np.float32) * k
    return np.clip(a, 0, 255)

def grade(img, t, glow=None):
    """배경판 그림(경로 또는 PIL)에 시간대 색 기울임 → PIL(없으면 그대로). glow: window_glow 결과(실내 창빛)."""
    import numpy as np
    from PIL import Image
    im = Image.open(img).convert("RGB") if isinstance(img, str) else img.convert("RGB")
    if not TIME_GRADE.get(TIME_ALIAS.get(t, t)): return im
    if glow is not None and glow.shape != (im.size[1], im.size[0]):
        glow = np.asarray(Image.fromarray((glow * 255).astype(np.uint8)).resize(im.size, Image.BILINEAR)).astype(np.float32) / 255.0
    return Image.fromarray((grade_arr(np.asarray(im).astype(np.float32), t, glow) + 0.5).astype(np.uint8))

# ───────────────────────── 본편 3차 배경판 고침(2026-12-01) ─────────────────────────
# ① 공개 학습 파일 「공개:셀채색」(허가대장 13번 「확인 필요」)은 배경판 주문의 기본에서 뺌 — 본편 1차 k04a 끈 판이 켠 판과 거의 같음(끈 것이 기본).
#    주문에 「학습파일」을 [] 로 적어 painter 의 규격서 기본값(기본학습파일_사물)도 타지 않게 한다.
# ② 살림 뼈대(scene3d_bg 「살림」): 3D 에 넣은 살림을 글로도(배경카메라.json 「살림」.지시어 — 3D 에 실제로 들어간 것만 말하도록 장소 문장).
#    옛 「참고토큰」(빈 방 시절 판)은 빈 방으로 끌어당기므로 살림 장소에서는 뺌.
# ③ 간판(배경카메라.json 「붙일면」): 그림 모델에는 빈 간판만 — 지시어 「글자 없는 빈 판」 + 빼는 말에 글자 낱말. 글자는 painter 마무리가 인쇄물 조판 그림을 원근 맞춰 붙임.
BG_LORA_OFF = ("공개:셀채색",)
BLANK_SIGN = "Every signboard and plaque is a plain blank panel in flat color with nothing written on it."
TEXT_NEG = "text, letters, words, writing, hangul, kanji, chinese characters, numbers, logo, signage text, gibberish text"

def lora_off(v):
    """주문 「학습파일」에서 허가 확인 전 공개 파일을 뺀 목록(없으면 [] = 끔)."""
    if not isinstance(v, list): return []
    return [it for it in v if (it if isinstance(it, str) else (it or [None])[0]) not in BG_LORA_OFF]

def plate_fix(o, cam=None):
    """배경판 주문 한 건 + 3D 배경카메라(json 사전) → 고친 주문(원래 것은 그대로). build 와 본편 3차 도구가 같이 씀."""
    o = dict(o); cam = cam or {}
    o.setdefault("걸음", 걸음표.세트배경)   # 2026-12-02 정9: 배경판도 세트·배경 걸음(20) — painter 는 인물이 든 주문에는 안 씀
    o["학습파일"] = lora_off(o.get("학습파일"))
    if not o["학습파일"]:
        o["_허가"] = "학습 파일 없음 — 공개:셀채색(허가대장 13번 확인 필요)은 배경판 기본에서 뺌(2026-12-01)"
        o.pop("_시험", None); o.pop("_시험_까닭", None)
    say = o.get("지시어_추가") or ""
    home = cam.get("살림") or {}
    if home.get("넣음"):
        if home.get("지시어") and home["지시어"] not in say: say = (say.rstrip() + " " + home["지시어"]).strip()
        if o.get("참고토큰"): o["_참고토큰뺌"] = o.pop("참고토큰").get("그림") if isinstance(o.get("참고토큰"), dict) else True
    signs = [x for x in cam.get("붙일면") or [] if (x.get("화소") or 0) >= 40]
    if signs or cam.get("야외"):
        if BLANK_SIGN not in say: say = (say.rstrip() + " " + BLANK_SIGN).strip()
        ng = o.get("빼는말_통째")
        if ng and "gibberish text" not in ng: o["빼는말_통째"] = ng.rstrip(", ") + ", " + TEXT_NEG
    if signs: o["인쇄물붙이기"] = {"언어": o.get("인쇄물붙이기", {}).get("언어", "ko") if isinstance(o.get("인쇄물붙이기"), dict) else "ko",
                               "면": [x["인쇄물"] for x in signs]}
    if TIME_ALIAS.get(o.get("시간대"), o.get("시간대")) == "밤" and not cam.get("야외"):   # 밤 실내: 지시어 어둠 낱말 + 색 기울임이 겹쳐 얼굴이 안 보이던 것(본편 1차 k01c)
        for a, b in NIGHT_SOFT: say = re.sub(a, b, say)
    o["지시어_추가"] = say
    return o

NIGHT_SOFT = [(r"\bdark room at night\b", "a room at night with soft lamp light"), (r"\brest of the room dim blue-gray\b", "the rest of the room in soft cool blue-gray light, still clearly visible"),
              (r"\bdim\b", "soft"), (r"\bdark\b(?! brown| navy| gray| green| wood)", "quiet")]

def cam_say(pitch):
    """배경카메라 숙임각(도, +면 올려봄) → 배경 지시어의 카메라 높이 낱말. 2026-12-01 k04a: 카메라를 낮춰 올려보게 바꿨는데 지시어에 「eye level」이 남으면 어긋남."""
    if pitch is None: return None
    p = float(pitch)
    if p >= 15: return "low angle from near the ground looking up, the building towers into the sky with strong upward perspective"
    if p >= 7: return "slightly low angle looking up a little, mild upward perspective, the top of the frame opens to the sky"   # 2026-12-01 0230: 0110 의 19도는 건물이 심하게 기욺 → 온건한 올려보기
    if p <= -15: return "high angle looking down"
    return None

# ───────────────────────── 본편 주문 틀 ─────────────────────────
PERSONLESS = ("없음", "", None)
GLASSES_OLD = re.compile(r"\bsquare horn-rimmed glasses\b|\bsquare glasses\b|\bhorn-rimmed glasses\b", re.I)

def _rel(*p): return "/".join(x.strip("/") for x in p if x)

# 2026-12-01 0330 의상 대장 5절 「안팎」(장면별의상표_s01L.json): 컷마다 바깥·현관(신발 신은 채)·실내. 인물 설정 파일(대표 승인본)의 실내화 꼬리표는 그대로 두고
# 주문 「안팎」으로 신발 문장을 덮어쓴다(qwen_edit.ep_life_place 가 「생활장소」보다 먼저 읽음). 표가 없으면 건너뜀.
OUTFIT_TABLE = os.path.join(HERE, "..", "..", "art", "의상", "장면별의상표_s01L.json")
def outfit_sides(path=OUTFIT_TABLE):
    """장면별 의상표 → {컷: 안팎}. 「해당 없음」 장면은 뺌.
    2026-12-01 고침: 13장면처럼 한 칸에 컷별로 다른 값(「k13a 바깥 풍경, k13c·k13e 실내」)이면 쉼표로 나눠 그 컷이 적힌 조각의 값만 씀
    (옛 판은 글 전체를 세 컷에 같이 넣어 qwen_edit 가 「k13a …」로 시작하는 글을 못 읽고 건너뜀)."""
    try:
        with open(path, encoding="utf-8") as f: T = json.load(f)
    except Exception: return {}
    out = {}
    for sc in T.get("장면") or []:
        v = str(sc.get("안팎") or "")
        if not v or v.startswith("해당"): continue
        segs = [x.strip() for x in re.split(r"[,，;]", v) if x.strip()]
        for k in sc.get("컷") or []:
            hit = [sg for sg in segs if re.search(r"(?<![0-9a-z])" + re.escape(k) + r"(?![0-9a-z])", sg)]
            vv = re.sub(r"^\s*(k\d+[a-z]*\s*[·・/]?\s*)+", "", hit[0]).strip() if hit else v
            if vv and not vv.startswith("해당"): out[k] = vv
    return out

def build(hwa, bg_order, cams, place_dir, rn="s01L본편", plate_rn=None, seed0=40001, mode="흰바탕", mats=None, sides=None, geo="입체/s01L"):
    """→ (배경판 주문, 화그림 주문, 공유표). place_dir: {컷: 장소 폴더 이름}(대표 컴퓨터 입체\\s01L\\<폴더>\\).
    mats: {장소: 재질}(배치 파일 「공통.재질」) — 판 주문 「재질」로 넣음(3D 배경카메라.json 에 재질이 없을 때 painter 가 씀).
    geo: 대표 컴퓨터 입체 폴더(art_train 기준) — 본편 「입체/s01L」, 시점판 「입체/s01L_시점」."""
    plate_rn = plate_rn or rn + "_배경판"
    tmap = times_from_bg(bg_order)
    items = [g for g in hwa.get("그림") or [] if g.get("입체") and not g.get("카드")]
    keyf = lambda k: (place_dir.get(k), (tmap.get(k) or (None, "기본"))[1])
    use = {k: c for k, c in cams.items() if any(g["id"] == k for g in items)}
    groups = share_groups(use, keyf)
    by_cut = {k: g for g in groups for k in g["컷"]}
    plates, figs, scenery, miss = [], [], [], []
    for g in groups:
        k = g["판"]; pl, tm = keyf(k); src = (tmap.get(k) or (None, None, {}))[2] or {}
        base = f"{geo}/{pl}/{k}"
        o = {kk: v for kk, v in src.items() if kk not in ("id", "컷", "깊이", "윤곽", "밑그림", "후보수", "기준판")}
        o.update({"종류": "배경", "단계": o.get("단계", "완성"), "id": f"s01L-배경-{pl}-{tm}-{k}", "인물": [], "크기": [W0, H0],
                  "컷": list(g["컷"]), "깊이": {"그림": base + "_배경깊이.png", "세기": 0.7, "끝": 0.75},
                  "윤곽": {"그림": base + "_배경윤곽.png", "세기": 0.35, "끝": 0.5},
                  "배경카메라": base + "_배경카메라.json", "바닥마스크": base + "_바닥마스크.png", "벽바닥경계": base + "_벽바닥경계.png", "장소": pl})
        if (mats or {}).get(pl) and not o.get("재질"): o["재질"] = mats[pl]
        o.setdefault("시간대", tm)
        cm = cams.get(k) or {}
        if "소품" in cm:   # 3D 배경카메라(2026-12-01~): 손에 든 소품만 배경에서 빠짐, 가구에 놓인 소품은 배경판이 그림
            o["배경에서_뺀_상자"] = list(cm.get("소품") or [])
            rest = props_en(cm.get("배경에둔소품"))
            if rest and rest not in (o.get("지시어_추가") or ""): o["지시어_추가"] = ((o.get("지시어_추가") or "").rstrip() + f" Small things lying in place: {rest}.").strip()
        pc = PLACE_COLORS.get(pl)
        if pc and pc not in (o.get("지시어_추가") or ""): o["지시어_추가"] = ((o.get("지시어_추가") or "").rstrip() + " " + pc).strip()
        if "소품" in cm or cm.get("야외") is not None:   # 새 3D 출력(배경색 그림 있음)
            o["색밑그림"] = {"그림": base + "_배경색.png", "세기": COLOR_INIT}
        ds = DAY_SAY.get(TIME_ALIAS.get(tm, tm)) if cm.get("야외") else None
        if ds and ds not in (o.get("지시어_추가") or ""): o["지시어_추가"] = ((o.get("지시어_추가") or "").rstrip() + " " + ds).strip()
        cs = cam_say(cm.get("숙임각"))
        if cs and o.get("지시어_추가"): o["지시어_추가"] = re.sub(r"\beye level\b", cs, o["지시어_추가"]) if re.search(r"\beye level\b", o["지시어_추가"]) else o["지시어_추가"].rstrip() + f" Camera: {cs}."
        fs = PLACE_FURN.get(pl)
        if fs and fs not in (o.get("지시어_추가") or ""): o["지시어_추가"] = ((o.get("지시어_추가") or "").rstrip() + " " + fs).strip()
        ng = PLACE_NEG.get(pl)
        if ng and o.get("빼는말_통째") and ng not in o["빼는말_통째"]: o["빼는말_통째"] = o["빼는말_통째"].rstrip(", ") + ", " + ng
        if not src: miss.append(k)
        plates.append(plate_fix(o, cm))
    for g in items:
        k = g["id"]; pl = place_dir.get(k)
        if k not in use: miss.append(k); continue
        grp = by_cut[k]; pk = grp["판"]; ppl, ptm = keyf(pk)
        plate = f"결과/{plate_rn}/완성/s01L-배경-{ppl}-{ptm}-{pk}.png"
        base = f"{geo}/{pl}/{k}"
        props = bool(((tmap.get(k) or (None, None, {}))[2] or {}).get("배경에서_뺀_상자"))   # 이 장소 판에서 뺀 소품 상자가 있으면 소품 컷
        if g.get("인물") in PERSONLESS and not g.get("함께") and not props:
            sc = {"id": k, "배경판": plate, "배경카메라": base + "_배경카메라.json"}
            if pk != k: sc["배경판공유"] = {"원판카메라": f"{geo}/{place_dir.get(pk)}/{pk}_배경카메라.json", "덮음": grp["덮음"].get(k)}
            scenery.append(sc); continue
        it = {kk: g[kk] for kk in ("id", "인물", "함께", "지시문", "구도", "입벌림변형", "비고", "장면", "입체", "소품상자") if kk in g}
        if it.get("지시문"): it["지시문"] = GLASSES_OLD.sub("round glasses", it["지시문"])   # 2026-11-30 23:23 대표 정정: 새신랑 안경은 둥근 테(옛 화그림의 사각 뿔테 문장을 주문에 남기지 않음)
        if g.get("인물") in PERSONLESS: it.update({"인물": "소품", "소품상자": g.get("소품상자") or True})   # 사람 없는 소품 컷: 노랑 상자만 소품으로 그려 오림
        cm = cams.get(k) or {}
        if "소품" in cm and g.get("인물") not in PERSONLESS:   # 사람 컷: 인형층에 실제로 들어간(손에 든) 소품만 문장으로 — 식탁 위 물건은 배경판
            hp = props_en(cm.get("소품"))
            if hp: it["소품상자"] = hp; it["소품상자색"] = "gray" if cm.get("소품색") == "회색" else "yellow"
            else: it.pop("소품상자", None)
        if cm.get("야외"): it["생활장소"] = "집밖"   # 2026-12-01 k04a 바깥 실내화: 흰 바탕 단계가 장소 낱말을 지워도 신발 규칙이 바깥을 알게
        _sd = outfit_sides() if sides is None else sides; sd = _sd.get(k) or _sd.get(re.sub(r"_시점.*$", "", k))   # 시점판(k03a_시점)도 원래 컷의 안팎
        if sd: it["안팎"] = sd
        it.update({"씨앗": int(g.get("씨앗") or seed0), "배경판": plate, "배경판방식": mode, "배치캔버스": True,
                   "인형층": base + "_인형층.png", "인형마스크": base + "_인형마스크.png", "인형전체마스크": base + "_인형전체마스크.png",
                   "앞가림": base + "_앞가림.png", "바닥마스크": base + "_바닥마스크.png", "배경카메라": base + "_배경카메라.json",
                   "배치검수": base + "_검수.json"})
        if pk != k:
            it["배경판공유"] = {"원판카메라": f"{geo}/{place_dir.get(pk)}/{pk}_배경카메라.json", "덮음": grp["덮음"].get(k), "자리차m": grp["자리차"].get(k)}
        figs.append(it)
    plate_order = {"회차": plate_rn, "설명": "배경판(컷마다, 공유 묶음은 한 장). 재질 문장·벽바닥 경계는 painter 가 배경카메라.json 을 읽어 붙임.", "주문": plates}
    fig_order = {"화": rn, "화면": [W0, H0], "기준만": False, "기준다시": [], "변형끔": True, "따름재시도": 1, "읽기크기": 0, "인물축소": 512, "걸음": 4, "장수": 2,
                 "설명": "「다」 방식 확정판: 흰 바탕에 인물만 → 오려 배경판 위에 합성(발 닿는 점 맞춤·바닥 위 그림자·앞가림). 풍경 컷은 「풍경」 목록(배경판이 곧 열쇠 그림).",
                 "풍경": scenery, "그림": figs}
    table = {"컷수": len(items), "판수": len(plates), "공유묶음": [g for g in groups if len(g["컷"]) > 1], "인물합성": len(figs), "풍경": len(scenery),
             "규칙": f"같은 장소·시간대 · 카메라 자리 {SHARE_POS}m 안 · 비튼 판이 컷 화면 {int(SHARE_COVER * 100)}% 이상 덮음", "배경주문없음": sorted(set(miss))}
    return plate_order, fig_order, table

def load_mats(lay_dir):
    """배치 폴더(s01L_<장소>.json) → {장소: 공통.재질}."""
    out = {}
    for p in sorted(glob.glob(os.path.join(lay_dir or "", "s01L_*.json"))):
        try:
            with open(p, encoding="utf-8") as f: d = json.load(f)
        except Exception: continue
        m = ((d.get("공통") or {}) if isinstance(d, dict) else {}).get("재질")
        if m: out[os.path.basename(p)[5:-5]] = {k: v for k, v in m.items() if not k.startswith("_")}
    return out

def load_cams(root):
    """scene3d 결과 폴더(장소별 하위 폴더) → ({컷: 카메라}, {컷: 장소 폴더}). 배경카메라.json 이 있으면 그것, 없으면 검수.json 「카메라」."""
    cams, place = {}, {}
    for p in sorted(glob.glob(os.path.join(root, "*", "*_검수.json"))):
        k = os.path.basename(p)[:-len("_검수.json")]; bc = p[:-len("_검수.json")] + "_배경카메라.json"
        c = cam_of(bc) if os.path.exists(bc) else cam_of(p)
        if c: cams[k] = c; place[k] = os.path.basename(os.path.dirname(p))
    return cams, place


# ───────────────────────── 자체 검사 ─────────────────────────
def self_test():
    import numpy as np, tempfile
    from PIL import Image
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    c = {"자리": [2.0, 0.5, 1.4], "보는점": [2.0, 3.0, 1.2], "세로화각": 40.0, "기울기": 0.0, "화면": [W0, H0]}
    sx, sy, cv = warp_map(c, c, step=4)
    must(cv > 0.999 and abs(float(sx[10, 10]) - (4 * 10)) < 0.01 and abs(float(sy[10, 10]) - 40) < 0.01, "같은 카메라는 제자리(덮음 1)")
    narrow = dict(c, 세로화각=30.0)
    _, _, cv2 = warp_map(c, narrow, step=8); _, _, cv3 = warp_map(narrow, c, step=8)
    must(cv2 > 0.999 and cv3 < 0.8, f"넓은 판 → 좁은 컷은 다 덮고({cv2:.3f}) 반대는 못 덮음({cv3:.3f})")
    # 기울기 부호: scene3d.Cam 과 같게 — 기울기 +a 면 수평선이 화면에서 오른쪽 아래로(그림 좌표 각 +a)
    f, r, u, fp, W, H = cam_basis(dict(c, 보는점=[2.0, 3.0, 1.4], 기울기=10.0))
    def proj(p):
        d = _sub(p, c["자리"]); z = _dot(d, f); return (W / 2 + fp * _dot(d, r) / z, H / 2 - fp * _dot(d, u) / z)
    a, b = proj([1.0, 30.0, 1.4]), proj([3.0, 30.0, 1.4])
    must(b[1] > a[1], "기울기 +면 수평선이 오른쪽으로 내려감(그림 좌표)")
    # 비틀기: 판 화소가 컷 화면의 맞는 자리로
    d = tempfile.mkdtemp(prefix="bgo_")
    yy, xx = np.mgrid[0:H0, 0:W0]; im = np.stack([xx % 256, yy % 256, (xx // 256) * 40], -1).astype(np.uint8)
    Image.fromarray(im).save(os.path.join(d, "판.png"))
    cv4 = warp_plate(os.path.join(d, "판.png"), c, narrow, os.path.join(d, "비튼.png"))
    w = np.asarray(Image.open(os.path.join(d, "비튼.png"))).astype(int)
    k = math.tan(math.radians(20)) / math.tan(math.radians(15))   # 가운데에서 x 픽셀이 판에서는 1/k 배
    x_src = W0 / 2 + (100 + 0.5 - W0 / 2) / k - 0.5
    must(cv4 > 0.999 and w.shape == (H0, W0, 3) and abs(w[H0 // 2, 100, 0] - (int(round(x_src)) % 256)) <= 2, f"좁은 화각 컷으로 비틀기(가운데 줄 x 100 → 판 {x_src:.1f})")
    # 공유 묶음
    cams = {"a": c, "b": dict(narrow, 자리=[2.1, 0.5, 1.4]), "c": dict(c, 자리=[3.5, 0.5, 1.4]), "d": dict(narrow), "e": dict(c, 자리=[0.5, 3.5, 1.4])}
    keys = {"a": ("식탁", "밤"), "b": ("식탁", "밤"), "c": ("식탁", "밤"), "d": ("식탁", "새벽"), "e": ("식탁", "밤")}
    gs = share_groups(cams, lambda k: keys[k])
    gm = {k: g["판"] for g in gs for k in g["컷"]}
    must(gm["b"] == "a" and gm["c"] == "c" and gm["d"] == "d" and len(gs) == 4, f"공유: 자리 0.1m·좁은 화각은 넓은 판을 같이 씀, 자리 1.5m·다른 시간대는 따로 — {gs}")
    # 재질 문장
    mat = {"벽": {"재질": "금 가고 얼룩진 콘크리트 미장 벽, 철제 파이프 난간", "색": "크림·살구색", "색값": [222, 196, 164]},
           "바닥": {"재질": "회색 아스팔트 주차장 + 건물 앞 회백색 보도블록", "색": "중간 회색", "색값": [128, 130, 134]}}
    s = material_say(mat)
    must("walls are" in s and "asphalt" in s and "clear drawn line" in s and not re.search(r"[가-힣]", s), f"재질 문장(영어만): {s[:160]}")
    s2 = material_say({"벽": {"재질": "?", "색": "따뜻한 베이지", "색값": [226, 208, 178]}, "바닥": {"재질": "?", "색": "연한 황갈색", "색값": [206, 170, 110]}})
    must("warm beige wall" in s2 and "darker tone than the walls" in s2, f"모르는 재질은 색 이름으로, 밝기 차가 작으면 한 톤 다르게: {s2[:200]}")
    k12 = {"벽": {"재질": "꽃무늬 벽지(위쪽 체리색 상부장)", "색": "빛바랜 크림·연녹", "색값": [204, 210, 180]}, "바닥": {"재질": "누런 비닐 장판", "색": "황갈색", "색값": [196, 158, 98]}}
    s3 = material_say(k12, "yellowed floral wallpaper, aluminum sash window, yellowish vinyl floor")
    must("wallpaper" not in s3 and "vinyl" not in s3 and "painted" not in s3 and "clear drawn line" in s3, f"지시어에 이미 있는 재질은 되풀이하지 않고 「painted」 없이(식탁 판 되돌림): {s3}")
    must("painted" not in material_say(k12), "재질 문장에 「painted」 없음")
    must("late-afternoon sky" in sky_say({"id": "s01L-배경-아파트앞-오후-k04a"}, True) and "neighboring apartment blocks" in sky_say({"id": "s01L-배경-아파트앞-오후-k04a"}, True) and " not " not in sky_say({"id": "s01L-배경-아파트앞-오후-k04a"}, True),
         "바깥 판: 시간대(오후) 하늘 + 옆 동·먼 단지·전봇대로 채우기")
    must("pre-dawn" in sky_say({"id": "s01L-배경-식탁-동트기전-k12e"}, False, "aluminum sash window") and sky_say({"id": "s01L-배경-식탁-동트기전-k12e"}, False, "a wall") == ""
         and sky_say({"id": "s01L-배경-무대-무대-k02e"}, True) == "", "실내: 창이 있으면 창밖 하늘·맞은편 동, 창이 없거나 무대면 없음")
    must("overcast" in sky_say({"id": "s01L-배경-아파트앞-오후-k04a", "날씨": "흐림"}, True), "주문 「날씨」 흐림")
    bi = np.full((240, 320, 3), 120, np.uint8); bi[:96, :] = 250
    must(abs(blank_ratio(bi) - 0.4) < 0.05 and blank_ratio(np.full((240, 320, 3), 120, np.uint8)) == 0.0, f"빈 자리: 위 40% 흰 띠 → {blank_ratio(bi):.2f}")
    sp = bi.copy()
    for x in range(24, 320, 72): sp[:96, x:x + 24] = 90   # 흰 띠가 칸 너비 기둥으로 끊기면 이어진 덩어리만 셈
    must(blank_ratio(sp) < 0.4, "빈 자리: 이어진 덩어리만")
    must(material_from_md("- 벽: 꽃무늬 벽지\n- 바닥 재질: 장판") == {"벽": {"재질": "꽃무늬 벽지"}, "바닥": {"재질": "장판"}} and material_from_md("- 장면: x") is None, "설정표 md 의 벽·바닥 줄")
    # 주문 틀
    hwa = {"그림": [{"id": "a", "인물": "sae", "지시문": "the man with square horn-rimmed glasses", "입체": {"배치파일": "배치/s01L_식탁.json", "장": "a"}},
                   {"id": "b", "인물": "sin", "함께": ["sae"], "지시문": "y", "입체": {"배치파일": "배치/s01L_식탁.json", "장": "b"}},
                   {"id": "c", "인물": "없음", "지시문": "z", "입체": {"배치파일": "배치/s01L_식탁.json", "장": "c"}},
                   {"id": "e", "인물": "없음", "지시문": "a laptop", "입체": {"배치파일": "배치/s01L_식탁.json", "장": "e"}},
                   {"id": "d", "인물": "sae", "지시문": "w", "입체": {"배치파일": "배치/s01L_식탁.json", "장": "d"}},
                   {"id": "k02f", "인물": "없음", "카드": True, "지시문": "card"}]}
    bgo = {"주문": [{"id": "s01L-배경-식탁-밤-a", "컷": ["a", "b"], "지시어_추가": "kitchen", "씨앗": 1}, {"id": "s01L-배경-식탁-밤-c", "컷": ["c"]},
                   {"id": "s01L-배경-식탁-새벽-d", "컷": ["d"]},
                   {"id": "s01L-배경-식탁-밤-e", "컷": ["e"], "배경에서_뺀_상자": ["노트북본체"]}]}
    po, fo, tb = build(hwa, bgo, cams, {k: "식탁" for k in cams}, rn="시험", mats={"식탁": {"벽": {"재질": "꽃무늬 벽지"}, "바닥": {"재질": "누런 비닐 장판"}}})
    F = {x["id"]: x for x in fo["그림"]}
    must(tb["컷수"] == 5 and tb["판수"] == 4 and tb["풍경"] == 1 and tb["인물합성"] == 4, f"컷 5 → 판 4(a·b 공유), 풍경 1, 합성 4 — {tb}")
    must(F["a"]["지시문"] == "the man with round glasses", "옛 지시문의 사각 뿔테 → 둥근 테")
    must(F["e"]["인물"] == "소품" and F["e"]["소품상자"] is True and fo["풍경"][0]["id"] == "c", "사람 없는 컷: 뺀 소품 상자가 있으면 소품 합성, 없으면 풍경")
    must(F["b"]["배경판"].endswith("s01L-배경-식탁-밤-a.png") and F["b"]["배경판공유"]["원판카메라"].endswith("a_배경카메라.json") and "배경판공유" not in F["a"], "공유 컷은 원판 배경판 + 원판 카메라")
    must(all(x["배경판방식"] == "흰바탕" and x["바닥마스크"].endswith("_바닥마스크.png") and x["배경카메라"].endswith("_배경카메라.json") for x in fo["그림"]), "인물 합성 항목: 다 방식·바닥마스크·배경카메라 경로")
    P = {x["id"]: x for x in po["주문"]}
    must(P["s01L-배경-식탁-밤-a"]["컷"] == ["a", "b"] and P["s01L-배경-식탁-밤-a"]["지시어_추가"].startswith("kitchen") and P["s01L-배경-식탁-밤-a"]["배경카메라"].endswith("a_배경카메라.json"), "판 주문: 공유 컷 목록 · 원 배경 주문 글 이어받음 · 배경카메라 경로")
    must(all(x["재질"]["바닥"]["재질"] == "누런 비닐 장판" for x in po["주문"]), "판 주문 「재질」: 배치 파일 공통 재질(3D 배경카메라에 없을 때 대비)")
    must(all(x.get("시간대") in ("밤", "새벽") for x in po["주문"]) and all("tablecloth" in (x.get("지시어_추가") or "") for x in po["주문"]), "판 주문: 시간대 칸 · 식탁 장소 가구 문장")
    # 2026-12-01: 손에 든 소품만 인물과 · 놓인 소품은 배경판 문장 · 바깥 컷 생활장소 · 올려보는 카메라 낱말
    cams2 = {"a": dict(c, 소품=["휴대폰"], 배경에둔소품=["노트북본체", "노트북화면", "줄자"], 숙임각=-1.7), "o": dict(c, 자리=[9.0, 9.0, 0.3], 소품=[], 배경에둔소품=[], 야외=True, 숙임각=19.4)}
    hwa2 = {"그림": [{"id": "a", "인물": "sin", "함께": ["sae"], "지시문": "x", "소품상자": "a thin laptop open on the table, a highlighter pen, a small tape measure and a phone", "입체": {"배치파일": "배치/s01L_식탁.json", "장": "a"}},
                    {"id": "o", "인물": "sae", "함께": ["sin"], "지시문": "y", "소품상자": "a bag", "입체": {"배치파일": "배치/s01L_아파트앞.json", "장": "o"}}]}
    bgo2 = {"주문": [{"id": "s01L-배경-식탁-밤-a", "컷": ["a"], "지시어_추가": "kitchen, eye level, night", "배경에서_뺀_상자": ["노트북본체", "휴대폰"]},
                    {"id": "s01L-배경-아파트앞-오후-o", "컷": ["o"], "지시어_추가": "old apartment, eye level, afternoon"}]}
    po2, fo2, _t2 = build(hwa2, bgo2, cams2, {"a": "식탁", "o": "아파트앞"}, rn="시험2")
    F2 = {x["id"]: x for x in fo2["그림"]}; P2 = {x["컷"][0]: x for x in po2["주문"]}
    must(F2["a"]["소품상자"] == "a black smartphone with a dark screen" and "생활장소" not in F2["a"] and "소품상자" not in F2["o"] and F2["o"]["생활장소"] == "집밖",
         f"인물 컷 소품 문장 = 손에 든 것만, 바깥 컷 생활장소 — {F2['a'].get('소품상자')} / {F2['o'].get('생활장소')}")
    must(P2["a"]["배경에서_뺀_상자"] == ["휴대폰"] and "Small things lying in place: an open laptop and a small tape measure." in P2["a"]["지시어_추가"] and "eye level" in P2["a"]["지시어_추가"],
         f"배경판: 놓인 소품은 판이 그림 · 뺀 상자는 든 것만 — {P2['a']['지시어_추가'][-120:]}")
    must("eye level" not in P2["o"]["지시어_추가"] and "looking up" in P2["o"]["지시어_추가"] and "parking lines" in P2["o"]["지시어_추가"],
         "바깥 판: 올려보는 카메라 낱말(숙임 +19도) · 땅 나눔(보도·화단·주차선)")
    must("refrigerator" in P2["a"]["지시어_추가"] and "sink" in P2["a"]["지시어_추가"], "식탁 판: 부엌 살림 문장")
    must("no purple" in P2["a"]["지시어_추가"] and P2["a"]["색밑그림"]["그림"].endswith("a_배경색.png") and 0 < P2["a"]["색밑그림"]["세기"] < 1, "식탁 판: 장소 색표 문장 + 색 밑그림(3D 배경색)")
    _p4, fo4, _t4 = build(hwa2, bgo2, cams2, {"a": "식탁", "o": "아파트앞"}, rn="시험4", sides={"a": "실내", "o": "현관(신발 신은 채)"})
    F4 = {x["id"]: x for x in fo4["그림"]}
    must(F4["a"].get("안팎") == "실내" and F4["o"].get("안팎", "").startswith("현관"), f"의상표 안팎을 주문에(인물 설정은 그대로) {F4['a'].get('안팎')} / {F4['o'].get('안팎')}")
    import tempfile as _tf
    tp = os.path.join(_tf.mkdtemp(), "표.json")
    json.dump({"장면": [{"컷": ["k13a", "k13c", "k13e"], "안팎": "k13a 바깥 풍경, k13c·k13e 실내"}, {"컷": ["k02c"], "안팎": "해당 없음"}, {"컷": ["k05a"], "안팎": "현관(신발 신은 채)"}]},
              open(tp, "w", encoding="utf-8"), ensure_ascii=False)
    os_ = outfit_sides(tp)
    must(os_ == {"k13a": "바깥 풍경", "k13c": "실내", "k13e": "실내", "k05a": "현관(신발 신은 채)"}, f"의상표 한 칸에 컷별 값이 섞이면 컷마다 나눔 {os_}")
    sd0 = outfit_sides(); must(sd0.get("k04a") == "바깥" and sd0.get("k05c", "").startswith("현관") and sd0.get("k12e") == "실내" or not os.path.exists(OUTFIT_TABLE), f"장면별 의상표 읽기 k04a·k05c·k12e {[sd0.get(k) for k in ('k04a', 'k05c', 'k12e')]}")
    cams3 = dict(cams2, a=dict(cams2["a"], 소품색="회색")); _p3, fo3, _t3 = build(hwa2, bgo2, cams3, {"a": "식탁", "o": "아파트앞"}, rn="시험3")
    must({x["id"]: x for x in fo3["그림"]}["a"]["소품상자색"] == "gray" and "black smartphone" in {x["id"]: x for x in fo3["그림"]}["a"]["소품상자"], "사람이 든 소품: 회색 상자 + 색은 글로")
    gi = np.full((4, 4, 3), 200, np.uint8); ga = np.asarray(grade(Image.fromarray(gi), "동트기 전")).astype(int)[0, 0]
    must(ga[2] > ga[0] and ga.mean() < 200 and np.array_equal(np.asarray(grade(Image.fromarray(gi), "낮")), gi), f"시간대 색 기울임: 동트기 전은 푸르스름하게 어둡게 {ga}, 낮은 그대로")
    wall = np.zeros((60, 80, 3), np.uint8); wall[:] = (111, 151, 116)   # 0230 식탁 판의 초록 벽
    wm = np.zeros((60, 80), bool); wm[5:25, 30:60] = True; gl = window_glow(wm)
    gw = np.asarray(grade(Image.fromarray(wall), "동트기전", gl)).astype(int)
    sat = lambda c: int(c.max() - c.min())
    must(gw[55, 2].mean() < 0.72 * wall[0, 0].mean() and gw[55, 2][2] >= gw[55, 2][1] >= gw[55, 2][0] and sat(gw[55, 2]) < sat(wall[0, 0]),
         f"동트기 전: 창에서 먼 벽은 밝기 0.72 배 밑·초록이 빠지고 푸른 쪽 {gw[55, 2]}")
    must(gw[27, 45].mean() > gw[55, 2].mean() + 12 and gl[15, 45] == 1.0 and gl[55, 2] < 0.3, f"동트기 전: 창 바로 아래 벽이 먼 벽보다 밝음 {gw[27, 45]} > {gw[55, 2]}")
    # 2026-12-01 본편 3차: 학습 파일 끔 기본 · 살림 문장·참고토큰 뺌 · 빈 간판 + 글자 빼는 말 · 밤 색 기울임 완화
    o0 = {"id": "s01L-배경-방-밤-k01c", "학습파일": [["공개:셀채색", 0.85]], "_시험": True, "지시어_추가": "a small room", "빼는말_통째": "text, people", "참고토큰": {"그림": "결과/옛/판.png"}}
    f1 = plate_fix(o0, {"살림": {"넣음": ["이삿짐상자"], "지시어": "Moving-in details: boxes."}})
    must(f1["학습파일"] == [] and "_시험" not in f1 and "Moving-in details" in f1["지시어_추가"] and "참고토큰" not in f1 and o0.get("참고토큰"), f"배경판: 셀채색 끔·살림 문장·옛 참고토큰 뺌(원래 주문 그대로) {f1.get('_허가')}")
    f2 = plate_fix(dict(o0, 학습파일=[["우리:배경", 0.6], ["공개:셀채색", 0.85]]), {"붙일면": [{"인쇄물": "간판_부동산", "화소": 900}], "야외": True})
    must(f2["학습파일"] == [["우리:배경", 0.6]] and BLANK_SIGN in f2["지시어_추가"] and "gibberish text" in f2["빼는말_통째"] and f2["인쇄물붙이기"]["면"] == ["간판_부동산"] and f2.get("참고토큰"),
         "간판 컷: 빈 간판 문장 + 글자 빼는 말 + 붙일 인쇄물, 살림 없으면 참고토큰 그대로, 다른 학습 파일은 둠")
    f3 = plate_fix(dict(o0, 시간대="밤", 지시어_추가="dark room at night, rest of the room dim blue-gray, thick dark brown outlines"), {})
    must("dark room" not in f3["지시어_추가"] and "dim" not in f3["지시어_추가"] and "dark brown outlines" in f3["지시어_추가"], f"밤 실내: 어둠 낱말을 누그러뜨림(색 기울임과 겹치지 않게) {f3['지시어_추가']}")
    gn = np.asarray(grade(Image.fromarray(np.full((4, 4, 3), 200, np.uint8)), "밤")).astype(int)[0, 0]
    must(gn.mean() > 140 and gn[2] > gn[0], f"밤(불 켠 실내): 얼굴이 보일 밝기(200 → {gn}) · 푸른 쪽")
    print("자체 검사", "통과" if ok else "실패")
    return ok


def _arg(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default

def main(argv):
    cmd = argv[0] if argv else "자체검사"
    if cmd == "자체검사": return 0 if self_test() else 1
    root = _arg(argv, "--입체"); bgp = _arg(argv, "--배경주문")
    bg = json.load(open(bgp, encoding="utf-8")) if bgp and os.path.exists(bgp) else {}
    cams, place = load_cams(root)
    if cmd == "공유":
        tmap = times_from_bg(bg); gs = share_groups(cams, lambda k: (place.get(k), (tmap.get(k) or (None, "기본"))[1]))
        print(f"컷 {len(cams)} → 배경판 {len(gs)}"); [print("  공유", g) for g in gs if len(g["컷"]) > 1]; return 0
    if cmd == "주문":
        hwa = json.load(open(_arg(argv, "--화그림"), encoding="utf-8")); rn = _arg(argv, "--회차", "s01L본편")
        po, fo, tb = build(hwa, bg, cams, place, rn=rn, mats=load_mats(_arg(argv, "--배치")))
        out = _arg(argv, "--출력", ".")
        os.makedirs(out, exist_ok=True)
        for name, data in ((po["회차"] + ".json", po), (rn + "_화그림.json", fo), (rn + "_공유표.json", tb)):
            with open(os.path.join(out, name), "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=1)
        print(json.dumps({k: v for k, v in tb.items() if k != "공유묶음"}, ensure_ascii=False)); [print("  공유", g["판"], g["컷"]) for g in tb["공유묶음"]]
        return 0
    print(__doc__); return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
