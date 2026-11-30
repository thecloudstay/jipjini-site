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

def material_say(mat):
    """{"벽": {재질, 색, 색값}, "바닥": {…}} → 영어 지시문(없으면 ""). 벽과 바닥 밝기 차가 작으면 「바닥을 한 톤 다르게」를 더한다."""
    if not mat: return ""
    w, f = _en(mat.get("벽"), "wall"), _en(mat.get("바닥"), "floor")
    if not (w or f): return ""
    s = " Walls and floor must be clearly different:"
    if w: s += f" the walls are {w}"
    if f: s += ("," if w else "") + f" the floor is {f}"
    s += ", with a clear drawn line where the floor meets the walls or the building."
    cw, cf = (mat.get("벽") or {}).get("색값"), (mat.get("바닥") or {}).get("색값")
    if cw and cf:
        d = _luma(cf) - _luma(cw)
        if abs(d) < 40: s += f" Paint the floor a clearly {'lighter' if d >= 0 else 'darker'} tone than the walls."
    return s


# ───────────────────────── 본편 주문 틀 ─────────────────────────
PERSONLESS = ("없음", "", None)

def _rel(*p): return "/".join(x.strip("/") for x in p if x)

def build(hwa, bg_order, cams, place_dir, rn="s01L본편", plate_rn=None, seed0=40001, mode="흰바탕", mats=None):
    """→ (배경판 주문, 화그림 주문, 공유표). place_dir: {컷: 장소 폴더 이름}(대표 컴퓨터 입체\\s01L\\<폴더>\\).
    mats: {장소: 재질}(배치 파일 「공통.재질」) — 판 주문 「재질」로 넣음(3D 배경카메라.json 에 재질이 없을 때 painter 가 씀)."""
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
        base = f"입체/s01L/{pl}/{k}"
        o = {kk: v for kk, v in src.items() if kk not in ("id", "컷", "깊이", "윤곽", "밑그림", "후보수", "기준판")}
        o.update({"종류": "배경", "단계": o.get("단계", "완성"), "id": f"s01L-배경-{pl}-{tm}-{k}", "인물": [], "크기": [W0, H0],
                  "컷": list(g["컷"]), "깊이": {"그림": base + "_배경깊이.png", "세기": 0.7, "끝": 0.75},
                  "윤곽": {"그림": base + "_배경윤곽.png", "세기": 0.35, "끝": 0.5},
                  "배경카메라": base + "_배경카메라.json", "바닥마스크": base + "_바닥마스크.png", "벽바닥경계": base + "_벽바닥경계.png", "장소": pl})
        if (mats or {}).get(pl) and not o.get("재질"): o["재질"] = mats[pl]
        if not src: miss.append(k)
        plates.append(o)
    for g in items:
        k = g["id"]; pl = place_dir.get(k)
        if k not in use: miss.append(k); continue
        grp = by_cut[k]; pk = grp["판"]; ppl, ptm = keyf(pk)
        plate = f"결과/{plate_rn}/완성/s01L-배경-{ppl}-{ptm}-{pk}.png"
        base = f"입체/s01L/{pl}/{k}"
        props = bool(((tmap.get(k) or (None, None, {}))[2] or {}).get("배경에서_뺀_상자"))   # 이 장소 판에서 뺀 소품 상자가 있으면 소품 컷
        if g.get("인물") in PERSONLESS and not g.get("함께") and not props:
            sc = {"id": k, "배경판": plate, "배경카메라": base + "_배경카메라.json"}
            if pk != k: sc["배경판공유"] = {"원판카메라": f"입체/s01L/{place_dir.get(pk)}/{pk}_배경카메라.json", "덮음": grp["덮음"].get(k)}
            scenery.append(sc); continue
        it = {kk: g[kk] for kk in ("id", "인물", "함께", "지시문", "구도", "입벌림변형", "비고", "장면", "입체", "소품상자") if kk in g}
        if g.get("인물") in PERSONLESS: it.update({"인물": "소품", "소품상자": g.get("소품상자") or True})   # 사람 없는 소품 컷: 노랑 상자만 소품으로 그려 오림
        it.update({"씨앗": int(g.get("씨앗") or seed0), "배경판": plate, "배경판방식": mode, "배치캔버스": True,
                   "인형층": base + "_인형층.png", "인형마스크": base + "_인형마스크.png", "인형전체마스크": base + "_인형전체마스크.png",
                   "앞가림": base + "_앞가림.png", "바닥마스크": base + "_바닥마스크.png", "배경카메라": base + "_배경카메라.json",
                   "배치검수": base + "_검수.json"})
        if pk != k:
            it["배경판공유"] = {"원판카메라": f"입체/s01L/{place_dir.get(pk)}/{pk}_배경카메라.json", "덮음": grp["덮음"].get(k), "자리차m": grp["자리차"].get(k)}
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
    must(material_from_md("- 벽: 꽃무늬 벽지\n- 바닥 재질: 장판") == {"벽": {"재질": "꽃무늬 벽지"}, "바닥": {"재질": "장판"}} and material_from_md("- 장면: x") is None, "설정표 md 의 벽·바닥 줄")
    # 주문 틀
    hwa = {"그림": [{"id": "a", "인물": "sae", "지시문": "x", "입체": {"배치파일": "배치/s01L_식탁.json", "장": "a"}},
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
    must(F["e"]["인물"] == "소품" and F["e"]["소품상자"] is True and fo["풍경"][0]["id"] == "c", "사람 없는 컷: 뺀 소품 상자가 있으면 소품 합성, 없으면 풍경")
    must(F["b"]["배경판"].endswith("s01L-배경-식탁-밤-a.png") and F["b"]["배경판공유"]["원판카메라"].endswith("a_배경카메라.json") and "배경판공유" not in F["a"], "공유 컷은 원판 배경판 + 원판 카메라")
    must(all(x["배경판방식"] == "흰바탕" and x["바닥마스크"].endswith("_바닥마스크.png") and x["배경카메라"].endswith("_배경카메라.json") for x in fo["그림"]), "인물 합성 항목: 다 방식·바닥마스크·배경카메라 경로")
    P = {x["id"]: x for x in po["주문"]}
    must(P["s01L-배경-식탁-밤-a"]["컷"] == ["a", "b"] and P["s01L-배경-식탁-밤-a"]["지시어_추가"] == "kitchen" and P["s01L-배경-식탁-밤-a"]["배경카메라"].endswith("a_배경카메라.json"), "판 주문: 공유 컷 목록 · 원 배경 주문 글 이어받음 · 배경카메라 경로")
    must(all(x["재질"]["바닥"]["재질"] == "누런 비닐 장판" for x in po["주문"]), "판 주문 「재질」: 배치 파일 공통 재질(3D 배경카메라에 없을 때 대비)")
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
