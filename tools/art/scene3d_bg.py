# -*- coding: utf-8 -*-
r"""입체 배치의 배경 전용 출력·인형 층 — 배경판 2단계 방식(art/배경/_s01L_연결설계.md 4항 S1·S2·S3·S4·S6·S7).

scene3d.py 와 같은 카메라(인물 포함해 한 번 푼 카메라)로 다음을 더 뽑는다. scene3d.py 본문은 건드리지 않고 그 함수(build·render)를 빌려 씀
(2026-11-30: 3D 감독이 scene3d.py 를 고치는 중이라 같은 파일을 두 사람이 동시에 고치지 않으려고 따로 둠).

장마다 내놓는 것(<id> = 장 id)
  <id>_배경깊이.png      인물·인형·소품 없는 깊이(1/거리, 가까울수록 밝음, 맞은 것 없음·하늘 = 0). 정규화는 배경만으로
  <id>_배경윤곽.png      배경 면 경계(벽·바닥·천장·문·창·가구 면)만. 검은 바탕 + 흰 선(그림 프로그램 윤곽 조건 입력 형식). 바닥 격자·인물 없음
  <id>_인형층.png        투명 바탕 위에 보이는 인형(가구에 가려진 부분은 이미 빠짐) + 소품 상자(노랑)
  <id>_인형마스크.png    인형층의 보이는 부분(흰색 = 인형·소품)
  <id>_인형전체마스크.png 가림을 무시한 인물 실루엣
  <id>_앞가림.png        실루엣 중 가구가 앞에 있는 부분(흰색)
  <id>_배경카메라.json   카메라 자리·보는점·화각·기울기·화면 크기
  + scene3d 기본 출력(<id>_배치.png · _깊이.png · _뼈대.png · _검수.json)도 같은 폴더에 함께

야외(S4): 배치 파일 「방」에 "야외": true 이거나 실행 때 --야외 를 주면 벽 4장과 천장을 그리지 않는다 — 길 바닥(지평선까지)과 건물·가로등 상자만, 하늘 = 0.
소품(S3): 가구 항목에 "소품": true 이거나 실행 때 --소품 이름,이름 으로 준 종류는 배경에서 빼고 인형층에 노란 상자로 넣는다.

  python scene3d_bg.py <배치 목록.json> <출력 폴더> [--장 k12e,k04a] [--야외] [--소품 노트북본체,휴대폰]
  python scene3d_bg.py --자체검사
창 없이 뒤에서 도는 작업 줄(art_jobs)이 부르는 것을 전제로 하며, 같은 출력 폴더에 두 번 동시에 돌지 않게 잠금을 건다. 기록: <출력 폴더>\배경출력_기록.txt
"""
import json, math, os, sys, time
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scene3d as S

PROP_COL = (240, 210, 40)      # 소품 상자 색(인물 인형 색표에 없는 노랑) — 큐원 지시문 「flat yellow boxes」와 같게
OUT_FAR = 600.0                # 야외: 바닥을 이 거리(미터)까지 넓혀 지평선까지 이어지게
_LOG = None

def log(*a):
    s = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(x) for x in a)
    print(s, flush=True)
    if _LOG:
        try:
            with open(_LOG, "a", encoding="utf-8") as f: f.write(s + "\n")
        except Exception: pass

class Lock(S.Lock):
    def __init__(self, folder): super().__init__(folder); self.p = os.path.join(folder, ".scene3d_bg.lock")

def is_prop(fu, names=()):
    return bool(fu.get("소품")) or fu.get("종류") in names or fu.get("이름") in names

def _edges(ID, thick=2):
    """다른 덩어리끼리 맞닿는 곳 = 선. 검은 바탕 흰 선(uint8)."""
    H, W = ID.shape; e = np.zeros((H, W), bool)
    e[:, 1:] |= ID[:, 1:] != ID[:, :-1]; e[1:, :] |= ID[1:, :] != ID[:-1, :]
    for _ in range(max(0, thick - 1)):
        e2 = e.copy(); e2[:, 1:] |= e[:, :-1]; e2[1:, :] |= e[:-1, :]; e = e2
    return np.where(e, 255, 0).astype(np.uint8)

def _depth(Zinv_valid, inv):
    """1/거리 → 0~255(배경만으로 정규화, 맞은 것 없음 = 0)."""
    v = inv[Zinv_valid]
    if v.size == 0: return np.zeros(inv.shape, np.uint8)
    lo, hi = np.percentile(v, 1), v.max()
    d = 20 + 235 * np.clip((inv - lo) / (hi - lo + 1e-9), 0, 1)
    return np.where(Zinv_valid, d, 0).astype(np.uint8)

def bg_render(scene, cam, outdoor=False, prop_names=()):
    """인물·소품 없이 배경만 굽기 → (깊이 uint8, 윤곽 uint8, ID). 카메라는 그대로(S7)."""
    furn = [fu for fu in (scene.get("가구") or []) if not is_prop(fu, prop_names)]
    if not outdoor:
        sc = dict(scene, 가구=furn)
        _out, _dep, _v, _h, ID = S.render(sc, cam, [])
        cam_used = cam
    else:   # 방을 아주 크게 넓혀(벽·천장을 수백 미터 밖으로) 굽고, 벽·천장 픽셀은 하늘로 지움
        off = np.array([OUT_FAR, OUT_FAR, 0.0])
        room = dict(scene["방"], 가로=scene["방"]["가로"] + 2 * OUT_FAR, 세로=scene["방"]["세로"] + 2 * OUT_FAR, 높이=OUT_FAR * 2)
        f2 = [dict(fu, 자리=[fu["자리"][0] + OUT_FAR, fu["자리"][1] + OUT_FAR] + list(fu["자리"][2:])) for fu in furn]
        sc = dict(scene, 방=room, 가구=f2, 문=[], 창=[])
        cam_used = S.Cam(cam.C + off, cam.L + off, cam.vfov, cam.roll, cam.upref)
        _out, _dep, _v, _h, ID = S.render(sc, cam_used, [])
        ID = ID.copy(); ID[(ID >= 1) & (ID <= 5)] = -1   # 천장·벽 4장 = 하늘
    # 깊이: 같은 카메라의 광선으로 다시 재서(render 는 Z 를 돌려주지 않음) 배경만으로 정규화
    Z = _zbuf(sc, cam_used)
    valid = (ID >= 0) & np.isfinite(Z)
    inv = np.where(valid, 1.0 / np.maximum(np.where(valid, Z, 1.0), S.NEAR), 0.0)
    return _depth(valid, inv), _edges(ID), ID

def _zbuf(sc, cam):
    """render 와 같은 면·상자 교차로 카메라 깊이만(인물 없음)."""
    room = sc["방"]; RW, RD, RH = room["가로"], room["세로"], room["높이"]
    dirs = S._rays(cam); C = cam.C; H, W = dirs.shape[:2]
    Z = np.full((H, W), np.inf)
    planes = [(2, 0.0, +1), (2, RH, -1), (0, 0.0, +1), (0, RW, -1), (1, 0.0, +1), (1, RD, -1)]; lim = [RW, RD, RH]
    for ax, val, sg in planes:
        if (C[ax] - val) * sg <= 0: continue
        with np.errstate(divide="ignore", invalid="ignore"): t = (val - C[ax]) / dirs[..., ax]
        P3 = C[None, None, :] + dirs * t[..., None]; ok = t > S.NEAR
        for o in range(3):
            if o != ax: ok &= (P3[..., o] >= -1e-6) & (P3[..., o] <= lim[o] + 1e-6)
        win = ok & (t < Z); Z[win] = t[win]
    for fu in sc.get("가구") or []:
        cx, cy = fu["자리"][:2]; sx, sy, sz = (list(fu.get("크기", [1, 0.6, 0.75])) + [0.75])[:3]; z0 = float(fu.get("바닥", 0.0))
        a = math.radians(float(fu.get("방향", 0))); ex = np.array([math.cos(a), -math.sin(a), 0]); ey = np.array([math.sin(a), math.cos(a), 0]); ez = S.UP
        if fu.get("세움각"):
            pa = math.radians(float(fu["세움각"])); ey, ez = math.cos(pa) * ey + math.sin(pa) * S.UP, -math.sin(pa) * ey + math.cos(pa) * S.UP
        o = C - np.array([cx, cy, z0 + sz / 2]); lo_ = np.array([-sx / 2, -sy / 2, -sz / 2]); hi_ = -lo_
        ol = np.array([o @ ex, o @ ey, o @ ez]); dl = np.stack([dirs @ ex, dirs @ ey, dirs @ ez], -1)
        with np.errstate(divide="ignore", invalid="ignore"): t1 = (lo_ - ol) / dl; t2 = (hi_ - ol) / dl
        tn = np.nanmax(np.minimum(t1, t2), -1); tf = np.nanmin(np.maximum(t1, t2), -1)
        hit = (tn <= tf) & (tn > S.NEAR) & (tn < Z); Z[hit] = tn[hit]
    return Z

def doll_layers(scene, cam, prop_names=()):
    """(인형층 RGBA, 보이는 마스크, 가림 무시 실루엣, 앞가림). 소품 상자도 인형층·마스크에 넣는다."""
    persons = scene["인물"]
    out, _dep, _v, _h, ID = S.render(scene, cam, persons)   # 배치.png 와 같은 그림(같은 카메라 확인용)
    vis_p = ID >= 1000
    props = [i for i, fu in enumerate(scene.get("가구") or []) if is_prop(fu, prop_names)]
    vis_q = np.zeros(ID.shape, bool); shade = np.ones(ID.shape)
    for fi in props:
        for face, sh in ((0, 0.82), (1, 0.70), (2, 1.0)):
            m = ID == 100 + fi * 3 + face; vis_q |= m; shade[m] = sh
    rgba = np.zeros(ID.shape + (4,), np.uint8)
    rgba[vis_p, :3] = out[vis_p]; rgba[vis_p, 3] = 255
    pc = np.clip(np.array(PROP_COL, float)[None, :] * shade[vis_q][:, None], 0, 255).astype(np.uint8)
    rgba[vis_q, :3] = pc; rgba[vis_q, 3] = 255
    _o2, _d2, _v2, _h2, ID2 = S.render(dict(scene, 가구=[]), cam, persons)
    sil = ID2 >= 1000
    front = sil & ~vis_p
    return rgba, (vis_p | vis_q), sil, front, out

def run_one(shot, out_dir, outdoor=None, prop_names=()):
    prev = (S.W, S.H); S.set_screen(S.screen_of(shot))
    try:
        res, _plan = S._run_shot(shot, out_dir)   # 기본 출력(배치·깊이·뼈대·검수) — 같은 장을 같은 계산으로
        scene, cam, *_ = S.build(shot)
        od = bool((shot.get("방") or {}).get("야외")) if outdoor is None else bool(outdoor)
        pn = tuple(prop_names) + tuple(fu.get("종류") for fu in (shot.get("가구") or []) if fu.get("소품"))
        dep, edge, _ID = bg_render(scene, cam, od, pn)
        rgba, vis, sil, front, full = doll_layers(scene, cam, pn)
        sid = str(shot.get("id") or "장"); pre = os.path.join(out_dir, sid)
        Image.fromarray(np.stack([dep] * 3, -1)).save(pre + "_배경깊이.png")
        Image.fromarray(edge).save(pre + "_배경윤곽.png")
        Image.fromarray(rgba, "RGBA").save(pre + "_인형층.png")
        Image.fromarray(np.where(vis, 255, 0).astype(np.uint8)).save(pre + "_인형마스크.png")
        Image.fromarray(np.where(sil, 255, 0).astype(np.uint8)).save(pre + "_인형전체마스크.png")
        Image.fromarray(np.where(front, 255, 0).astype(np.uint8)).save(pre + "_앞가림.png")
        camj = {"id": sid, "화면": [S.W, S.H], "자리": [round(float(x), 4) for x in cam.C], "보는점": [round(float(x), 4) for x in cam.L],
                "세로화각": round(float(cam.vfov), 3), "가로화각": round(cam.hfov(), 3), "기울기": round(float(cam.roll), 3), "숙임각": round(cam.pitch(), 3),
                "야외": od, "소품": sorted(set(x for x in pn if x))}
        with open(pre + "_배경카메라.json", "w", encoding="utf-8") as f: json.dump(camj, f, ensure_ascii=False, indent=1)
        same = os.path.exists(pre + "_배치.png") and np.array_equal(np.asarray(Image.open(pre + "_배치.png").convert("RGB")), full)
        info = {"id": sid, "야외": od, "같은카메라": bool(same), "배경면적": float((dep > 0).mean()), "인형면적": float(vis.mean()),
                "앞가림면적": float(front.mean()), "소품": camj["소품"], "검사": res.get("검사")}
        log(f"  {sid}: 야외 {od} · 같은 카메라 {same} · 배경 {info['배경면적']:.2f} · 인형 {info['인형면적']:.3f} · 앞가림 {info['앞가림면적']:.3f}")
        return info
    finally: S.set_screen(prev)

def run(list_path, out_dir, ids=None, outdoor=None, prop_names=()):
    global _LOG
    os.makedirs(out_dir, exist_ok=True); _LOG = os.path.join(out_dir, "배경출력_기록.txt")
    try:
        with Lock(out_dir):
            shots = S.load_shots(list_path)
            if ids: shots = [s for s in shots if s.get("id") in ids]
            log("배경 전용 출력 시작", list_path, f"{len(shots)}장")
            out = [run_one(s, out_dir, outdoor, prop_names) for s in shots]
            log("끝", f"{len(out)}장")
            return out
    except FileExistsError:
        log("이미 도는 중(잠금)", out_dir); return None

# ───────────────────────── 자체 검사 ─────────────────────────
def self_test(out_dir=None):
    import tempfile
    out_dir = out_dir or tempfile.mkdtemp(prefix="scene3d_bg_")
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m, flush=True); ok = ok and bool(c)
    F = [1152, 864]
    inner = {"id": "안", "화면": F, "방": {"가로": 5.0, "세로": 4.0, "높이": 2.4},
             "가구": [{"종류": "식탁", "자리": [2.5, 2.85], "크기": [1.4, 0.8, 0.75]}, {"종류": "휴대폰", "자리": [2.6, 2.7], "크기": [0.07, 0.15, 0.01], "바닥": 0.75}],
             "창": [{"벽": "북", "자리": 2.5, "폭": 1.6, "아래": 0.9, "높이": 1.1}],
             "인물": [{"누구": "sin", "자리": [1.8, 1.55], "몸방향": 61, "자세": "서기", "시선": "sae"}, {"누구": "sae", "자리": [2.5, 3.5], "몸방향": 180, "자세": "앉기", "시선": "sin"}],
             "카메라": {"크기": "허리", "각도": "눈높이", "보는대상": ["sin", "sae"], "방위": 180}}
    outer = {"id": "밖", "화면": F, "방": {"가로": 12.0, "세로": 14.0, "높이": 12.0, "야외": True},
             "가구": [{"종류": "건물", "자리": [6.0, 13.0], "크기": [10.0, 1.6, 11.0]}, {"종류": "가로등", "자리": [1.5, 6.0], "크기": [0.15, 0.15, 3.5]}], "문": [],
             "인물": [{"누구": "sae", "자리": [5.2, 6.0], "몸방향": 0, "자세": "서기"}, {"누구": "sin", "자리": [6.2, 6.0], "몸방향": 0, "자세": "서기"}],
             "카메라": {"크기": "전신", "각도": "뒷모습", "보는대상": ["sae", "sin"], "방위": 180, "높낮이각": -12}}
    os.makedirs(out_dir, exist_ok=True); p = os.path.join(out_dir, "배치.json")
    with open(p, "w", encoding="utf-8") as f: json.dump([inner, outer], f, ensure_ascii=False)
    r = run(p, out_dir, prop_names=("휴대폰",)) or []
    must(len(r) == 2, "두 장 모두 나옴")
    for x in r: must(x["같은카메라"], f"{x['id']}: 인형층을 뽑은 카메라가 배치.png 와 같음(다시 풀지 않음)")
    ld = lambda n: np.asarray(Image.open(os.path.join(out_dir, n)))
    for sid in ("안", "밖"):
        for k in ("배경깊이", "배경윤곽", "인형층", "인형마스크", "인형전체마스크", "앞가림"):
            im = Image.open(os.path.join(out_dir, f"{sid}_{k}.png")); must(im.size == tuple(F), f"{sid}_{k} 크기 1152×864")
    # 배경 깊이에 인물 모양이 비치지 않음: 인형 자리 깊이 = 인물 없는 같은 자리 깊이(사람 몸 깊이 아님)
    dep_full = ld("안_깊이.png")[..., 0].astype(int); dep_bg = ld("안_배경깊이.png")[..., 0].astype(int); m = ld("안_인형마스크.png") > 0
    must(m.mean() > 0.02, f"안: 인형이 화면에 있음({m.mean():.3f})")
    e_bg = ld("안_배경윤곽.png") > 0
    must(e_bg[m].mean() < 0.08, f"안: 배경 윤곽에 인물 모양 선이 없음(인형 자리 선 비율 {e_bg[m].mean():.3f})")
    must(not np.array_equal(dep_full, dep_bg), "안: 배경 깊이는 인물 포함 깊이와 다름")
    # 소품은 배경에서 빠지고 인형층(노랑)에 들어감
    lay = ld("안_인형층.png"); rgb = lay[..., :3].astype(float)
    yel = (lay[..., 3] > 0) & (np.abs(rgb[..., 1] / (rgb[..., 0] + 1) - PROP_COL[1] / PROP_COL[0]) < 0.03) & (rgb[..., 2] < 0.3 * rgb[..., 0])   # 노랑 한 빛깔(면 밝기만 다름)
    must(yel.sum() > 20, f"안: 휴대폰이 인형층에 노란 상자로({yel.sum()}픽셀)")
    must(set(json.load(open(os.path.join(out_dir, "안_배경카메라.json"), encoding="utf-8"))["소품"]) == {"휴대폰"}, "안: 배경카메라 기록에 소품 목록")
    # 야외: 위쪽(하늘)은 0, 아래(길 바닥)는 값 있음, 방 벽 없음
    od = ld("밖_배경깊이.png")[..., 0]; hz = json.load(open(os.path.join(out_dir, "밖_검수.json"), encoding="utf-8")).get("지평선")
    bmask = od > 0
    must(od[-5:, :].min() > 0, "밖: 화면 아래(길 바닥)에 깊이 있음")
    top = od[:20, :]; must((top == 0).mean() > 0.05 or (top > 0).mean() > 0.9, "밖: 위쪽은 하늘(0) 또는 건물")
    # 건물 상자 좌우 바깥 하늘이 0 인지 — 방이었다면 벽이 깊이를 채움
    S.set_screen(F); sc, cam, *_ = S.build(outer); dep_in, _e, ID_in = bg_render(sc, cam, outdoor=False); dep_out, _e2, ID_out = bg_render(sc, cam, outdoor=True); S.set_screen(S.DEFAULT_SCREEN)
    must((dep_in == 0).mean() < (dep_out == 0).mean(), f"밖: 야외 표시면 하늘(0)이 늘어남(방 {(dep_in == 0).mean():.3f} → 야외 {(dep_out == 0).mean():.3f})")
    must(not ((ID_out >= 1) & (ID_out <= 5)).any(), "밖: 야외 배경에 천장·벽 면 없음")
    # 앞가림: 식탁 뒤에 앉은 사람의 다리 → 앞가림이 있어야
    fr = ld("안_앞가림.png") > 0; sil = ld("안_인형전체마스크.png") > 0
    must(fr.sum() > 0 and not (fr & m & (ld("안_인형층.png")[..., 3] > 0) & ~yel).any() and (fr <= sil).all(), f"안: 식탁 뒤 다리가 앞가림에({fr.sum()}픽셀), 앞가림은 실루엣 안·보이는 인형 밖")
    must(bmask.mean() > 0.3, f"밖: 배경 깊이 면적 {bmask.mean():.2f}")
    print("자체 검사", "통과" if ok else "실패", flush=True)
    return ok

if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] in ("--자체검사", "--selftest"): sys.exit(0 if self_test(a[1] if len(a) > 1 else None) else 1)
    if len(a) < 2: print(__doc__); sys.exit(2)
    ids = od = None; props = ()
    if "--장" in a: ids = set(a[a.index("--장") + 1].split(","))
    if "--야외" in a: od = True
    if "--소품" in a: props = tuple(x for x in a[a.index("--소품") + 1].split(",") if x)
    r = run(a[0], a[1], ids, od, props)
    sys.exit(0 if r else 1)
