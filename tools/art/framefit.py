# -*- coding: utf-8 -*-
r"""화면 맞춤(자르기)·따름 검사 — 배치캔버스로 그린 2D 그림을 입체 배치(scene3d 의 <id>_검수.json)와 견준다. ★ 평가용 공정

2026-11-30. 원인: 큐원 2.1 이 배치 그림의 구도·각도는 따르지만 화면을 더 넓게 잡는다(배치는 얼굴 근접인데 결과는 허리까지).
대표 「빨간 인형·파란 인형의 움직임과 2D 의 움직임이 따르지 않는 걸 잡는 게 중요」 → 같은 사람 찾기로 ① 자르기 ② 따름 검사를 한다.

사람 찾기(새 꾸러미 설치 없음)
  1순위 DWPose — 그림 프로그램에 이미 깔린 자세 인식(comfyui_controlnet_aux 의 DWPreprocessor, sorter.py 가 쓰는 것).
         이용 허가: DWPose 아파치 2.0, comfyui_controlnet_aux 아파치 2.0 → 상업 사용 가능.
  2순위 만화 얼굴 틀(lbpcascade_animeface.xml, MIT, 오픈씨브이 안의 틀 찾기) — 파일이 D:\art_train\도구\ 에 있을 때만, 머리 하나만 찾음.
         믿음이 낮아 크기가 엉뚱하면 「못 찾음」으로 둔다. 따름 검사에는 쓰지 않는다(관절이 없음).

자르기: 배치의 「주인공 머리」(화면 안에 머리가 있는 인물 중 머리가 가장 큰 사람)의 자리·크기에 결과 머리를 맞춰 잘라 그린 그림 크기로 되키움.
화면 크기(2026-11-30): 배치 좌표는 검수 JSON 의 「화면」[가로, 세로](scene3d 가 적음, 없으면 옛 832×1248) 기준이고,
그린 그림 크기가 다르면(예: 열쇠 1152×864 → 완성 1440×1080) 배치 좌표를 그린 그림 크기로 늘려 견준다.
  확대 1.08배 이하 → 자르지 않음(맞음) · 1.8배 초과 → 자르지 않고 「다시 그리기 대상」 · 결과 머리가 0.8배보다 크면(더 가까움) → 「다시 그리기 대상」
  원본은 <id>_원본.png 로 남기고 다시 돌 때는 원본에서 자른다(두 번 자르지 않음).

따름 검사(conform): 인물마다 7개 항목을 「따름 / 어긋남 / 판단 못 함」으로. 한도는 LIMITS. 하나라도 어긋나면 「씨앗 바꿔 다시 그리기」 대상.
  핵심 함수 conform(dolls, drawn, W, H, ...) 은 파일이 아니라 「인물별 관절 점 사전」을 받으므로
  영상 단계(인형을 움직인 칸별 뼈대 ↔ 완 2.2 영상 칸별 자세)도 칸마다 같은 함수를 부르면 된다(칸별 확장은 아직 안 만듦).

  python framefit.py 자르기 <그림.png> <검수.json> <출력 폴더> [--점 자세.json] [--얼굴틀 틀.xml]
  python framefit.py 따름 <그림.png> <검수.json> [--점 자세.json] [--배치 배치.png]
  python framefit.py 자체검사
"""
import glob, hashlib, itertools, json, math, os, shutil, sys, tempfile, time
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ART = r"D:\art_train"
CASCADE = os.path.join(ART, "도구", "lbpcascade_animeface.xml")
ZOOM_MAX, ZOOM_MIN, ZOOM_OK = 1.8, 0.8, 1.08

# 따름 검사 한도(항목별). 「경계」는 따름으로 친다.
LIMITS = {
    "머리자리%": 8.0,          # ① 머리 가운데 어긋남 ÷ 화면 높이 × 100 이 이 값 이하면 따름
    "머리크기": (0.75, 1.33),  # ② 그린 머리 크기 ÷ 인형 머리 지름
    "어깨폭_정면": 0.5,         # ③ (왼어깨 x − 오른어깨 x) ÷ 머리 크기: +0.5 넘으면 정면, −0.5 밑이면 뒤, 사이는 옆
    "어깨폭_뚜렷": 0.8,         #    정면·뒤가 뚜렷(이 값 넘음)하고 상대가 뚜렷한 옆(0.3 밑)일 때만 이웃 칸 차이를 어긋남으로
    "눈폭_정면": 0.25,          # ③ 두 눈 사이 ÷ 머리 크기: 넘으면 얼굴 정면, 밑이면 옆(코가 어느 쪽인지로 왼/오른)
    "윗팔각": 40.0,             # ④ 어깨→팔꿈치 방향 차(도)
    "아래팔각": 55.0,           # ④ 팔꿈치→손목 방향 차(도)
    "팔듦": 0.25,               # ④ 손목이 어깨보다 머리 크기 × 이 값 넘게 위면 「든 팔」
    "손자리": 0.6,              # ④ (2026-12-01 0330) 목 기준 손목 자리 차가 머리 크기 × 이 값 이하면 「손이 같은 자리」 — 마디 각도 차는 경고만
    "원근짧음": 0.45,           # ④ 마디의 화면 길이가 머리 크기 × 이 값 밑이면 카메라 쪽으로 뻗어 짧아진 마디 — 각도를 견주지 않음
    "앉음_허벅지": 0.5,         # ⑤ 허벅지(골반→무릎)의 세로 성분 ÷ 길이 가 이 값 밑이면 앉음
    "인형색%": 1.0,             # ⑦ 인형 색 그대로인 평평한 덩어리가 화면의 이 % 넘으면 어긋남
}
ITEMS = ("머리자리", "머리크기", "몸방향", "머리방향", "팔", "앉음", "발", "인물수")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ───────────────────────── 사람 찾기 ─────────────────────────
def parse_kps(js, W, H):
    """오픈포즈 형식(SavePoseKpsAsJsonFile) → [{"점": {번호: (x, y, c)}, "얼굴": [(x, y, c) 또는 None]*68}] (그림 픽셀 좌표)."""
    d = js[0] if isinstance(js, list) else js
    cw, ch = float(d.get("canvas_width") or W), float(d.get("canvas_height") or H)
    out = []
    for p in d.get("people") or []:
        b = np.array(p.get("pose_keypoints_2d") or [], float).reshape(-1, 3)
        f = np.array(p.get("face_keypoints_2d") or [], float).reshape(-1, 3)
        allxy = np.concatenate([b[:, :2], f[:, :2]]) if len(f) else b[:, :2]
        norm = allxy.size and float(np.max(np.abs(allxy))) <= 2.0   # 정규화 좌표(0~1, 화면 밖 점은 조금 넘음). 픽셀 좌표의 사람이 2px 안에 다 들 수는 없음
        sx, sy = (W, H) if norm else (W / cw, H / ch)
        pts = {i: (x * sx, y * sy, c) for i, (x, y, c) in enumerate(b[:18]) if c > 0 and (x > 0 or y > 0)}
        face = [(x * sx, y * sy, c) if (c > 0 and (x > 0 or y > 0)) else None for x, y, c in f[:68]] if len(f) >= 68 else None
        if pts or face: out.append({"점": pts, "얼굴": face})
    return out


def _pose_wf(name, prefix):   # sorter._pose_wf 와 같은 노드(손은 끔)
    return {"1": {"class_type": "LoadImage", "inputs": {"image": name}},
            "2": {"class_type": "DWPreprocessor", "inputs": {"image": ["1", 0], "detect_hand": "disable", "detect_body": "enable",
                  "detect_face": "enable", "resolution": 1024}},
            "3": {"class_type": "SavePoseKpsAsJsonFile", "inputs": {"pose_kps": ["2", 1], "filename_prefix": prefix}}}


def detect_dwpose(img, save=None):
    """그림 프로그램의 DWPose 로 사람 찾기. 그림 프로그램이 꺼져 있거나 노드가 없으면 (None, 까닭).
    2026-11-30 고침: 다시 그린 직후엔 그리기 모델이 그래픽 카드를 차지하고 있어 자세 인식이 실패할 수 있음 → 실패하면 메모리를 비우고 한 번 더."""
    try:
        import comfy
    except Exception as e: return None, f"그림 프로그램 모듈 없음 {e}"
    if not comfy.alive(): return None, "그림 프로그램 꺼짐"
    if not (comfy.has_node("DWPreprocessor") and comfy.has_node("SavePoseKpsAsJsonFile")): return None, "자세 인식 노드 없음"
    pref = "jjfit/" + hashlib.md5((os.path.abspath(img) + str(os.path.getmtime(img)) + str(time.time())).encode()).hexdigest()[:12]
    err = None
    for k in range(2):
        try: comfy.run(_pose_wf(comfy.to_input(img), pref), timeout=600); err = None; break
        except Exception as e:
            err = str(e)[:200]
            try: comfy.free()
            except Exception: pass
    if err: return None, f"자세 인식 실패(메모리 비우고 다시 해도) {err}"
    js = sorted(glob.glob(os.path.join(comfy.COMFY, "output", pref + "*.json")))
    if not js: return None, "자세 결과 파일 없음"
    data = json.load(open(js[-1], encoding="utf-8"))
    if save:
        try: shutil.copyfile(js[-1], save)
        except Exception: pass
    for p in js:
        try: os.remove(p)
        except Exception: pass
    W, H = Image.open(img).size
    return parse_kps(data, W, H), "DWPose"


def detect_cascade(img, xml=None):
    """2순위: 만화 얼굴 틀. 머리만(관절 없음). [{"머리": {...}}]"""
    xml = xml or CASCADE
    if not os.path.exists(xml): return None, "얼굴 틀 파일 없음"
    try: import cv2
    except Exception: return None, "오픈씨브이 없음"
    g = cv2.equalizeHist(cv2.cvtColor(np.asarray(Image.open(img).convert("RGB"))[:, :, ::-1].copy(), cv2.COLOR_BGR2GRAY))
    cc = cv2.CascadeClassifier(xml); h0, w0 = g.shape; ctr = (w0 / 2.0, h0 / 2.0)
    out = []
    for ang in (0, 15, -15):   # 얼굴 틀은 돌린 얼굴을 못 잡음 → 기울인 컷(카메라 기울기 13도 등) 대비로 돌려 보고, 찾은 자리를 원래 그림으로 되돌림
        M = cv2.getRotationMatrix2D(ctr, ang, 1.0)
        gr = g if ang == 0 else cv2.warpAffine(g, M, (w0, h0), borderValue=255)
        boxes = cc.detectMultiScale(gr, scaleFactor=1.05, minNeighbors=4, minSize=(48, 48))
        Mi = cv2.invertAffineTransform(M)
        for x, y, w, h in boxes:   # 틀은 앞머리~턱 아래·양 볼 바깥까지 넉넉히 잡음 → 머리(정수리~턱) 크기 ≈ 0.97w, 가운데 ≈ 틀 위에서 0.3h(c01b 로 한 번 맞춤)
            cx, cy = Mi @ np.array([x + w / 2, y + 0.3 * h, 1.0])
            out.append({"점": {}, "얼굴": None, "머리": {"x": float(cx), "y": float(cy), "크기": 0.97 * w, "근거": "얼굴틀(거침)" + (f" {ang}도" if ang else "")}})
        if out: break
    return out, "얼굴틀"


def _v(p): return np.array(p[:2], float)


def head_of(person):
    """그린 사람의 머리 가운데·크기(정수리~턱). 만화 4.5등신 기준 상수 — 대표 컴퓨터 첫 시험으로 다시 맞출 것.
    얼굴 점(턱 8번 + 눈 36~47번)이 있으면 그것, 없으면 몸 점(눈·코·목·귀)."""
    if person.get("머리"): return person["머리"]
    F, P = person.get("얼굴"), person.get("점") or {}
    if F:
        eyes = [F[i] for i in range(36, 48) if F[i]]
        if F[8] and len(eyes) >= 4:
            e = np.mean([_v(p) for p in eyes], 0); c = _v(F[8]); d = np.linalg.norm(e - c)
            jaw = [F[i] for i in range(17) if F[i]]
            jw = (max(p[0] for p in jaw) - min(p[0] for p in jaw)) if len(jaw) >= 6 else 0.0
            size = max(3.0 * d, 1.5 * jw)                 # 만화 얼굴: 눈~턱이 머리 높이의 1/3, 볼 너비가 2/3
            if size > 4:
                u = (e - c) / max(d, 1e-6); m = c + u * size / 2
                return {"x": float(m[0]), "y": float(m[1]), "크기": float(size), "근거": "얼굴 점"}
    eye = [_v(P[i]) for i in (14, 15) if i in P]
    e = np.mean(eye, 0) if eye else (_v(P[0]) if 0 in P else None)
    if e is None or 1 not in P: return None
    n = _v(P[1]); d = np.linalg.norm(e - n)
    ew = np.linalg.norm(_v(P[16]) - _v(P[17])) if (16 in P and 17 in P) else 0.0
    size = max(2.1 * d, 1.25 * ew)                        # 목(어깨 가운데)~눈 ≈ 머리 높이의 0.48
    if size <= 4: return None
    u = (e - n) / max(d, 1e-6); m = e + u * 0.16 * size
    return {"x": float(m[0]), "y": float(m[1]), "크기": float(size), "근거": "몸 점(거침)"}


PAD = 0.35   # 여백 다시 찾기: 사방에 (긴 변 × 이 값)만큼 흰 여백


def pad_image(img, pad=PAD):
    """그림 둘레에 흰 여백을 붙인 임시 사본 → (경로, 여백 px). 사람이 화면을 꽉 채우거나 몸이 화면 밖으로 잘리면
    DWPose 의 사람 찾기(YOLOX)가 사람 틀을 못 잡아 0명을 내는 일이 있음(가까운 컷·기울인 컷) — 여백을 주면 사람 전체가 틀 안에 든다."""
    im = Image.open(img).convert("RGB"); W, H = im.size; p = int(round(max(W, H) * pad))
    big = Image.new("RGB", (W + 2 * p, H + 2 * p), (255, 255, 255)); big.paste(im, (p, p))
    d = os.path.join(tempfile.gettempdir(), "jjfit"); os.makedirs(d, exist_ok=True)
    out = os.path.join(d, os.path.splitext(os.path.basename(img))[0] + "_여백.png"); big.save(out)
    return out, p


def shift_people(ppl, dx, dy):
    """여백 사본 좌표 → 원래 그림 좌표."""
    f = lambda q: None if q is None else (q[0] - dx, q[1] - dy) + tuple(q[2:])
    out = []
    for p in ppl:
        q = {"점": {k: f(v) for k, v in (p.get("점") or {}).items()}, "얼굴": [f(v) for v in p["얼굴"]] if p.get("얼굴") else None}
        if p.get("머리"): q["머리"] = dict(p["머리"], x=p["머리"]["x"] - dx, y=p["머리"]["y"] - dy)
        out.append(q)
    return out


def _usable(ppl):
    """머리를 셀 수 있는 사람이 하나라도 있나(자르기·따름 검사에 쓸 수 있나)."""
    return any(head_of(p) for p in (ppl or []))


def find_people(img, kps=None, xml=None, save=None):
    """(사람 목록, 근거). kps: 이미 있는 오픈포즈 JSON 경로(시험·재사용).
    2026-11-30 고침(4:3 시험 「판단 못 함 · 화면 못 찾음 확대 None」): 옛 판은 DWPose 가 0명을 내도(빈 목록은 None 이 아님) 그대로 돌려주어
    여백 다시 찾기·얼굴 틀로 넘어가지 않았고, DWPose 가 실패해 얼굴 틀로 넘어가면 DWPose 실패 까닭을 지워 원인을 알 수 없었다.
    순서: ① DWPose ② 머리를 못 셌으면 흰 여백 사본으로 DWPose ③ 그래도 없으면 얼굴 틀(기울인 컷 대비 ±15도 돌려 봄). 까닭은 모두 이어 적는다."""
    W, H = Image.open(img).size
    if kps and os.path.exists(kps): return parse_kps(json.load(open(kps, encoding="utf-8")), W, H), "자세 파일"
    whys = []
    ppl, why = detect_dwpose(img, save)
    whys.append(f"DWPose {len(ppl)}명" if ppl is not None else why)
    if _usable(ppl): return ppl, " → ".join(whys)
    if ppl is not None or why.startswith("자세 인식 실패"):   # 그림 프로그램은 살아 있음 → 여백 사본으로 한 번 더
        try:
            pimg, p = pad_image(img)
            pp, pwhy = detect_dwpose(pimg, None)
            try: os.remove(pimg)
            except Exception: pass
            if pp is not None:
                pp = shift_people(pp, p, p); whys.append(f"여백 DWPose {len(pp)}명")
                if _usable(pp):
                    if save:
                        try: json.dump(people_to_kps(pp, W, H), open(save, "w", encoding="utf-8"))
                        except Exception: pass
                    return pp, " → ".join(whys)
                if pp and not ppl: ppl = pp
            else: whys.append("여백 " + pwhy)
        except Exception as e: whys.append(f"여백 다시 찾기 실패 {str(e)[:100]}")
    p2, why2 = detect_cascade(img, xml)
    whys.append(f"얼굴틀 {len(p2)}명" if p2 is not None else why2)
    if p2: return p2, " → ".join(whys)
    return ppl or [], " → ".join(whys)


def people_to_kps(ppl, W, H):
    """사람 목록 → 오픈포즈 형식(픽셀 좌표). 여백 사본에서 찾은 결과를 <id>_자세.json 으로 남길 때."""
    def flat(pts, n):
        a = [0.0] * (3 * n)
        for k, v in pts.items():
            if v is not None and 0 <= int(k) < n: a[3 * int(k):3 * int(k) + 3] = [float(v[0]), float(v[1]), float(v[2]) if len(v) > 2 else 1.0]
        return a
    return {"canvas_width": W, "canvas_height": H,
            "people": [{"pose_keypoints_2d": flat(p.get("점") or {}, 18),
                        "face_keypoints_2d": flat({i: v for i, v in enumerate(p["얼굴"]) if v}, 68) if p.get("얼굴") else []} for p in ppl]}


# ───────────────────────── 배치(인형) 쪽 ─────────────────────────
def load_check(path):
    with open(path, encoding="utf-8") as f: return json.load(f)


def _inside(p, W, H, m=0.0): return p is not None and -m * W <= p[0] <= W * (1 + m) and -m * H <= p[1] <= H * (1 + m)


OLD_SCREEN = (832, 1248)   # 「화면」 칸이 없는 옛 검수 JSON 의 배치 크기


def screen_of(chk):
    """검수 JSON 의 배치 화면 크기(가로, 세로). scene3d 가 「화면」에 적는다. 없으면 옛 세로 화면."""
    s = chk.get("화면")
    return (int(s[0]), int(s[1])) if s else OLD_SCREEN


def _scale(chk, W, H):
    """배치 좌표 → 견줄 그림 좌표 배율과 그 그림 크기. W·H 를 안 주면 배치 크기 그대로."""
    LW, LH = screen_of(chk); W = W or LW; H = H or LH
    if abs(W / H - LW / LH) > 0.02: log(f"주의: 그림 {W}x{H} 와 배치 {LW}x{LH} 의 가로세로 비가 다름 — 가로·세로를 따로 늘림")
    return W / LW, H / LH, W, H, LW


def doll_heads(chk, W=None, H=None):
    """{인물: {"x","y","크기"}} 머리 가운데가 화면 안인 인형만. 좌표·크기는 그림(W×H) 기준으로 늘린 값."""
    sx, sy, W, H, LW = _scale(chk, W, H); out = {}
    for pid, q in (chk.get("인물") or {}).items():
        c, r = q.get("머리가운데"), q.get("머리폭비율")
        if not (c and r): continue
        c = (float(c[0]) * sx, float(c[1]) * sy)
        if _inside(c, W, H): out[pid] = {"x": c[0], "y": c[1], "크기": float(r) * LW * sx}   # 머리폭비율 = 머리 폭 ÷ 배치 가로
    return out


def dolls_of(chk, W=None, H=None):
    """인형 목록 {인물: {"점": {번호: (x, y)}, "머리": …, "앉음", "발보임", "점유", "색"}} — 화면에 보이는 인형만(그림 W×H 좌표)."""
    heads = doll_heads(chk, W, H); J = chk.get("관절") or {}; out = {}
    sx, sy, W, H, LW = _scale(chk, W, H)
    for pid, q in (chk.get("인물") or {}).items():
        j = J.get(pid) or {}
        pts = {int(k): (float(v[0]) * sx, float(v[1]) * sy) for k, v in (j.get("점") or {}).items()}
        inn = {k: v for k, v in pts.items() if _inside(v, W, H)}
        vis = (q.get("화면점유") or 0) > 0.01 or pid in heads or len(inn) >= 3
        if not vis: continue
        feet = [pts[k] for k in (10, 13) if k in pts]
        fv = any(_inside(p, W, H) for p in feet) if feet else bool(q.get("발화면안"))
        hc = q.get("머리가운데")
        out[pid] = {"점": pts, "머리": heads.get(pid), "앉음": j.get("앉음"), "발보임": fv, "점유": q.get("화면점유") or 0,
                    "색": tuple(j.get("색") or ()), "머리가운데": [hc[0] * sx, hc[1] * sy] if hc else None, "머리폭": (q.get("머리폭비율") or 0) * LW * sx}
    return out


def main_target(chk, W=None, H=None):
    h = doll_heads(chk, W, H)
    if not h: return None, None
    pid = max(h, key=lambda k: h[k]["크기"]); return pid, h[pid]


# ───────────────────────── 짝짓기(좌우 자리 + 옷 색) ─────────────────────────
def ref_torso_color(path):
    """인물 기준 그림(흰 바탕 전신)의 몸통 띠 가운데 색."""
    try:
        a = np.asarray(Image.open(path).convert("RGB")).astype(float)
        m = (a < 235).any(-1); ys, xs = np.nonzero(m)
        if len(ys) < 100: return None
        y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max(); h, w = y1 - y0, x1 - x0
        band = a[int(y0 + 0.32 * h):int(y0 + 0.52 * h), int(x0 + 0.3 * w):int(x0 + 0.7 * w)].reshape(-1, 3)
        band = band[(band < 235).any(-1)]
        return tuple(np.median(band, 0)) if len(band) > 50 else None
    except Exception: return None


def drawn_torso_color(arr, person):
    P = person.get("점") or {}
    pts = [_v(P[i]) for i in (1, 2, 5, 8, 11) if i in P]
    if len(pts) < 3: return None
    c = np.mean(pts, 0); H, W = arr.shape[:2]
    x, y = int(c[0]), int(c[1]); r = 12
    if not (r <= x < W - r and r <= y < H - r): return None
    return tuple(np.median(arr[y - r:y + r, x - r:x + r].reshape(-1, 3).astype(float), 0))


def _anchor_doll(d):
    if d.get("머리"): return np.array([d["머리"]["x"], d["머리"]["y"]])
    for k in (1, 0, 2, 5):
        if k in d["점"]: return np.array(d["점"][k])
    return None


def _anchor_drawn(p):
    h = head_of(p)
    if h: return np.array([h["x"], h["y"]])
    P = p.get("점") or {}
    for k in (1, 0, 2, 5):
        if k in P: return _v(P[k])
    return None


def match(dolls, drawn, W, H, arr=None, refs=None):
    """{인형 id: 그린 사람 번호}. 비용 = 가로 차/W + 0.5 × 세로 차/H (+ 옷 색 차). 사람 수가 달라도 적은 쪽 기준 전부 맞춰 봄."""
    ids = [k for k in dolls if _anchor_doll(dolls[k]) is not None]
    idx = [i for i, p in enumerate(drawn) if _anchor_drawn(p) is not None]
    if not ids or not idx: return {}
    col = {}
    if arr is not None and refs:
        for k in ids:
            rc = ref_torso_color(refs[k]) if refs.get(k) else None
            if rc is not None: col[k] = np.array(rc)

    def cost(k, i):
        a, b = _anchor_doll(dolls[k]), _anchor_drawn(drawn[i])
        c = abs(a[0] - b[0]) / W + 0.5 * abs(a[1] - b[1]) / H
        if k in col:
            dc = drawn_torso_color(arr, drawn[i])
            if dc is not None: c += 0.6 * float(np.linalg.norm(col[k] - np.array(dc))) / 441.0
        return c
    best, bc = {}, 1e9
    n = min(len(ids), len(idx))
    for ks in itertools.permutations(ids, n):
        for js in itertools.permutations(idx, n):
            c = sum(cost(k, i) for k, i in zip(ks, js))
            if c < bc: bc, best = c, dict(zip(ks, js))
        if len(ids) > 4: break   # 사람 많을 때 폭발 방지
    return best


# ───────────────────────── 자르기 ─────────────────────────
def plan_crop(target, head, W, H, trusted=True):
    """target: 배치 머리 {x,y,크기}, head: 그린 머리. → {"상태", "확대", "자름": [x0,y0,x1,y1] 또는 None, "남은어긋남px"}"""
    s = target["크기"] / max(head["크기"], 1e-6)
    r = {"확대": round(s, 3), "자름": None}
    if not trusted and not (0.6 <= s <= 2.5): r["상태"] = "못 찾음(믿기 어려운 크기)"; return r
    if s > ZOOM_MAX: r["상태"] = "다시 그리기 대상(확대 %.2f배 > %.1f)" % (s, ZOOM_MAX); return r
    if s < ZOOM_MIN: r["상태"] = "다시 그리기 대상(결과가 더 가까움 %.2f배)" % s; return r
    if s <= ZOOM_OK: r["상태"] = "맞음(자르지 않음)"; return r
    cw, ch = W / s, H / s
    x0, y0 = head["x"] - target["x"] / s, head["y"] - target["y"] / s
    cx0, cy0 = min(max(x0, 0.0), W - cw), min(max(y0, 0.0), H - ch)
    r.update({"상태": "자름", "자름": [round(cx0, 1), round(cy0, 1), round(cx0 + cw, 1), round(cy0 + ch, 1)],
              "남은어긋남px": [round((cx0 - x0) * s, 1), round((cy0 - y0) * s, 1)]})
    return r


def transform_people(ppl, box, W, H):
    """자른 뒤 좌표로 사람 점을 옮김(다시 찾지 않음)."""
    if not box: return ppl
    x0, y0, x1, y1 = box; sx, sy = W / (x1 - x0), H / (y1 - y0)
    f = lambda p: None if p is None else ((p[0] - x0) * sx, (p[1] - y0) * sy) + tuple(p[2:])
    out = []
    for p in ppl:
        q = {"점": {k: f(v) for k, v in (p.get("점") or {}).items()}, "얼굴": [f(v) for v in p["얼굴"]] if p.get("얼굴") else None}
        if p.get("머리"):
            h = p["머리"]; q["머리"] = dict(h, x=(h["x"] - x0) * sx, y=(h["y"] - y0) * sy, 크기=h["크기"] * sx)
        out.append(q)
    return out


def fit(dst, chk_path, kps=None, xml=None, refs=None):
    """그린 그림 dst 를 배치 머리에 맞춰 자름. 원본은 <id>_원본.png. → 기록 사전(사람 점은 자른 뒤 좌표로 「사람」에)."""
    orig = dst[:-4] + "_원본.png"
    src = orig if os.path.exists(orig) else dst
    chk = load_check(chk_path); im = Image.open(src).convert("RGB"); W, H = im.size
    rec = {"검수": chk_path, "원본": orig, "확대": None, "자름": None}
    pid, target = main_target(chk, W, H)
    ppl, why = find_people(src, kps, xml, save=dst[:-4] + "_자세.json")
    rec["찾기"] = why; rec["찾은사람"] = len(ppl)
    if target is None: rec["상태"] = "못 찾음(배치에 화면 안 머리 없음)"; rec["사람"] = ppl; return rec
    dolls = dolls_of(chk, W, H)
    m = match({pid: dolls[pid]} if pid in dolls else {}, ppl, W, H, np.asarray(im), refs) if ppl else {}
    head = head_of(ppl[m[pid]]) if pid in m else None
    if head is None and ppl:   # 짝이 안 되면 머리가 가장 큰 사람
        hs = [h for h in (head_of(p) for p in ppl) if h]
        head = max(hs, key=lambda h: h["크기"]) if hs else None
    rec.update({"주인공": pid, "배치머리": {k: round(v, 1) for k, v in target.items()}})
    if head is None: rec["상태"] = f"못 찾음(그린 머리 없음 · {why})"; rec["사람"] = ppl; return rec
    rec["그린머리"] = {k: (round(v, 1) if isinstance(v, float) else v) for k, v in head.items()}
    plan = plan_crop(target, head, W, H, trusted=not head["근거"].startswith("얼굴틀"))
    rec.update(plan); rec["다시"] = plan["상태"].startswith("다시")
    if plan["자름"]:
        if src == dst: shutil.copyfile(dst, orig)
        x0, y0, x1, y1 = plan["자름"]
        im.resize((W, H), Image.LANCZOS, box=(x0, y0, x1, y1)).save(dst)
        rec["사람"] = transform_people(ppl, plan["자름"], W, H)
    else:
        if src == orig: shutil.copyfile(orig, dst)   # 이전에 잘랐던 것을 되돌림
        rec["사람"] = ppl
    return rec


# ───────────────────────── 따름 검사 ─────────────────────────
def _ang(a, b): return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
def _adiff(a, b): d = abs(a - b) % 360; return min(d, 360 - d)


def body_dir(P, size):
    """몸 방향 칸(정면/뒤/왼쪽/오른쪽 = 화면 기준 향하는 쪽)과 어깨 폭 값."""
    if not (2 in P and 5 in P) or not size: return None, None
    span = (P[5][0] - P[2][0]) / size
    if span > LIMITS["어깨폭_정면"]: return "정면", span
    if span < -LIMITS["어깨폭_정면"]: return "뒤", span
    ref = P.get(0) or P.get(14) or P.get(15)
    if ref is not None and 1 in P: return ("오른쪽" if ref[0] > P[1][0] else "왼쪽"), span
    if (16 in P) != (17 in P): return ("오른쪽" if 16 in P else "왼쪽"), span   # 오른귀만 보이면 화면 오른쪽을 향함
    return None, span


def head_dir(P, size):
    eyes = [P[i] for i in (14, 15) if i in P]
    if not eyes and 0 not in P: return ("뒤" if (16 in P or 17 in P or 1 in P) else None), None
    if len(eyes) == 2 and size:
        w = abs(eyes[1][0] - eyes[0][0]) / size
        if w > LIMITS["눈폭_정면"]: return "정면", w
    mid = np.mean([_v(e) for e in eyes], 0)[0] if eyes else None
    ears = [P[i][0] for i in (16, 17) if i in P]
    base = np.mean(ears) if ears else (P[1][0] if 1 in P else None)
    tip = P[0][0] if 0 in P else mid
    if tip is None or base is None: return None, None
    return ("오른쪽" if tip > base else "왼쪽"), None


OPP = {("정면", "뒤"), ("뒤", "정면"), ("왼쪽", "오른쪽"), ("오른쪽", "왼쪽")}


def arms(P, size):
    """화면 왼쪽 어깨 팔·오른쪽 어깨 팔 → [(윗팔각, 아래팔각, 듦, 점들)] (라벨 좌우가 뒤바뀌는 인식 실수를 피하려고 화면 자리로 나눔)."""
    if not (2 in P and 5 in P): return None
    sides = sorted([(2, 3, 4), (5, 6, 7)], key=lambda t: P[t[0]][0])
    out = []
    for s, e, w in sides:
        up = _ang(P[s], P[e]) if e in P else None
        lo = _ang(P[e], P[w]) if (e in P and w in P) else None
        raised = (P[w][1] < P[s][1] - LIMITS["팔듦"] * size) if (w in P and size) else None
        out.append({"윗팔": up, "아래팔": lo, "듦": raised, "점": (s, e, w)})
    return out


def _seg_len(P, a, b): return math.hypot(P[b][0] - P[a][0], P[b][1] - P[a][1]) if (a in P and b in P) else 0.0


def _arm_cmp(A, B, Dp, W, H, P=None, size_d=None, size_p=None):
    """인형 팔 A[0]·A[1] 과 그림 팔 B[0]·B[1] 을 차례대로 견줌 → (어긋남 목록, 견준 수). 어긋남 항목 = (팔 번호, 갈래, 글) — 갈래 「각」(마디 각도) · 「듦」(든/내린 뒤바뀜).
    (2026-12-01 0330) 마디의 화면 길이가 머리 크기 × 원근짧음 밑이면(카메라 쪽으로 뻗어 짧아진 팔) 그 마디 각도는 견주지 않는다 — 짧은 마디의 각도는 관절 점이 몇 픽셀만 흔들려도 수십 도 바뀜."""
    msgs, judged = [], 0
    for ai, (side, x, y) in enumerate((("화면왼쪽팔", A[0], B[0]), ("화면오른쪽팔", A[1], B[1]))):
        s, e, w = x["점"]; s2, e2, w2 = y["점"]
        for part, ends, ends2, lim in (("윗팔", (s, e), (s2, e2), LIMITS["윗팔각"]), ("아래팔", (e, w), (e2, w2), LIMITS["아래팔각"])):
            if x[part] is None or y[part] is None or not all(_inside(Dp[k], W, H) for k in ends): continue
            if size_d and size_p and P is not None:
                if _seg_len(Dp, *ends) < LIMITS["원근짧음"] * size_d or _seg_len(P, *ends2) < LIMITS["원근짧음"] * size_p: continue
            judged += 1; dd = _adiff(x[part], y[part])
            if dd > lim: msgs.append((ai, "각", f"{side} {part} {dd:.0f}도"))
        if x["듦"] is not None and y["듦"] is not None and _inside(Dp[w], W, H):
            judged += 1
            if x["듦"] != y["듦"]: msgs.append((ai, "듦", f"{side} {'든' if x['듦'] else '내린'} 팔이 {'든' if y['듦'] else '내린'} 팔로"))
    return msgs, judged


def _hand_near(Dp, P, w_doll, size_d, size_p, W, H):
    """인형 손목 w_doll 자리(목 기준, 머리 크기 단위)에 그림 손목(어느 쪽 팔이든) 하나가 있나 → (거리 또는 None). 손이 무엇을 하는지는 손 자리가 정한다."""
    if not (size_d and size_p) or w_doll not in Dp or not _inside(Dp[w_doll], W, H): return None
    od = Dp.get(1); op = P.get(1)
    if od is None or op is None: return None
    vd = ((Dp[w_doll][0] - od[0]) / size_d, (Dp[w_doll][1] - od[1]) / size_d)
    best = None
    for k in (4, 7):
        if k not in P: continue
        vp = ((P[k][0] - op[0]) / size_p, (P[k][1] - op[1]) / size_p)
        dd = math.hypot(vd[0] - vp[0], vd[1] - vp[1]); best = dd if best is None else min(best, dd)
    return best


def arm_check(Dp, P, size_d, size_p, W, H):
    """팔 견주기 → (어긋남 글 목록, 견준 수, 좌우 바꿔 짝지었나, 경고 글 목록) 또는 None(어깨를 못 찾음).
    2026-12-01 0230 k12e 원인: 3/4 돌아선 인형은 먼 쪽 어깨(화면 왼쪽)의 팔이 몸 앞을 가로질러 휴대폰을 내밀고, 큐원은 가까운 쪽 팔로 내밀어 그림 —
    동작은 같은데 「화면 왼쪽 어깨 팔」끼리 견줘 윗팔 77~80도로 3번 모두 어긋남. 몸이 돌아서 어깨 폭이 머리의 0.8 배 밑이면(정면·뒤가 뚜렷하지 않으면)
    좌우를 바꿔 짝지은 쪽도 보고 덜 어긋난 쪽을 씀. 정면이 뚜렷한 몸은 그대로(팔을 바꿔 든 것은 어긋남).
    2026-12-01 0330 원인(바꿔 짝지어도 「화면왼쪽팔 윗팔 61~66도」로 두 장 모두 다시 그림, 눈으로는 휴대폰 든 팔이 맞음):
      인형 팔은 몸 앞을 가로질러 카메라 쪽으로 뻗고(윗팔이 원근으로 짧고 팔꿈치가 몸통에 겹침), 그림의 팔꿈치는 소매 속이라 자세 인식이 아래로 찍음 —
      손목 자리(휴대폰)는 인형과 머리 크기 0.3 배 안으로 같은데 윗팔 각도 하나가 한도 40도를 넘은 것. 마디 각도는 「같은 동작」을 가르는 데 약한 근거다.
      → ① 원근으로 짧아진 마디는 각도를 견주지 않음 ② 손목이 인형 손목 자리(목 기준, 머리 크기 0.6배 안)에 있으면 그 팔의 각도 차는 경고만
         ③ 그 밖에도 한 팔의 한 마디 각도만 어긋나면 경고만(든 팔/내린 팔이 뒤바뀐 것·두 마디 이상은 그대로 어긋남)."""
    A, B = arms(Dp, size_d), arms(P, size_p)
    if not (A and B): return None
    msgs, judged = _arm_cmp(A, B, Dp, W, H, P, size_d, size_p)
    _, sd = body_dir(Dp, size_d); _, sp = body_dir(P, size_p)
    turned = any(v is not None and abs(v) < LIMITS["어깨폭_뚜렷"] for v in (sd, sp))
    sw = False
    if msgs and turned:
        m2, j2 = _arm_cmp(A, B[::-1], Dp, W, H, P, size_d, size_p)
        if j2 and len(m2) < len(msgs): msgs, judged, sw = m2, j2, True
    hard, warn = [], []
    for ai, kind, txt in msgs:
        if kind == "각":
            hn = _hand_near(Dp, P, A[ai]["점"][2], size_d, size_p, W, H)
            if hn is not None and hn <= LIMITS["손자리"]: warn.append(f"{txt}(손목은 인형 손 자리 {hn:.2f}머리 안 — 같은 동작)"); continue
        hard.append((ai, kind, txt))
    if len(hard) == 1 and hard[0][1] == "각":
        warn.append(hard[0][2] + "(한 팔 한 마디만 — 경고)"); hard = []
    return [t for _a, _k, t in hard], judged, sw, warn


def sit_of(P):
    th = []
    for h, k in ((8, 9), (11, 12)):
        if h in P and k in P:
            v = _v(P[k]) - _v(P[h]); L = np.linalg.norm(v)
            if L > 1: th.append((v[1] / L, L))
    if not th: return None, None
    r = float(np.mean([t[0] for t in th]))
    return r < LIMITS["앉음_허벅지"], round(r, 2)


def doll_blobs(arr, layout_arr, colors):
    """그린 그림에 인형 색 그대로인 평평한 덩어리가 몇 % 남았나. 인형 색 = 배치 그림에서 인형 색과 색상이 같은 칸의 실제 색들(명암 포함)."""
    if arr is None or not colors: return None
    import colorsys
    pal = []
    if layout_arr is not None:
        L = layout_arr.reshape(-1, 3).astype(int); q = (L // 4) * 4
        hsv = np.array([colorsys.rgb_to_hsv(*(c / 255.0)) for c in np.unique(q, axis=0)])
        uq = np.unique(q, axis=0)
        for col in colors:
            hh = colorsys.rgb_to_hsv(*(np.array(col) / 255.0))[0]
            dh = np.minimum(abs(hsv[:, 0] - hh), 1 - abs(hsv[:, 0] - hh))
            sel = uq[(dh < 0.03) & (hsv[:, 1] > 0.3)]
            if len(sel):
                cnt = [(int(((q == c).all(1)).sum()), tuple(c)) for c in sel]
                pal += [c for n, c in sorted(cnt, reverse=True)[:8] if n > 200]
    pal = pal or [tuple(c) for c in colors]
    a = arr.astype(int); m = np.zeros(a.shape[:2], bool)
    for c in pal: m |= (np.abs(a - np.array(c)).sum(-1) <= 18)
    g = Image.fromarray(arr).convert("L")
    mu = np.asarray(g.filter(ImageFilter.BoxBlur(3)), float)
    mu2 = np.asarray(Image.fromarray((np.asarray(g, float) ** 2 / 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(3)), float) * 255
    flat = (mu2 - mu ** 2) < 9 * 255 / 255 * 9   # 7×7 안 밝기 표준편차 약 3 아래
    return round(100.0 * float((m & flat).mean()), 2)


def conform(dolls, drawn, W, H, arr=None, layout_arr=None, refs=None, fitrec=None):
    """인형(dolls_of 결과)과 그린 사람(find_people 결과, 같은 좌표계)을 견줌. 칸(영상 프레임)마다 불러 쓸 수 있게 파일을 다루지 않는다."""
    m = match(dolls, drawn, W, H, arr, refs)
    res = {"짝": {k: int(v) for k, v in m.items()}, "인물": {}, "어긋남": [], "판단못함": [], "경고": []}
    bad = lambda item, who, why: res["어긋남"].append(f"{who}:{item}({why})")
    unk = lambda item, who: res["판단못함"].append(f"{who}:{item}")
    n_joint, n_found = 0, 0
    for pid, d in dolls.items():
        r = {}; res["인물"][pid] = r
        if pid not in m:
            for it in ITEMS[:-1]: r[it] = "판단 못 함(사람 인식 안 됨)"
            unk("사람", pid); continue
        p = drawn[m[pid]]; P = {k: v for k, v in (p.get("점") or {}).items()}
        Dp = {k: v for k, v in d["점"].items()}
        inn = [k for k, v in Dp.items() if _inside(v, W, H) and k <= 13]
        n_joint += len(inn); n_found += sum(1 for k in inn if k in P)
        hd, hp = d.get("머리"), head_of(p)
        size_d = d.get("머리폭") or (hd or {}).get("크기"); size_p = (hp or {}).get("크기")
        # ① 머리 자리
        if hd and hp:
            off = 100.0 * math.hypot(hd["x"] - hp["x"], hd["y"] - hp["y"]) / H
            r["머리자리"] = ("따름" if off <= LIMITS["머리자리%"] else "어긋남") + f" {off:.1f}%"
            if off > LIMITS["머리자리%"]: bad("머리자리", pid, f"{off:.1f}%")
        else: r["머리자리"] = "판단 못 함"; unk("머리자리", pid)
        # ② 머리 크기
        if hd and hp:
            q = hp["크기"] / hd["크기"]; lo, hi = LIMITS["머리크기"]
            r["머리크기"] = ("따름" if lo <= q <= hi else "어긋남") + f" {q:.2f}"
            if not lo <= q <= hi: bad("머리크기", pid, f"{q:.2f}")
        else: r["머리크기"] = "판단 못 함"; unk("머리크기", pid)
        # ③ 몸·머리 방향
        for it, fn in (("몸방향", body_dir), ("머리방향", head_dir)):
            a, av = fn(Dp, size_d); b, bv = fn(P, size_p)
            if a is None or b is None: r[it] = f"판단 못 함({a}/{b})"; unk(it, pid); continue
            ok = a == b
            if not ok and (a, b) not in OPP and it == "몸방향" and av is not None and bv is not None:   # 정면↔옆 같은 이웃 칸: 둘 다 뚜렷할 때만 어긋남
                fr, sd = (av, bv) if a in ("정면", "뒤") else (bv, av)
                ok = not (abs(fr) > LIMITS["어깨폭_뚜렷"] and abs(sd) < 0.3)
            elif not ok and (a, b) not in OPP: ok = True   # 머리 방향 이웃 칸은 경계로 봄
            r[it] = ("따름" if ok else "어긋남") + f" 인형 {a} / 그림 {b}"
            if not ok: bad(it, pid, f"{a}→{b}")
        # ④ 팔
        ac = arm_check(Dp, P, size_d, size_p, W, H)
        if ac is None: r["팔"] = "판단 못 함"; unk("팔", pid)
        else:
            msgs, judged, sw, aw = ac
            if sw: r["팔짝"] = "좌우 바꿔 짝지음(돌아선 몸 — 어느 손으로 하든 같은 동작)"
            if not judged: r["팔"] = "판단 못 함"; unk("팔", pid)
            else:
                r["팔"] = ("따름" if not msgs else "어긋남 " + ", ".join(msgs)) + (f" · 경고 {', '.join(aw)}" if aw else "")
                if msgs: bad("팔", pid, ", ".join(msgs))
                for t in aw: res["경고"].append(f"{pid}:팔({t})")
        # ⑤ 앉음/섬
        dvis = all(_inside(Dp[k], W, H) for k in (8, 9) if k in Dp) and 9 in Dp
        sp, sv = sit_of(P)
        if d.get("앉음") is None or sp is None or not dvis: r["앉음"] = "판단 못 함"; unk("앉음", pid)
        else:
            ok = bool(d["앉음"]) == bool(sp)
            r["앉음"] = ("따름" if ok else "어긋남") + f" 인형 {'앉음' if d['앉음'] else '섬'} / 그림 {'앉음' if sp else '섬'}({sv})"
            if not ok: bad("앉음", pid, "앉음/섬")
        # ⑥ 발이 화면에 있나
        pf = any(k in P and _inside(P[k], W, H) and P[k][1] < H * 0.985 for k in (10, 13))
        ok = bool(d["발보임"]) == pf
        r["발"] = ("따름" if ok else "어긋남") + f" 인형 {'보임' if d['발보임'] else '안 보임'} / 그림 {'보임' if pf else '안 보임'}"
        if not ok: bad("발", pid, f"{'보임' if d['발보임'] else '안 보임'}→{'보임' if pf else '안 보임'}")
    # ⑦ 인물 수·인형 색 덩어리
    real = [i for i, p in enumerate(drawn) if len(p.get("점") or {}) >= 4 and ((p.get("점") or {}).keys() & {0, 1, 14, 15})]
    extra = [i for i in real if i not in m.values()]
    blob = doll_blobs(arr, layout_arr, [d["색"] for d in dolls.values() if d.get("색")])
    msg = [f"배치에 없는 사람 {len(extra)}명"] if extra else []
    if blob is not None and blob > LIMITS["인형색%"]: msg.append(f"인형 색 덩어리 {blob}%")
    res["인물수"] = ("어긋남 " + ", ".join(msg)) if msg else f"따름(인형 {len(dolls)} · 그림 {len(real)} · 인형색 {blob}%)"
    for s in msg: bad("인물수", "전체", s)
    if fitrec and str(fitrec.get("상태", "")).startswith("다시"): bad("화면크기", "전체", fitrec["상태"])
    res["관절인식률"] = round(n_found / n_joint, 3) if n_joint else None
    res["짝인식률"] = round(len(m) / len(dolls), 3) if dolls else None
    judged = sum(1 for r in res["인물"].values() for v in r.values() if not str(v).startswith("판단"))
    res["판정"] = "어긋남" if res["어긋남"] else ("따름" if judged else "판단 못 함")
    res["다시"] = bool(res["어긋남"])
    return res


# ───────────────────────── 점경 컷(2026-12-01 본편 1차 시점판) ─────────────────────────
# 원인: 대원경 k03a(사람 키 화면 8~12%)에서 「전체:인물수(인형 색 덩어리 3.27%)」로 어긋남, 조감 k09e 는 판단 못 함.
#  ① 인형 색 덩어리는 「그린 그림에 인형 색이 그대로 남았나」를 보는 것인데, 「다」 방식은 사람을 흰 바탕에 따로 그려 오려 붙이므로
#     인형 색이 남을 길이 없고, 넓은 배경판의 빨간 차·청록 간판·주황 벽돌이 인형 색과 색상이 같아 덩어리로 잡힘(헛걸림).
#  ② 머리 자리·크기·방향·팔은 사람 키 100픽셀 안팎에선 자세 인식이 관절을 못 찍어 「판단 못 함」만 늘어남.
# → 점경 컷(보이는 인형 무리 키가 화면 높이 30% 밑이고 발이 화면 안)은 인물 수와 발 자리만 본다.
#   합성 기록(qwen_edit 「흰바탕합성」)이 있으면 그것으로(사람별 덩어리 수 = 인형 수, 발 닿는 점이 바닥마스크 안), 없으면 자세 인식 사람 수(많으면 어긋남, 적으면 판단 못 함).
POINT_H = 0.30   # qwen_edit.POINT_MAX 와 같은 값

def is_point(chk, W=None, H=None):
    """검수 JSON → 점경 컷인가(보이는 인형 무리 키 < 화면 높이 30%, 모든 보이는 인형의 발이 화면 안)."""
    sx, sy, W, H, _LW = _scale(chk, W, H)
    tops, bots = [], []
    for pid, q in (chk.get("인물") or {}).items():
        if not ((q.get("화면점유") or 0) > 0.0005 or q.get("발화면안")): continue
        if not q.get("발화면안"): return False
        if q.get("머리꼭대기") and q.get("발"): tops.append(q["머리꼭대기"][1] * sy); bots.append(q["발"][1] * sy)
    return bool(tops) and (max(bots) - min(tops)) < POINT_H * H

def point_dolls(chk):
    """점경 컷에서 화면에 보이는 인형 id(작은 인형은 dolls_of 의 「화면점유 1%」 문턱에 못 미쳐 빠지므로 따로)."""
    return [pid for pid, q in (chk.get("인물") or {}).items() if q.get("발화면안") or (q.get("화면점유") or 0) > 0.0005]

def point_conform(dolls, drawn, W, H, comp=None):
    """점경 컷 따름 검사: 인물 수 · 발 자리만. dolls: 인형 id 목록(point_dolls) 또는 사전."""
    res = {"점경": True, "인물": {}, "어긋남": [], "판단못함": [], "경고": [], "짝": {}}
    n = len(dolls)
    placed = [r for r in ((comp or {}).get("인물") or {}).values() if str(r.get("맞춤", "")).startswith("발 닿는 점")]
    if comp and placed:
        ids = [pid for r in placed for pid in (r.get("인물") or [])]
        res["근거"] = "합성 기록(사람별 덩어리를 발 닿는 점에 붙임)"
        if len(ids) != n or set(ids) != set(dolls): res["어긋남"].append(f"전체:인물수(합성 {len(ids)} / 인형 {n})")
        res["인물수"] = f"{'따름' if len(ids) == n else '어긋남'}(합성 {len(ids)} · 인형 {n})"
        for r in placed:
            on = r.get("바닥판정")
            for pid in r.get("인물") or []:
                res["인물"][pid] = {"발": ("따름" if on == "바닥 위" else "어긋남" if on == "바닥 밖" else "판단 못 함") + f" {on or '-'}"}
                if on == "바닥 밖": res["어긋남"].append(f"{pid}:발(닿는 점이 바닥마스크 밖)")
                elif on != "바닥 위": res["판단못함"].append(f"{pid}:발")
    else:
        real = [p for p in drawn if len(p.get("점") or {}) >= 4]
        res["근거"] = "자세 인식 사람 수(합성 기록 없음)"
        res["인물수"] = f"인형 {n} · 그림 {len(real)}"
        if len(real) > n: res["어긋남"].append(f"전체:인물수(배치에 없는 사람 {len(real) - n}명)")
        elif len(real) < n: res["판단못함"].append("전체:인물수(작은 사람을 자세 인식이 다 못 찾음)")
        for pid in dolls: res["판단못함"].append(f"{pid}:발")
    res["판정"] = "어긋남" if res["어긋남"] else ("판단 못 함" if (res["판단못함"] and not res["인물"]) else "따름")
    res["다시"] = bool(res["어긋남"])
    return res


def check(dst, chk_path, layout=None, kps=None, xml=None, refs=None, crop=True, point=None, comp=None):
    """그린 직후 한 장: 자르기 → 따름 검사. 기록을 <id>.json 의 「화면맞춤」「따름」에 더하고 돌려줌.
    point: 점경 컷이면 참(없으면 검수 JSON 으로 판단 — is_point). comp: 흰 바탕 합성 기록(점경 컷의 인물 수·발 자리 근거)."""
    W, H = Image.open(dst).size
    chk0 = load_check(chk_path)
    if point is None: point = is_point(chk0, W, H)
    if point:
        if comp is None:
            try: comp = (json.load(open(dst[:-4] + ".json", encoding="utf-8")) or {}).get("흰바탕합성")
            except Exception: comp = None
        ppl = [] if comp else find_people(dst, kps, xml, save=dst[:-4] + "_자세.json")[0]
        cf = point_conform(point_dolls(chk0), ppl, W, H, comp)
        rec = {}
        try: rec = json.load(open(dst[:-4] + ".json", encoding="utf-8"))
        except Exception: pass
        rec["따름"] = dict(cf)
        with open(dst[:-4] + ".json", "w", encoding="utf-8") as f: json.dump(rec, f, ensure_ascii=False, indent=1)
        cf["화면맞춤"] = None
        return cf
    fr = fit(dst, chk_path, kps, xml, refs) if crop else None
    chk = load_check(chk_path)
    if fr is not None: ppl = fr.pop("사람", [])
    else: ppl, _ = find_people(dst, kps, xml, save=dst[:-4] + "_자세.json")
    arr = np.asarray(Image.open(dst).convert("RGB"))
    lay = layout or (chk.get("파일") or {}).get("배치")
    la = np.asarray(Image.open(lay).convert("RGB")) if (lay and os.path.exists(lay)) else None
    has_j = bool(chk.get("관절"))
    if any(p.get("점") for p in ppl):
        cf = conform(dolls_of(chk, W, H), ppl, W, H, arr, la, refs, fr)
        if not has_j: cf["주의"] = "검수 JSON 에 관절 칸 없음(옛 scene3d) — 팔·방향·앉음은 판단 못 함"
    else:
        why = (fr or {}).get("찾기") or ""
        if not ppl: why = "관절을 못 찾음(" + why + ")"
        else: why = "머리만 찾고 관절은 못 찾음(" + why + ") — 얼굴 틀 머리는 거칠어 따름 검사에 안 씀"
        cf = {"판정": "판단 못 함", "다시": bool(fr and fr.get("다시")), "까닭": why,
              "어긋남": (["전체:화면크기(" + fr["상태"] + ")"] if fr and fr.get("다시") else [])}
    cf["사람점"] = [{"점": {str(k): [round(v[0], 1), round(v[1], 1)] for k, v in (p.get("점") or {}).items()}} for p in ppl]
    rec = {}
    try: rec = json.load(open(dst[:-4] + ".json", encoding="utf-8"))
    except Exception: pass
    if fr is not None: rec["화면맞춤"] = fr
    rec["따름"] = dict(cf)   # 「사람점」「짝」은 덧칠 가림(keep_mask)에 씀
    with open(dst[:-4] + ".json", "w", encoding="utf-8") as f: json.dump(rec, f, ensure_ascii=False, indent=1)
    cf["화면맞춤"] = fr
    return cf


def keep_mask(cf, who, W, H, out_png, grow=0.9):
    """덧칠에서 빼야 할 인물(예: 새댁) 자리 가림 그림(흰색 = 원본 유지). 따름 검사가 짝지은 그 사람의 관절 점 둘레 + 머리 원을 넉넉히.
    짝·점이 없으면 None(→ 덧칠하지 않음)."""
    pts_all = cf.get("사람점") or []; m = cf.get("짝") or {}
    im = Image.new("L", (W, H), 0); d = ImageDraw.Draw(im); n = 0
    for w in who:
        if w not in m or m[w] >= len(pts_all): return None
        P = {int(k): v for k, v in pts_all[m[w]]["점"].items()}
        if len(P) < 4: return None
        h = head_of({"점": {k: (v[0], v[1], 1.0) for k, v in P.items()}})
        size = h["크기"] if h else 0.18 * H
        r = grow * size
        xy = np.array(list(P.values()))
        x0, y0 = xy.min(0) - r; x1, y1 = xy.max(0) + r
        d.rounded_rectangle([x0, y0, x1, y1], radius=int(r), fill=255)
        if h: d.ellipse([h["x"] - 0.85 * size, h["y"] - 0.85 * size, h["x"] + 0.85 * size, h["y"] + 0.85 * size], fill=255)
        n += 1
    if not n: return None
    im = im.filter(ImageFilter.GaussianBlur(12)); im.save(out_png)
    return out_png


# ───────────────────────── 자체 검사 ─────────────────────────
def _fake_drawn(doll, W, H, jitter=0.0, seed=0):
    rng = np.random.default_rng(seed)
    P = {k: (v[0] + rng.normal(0, jitter), v[1] + rng.normal(0, jitter), 1.0) for k, v in doll["점"].items() if _inside(v, W, H)}
    return {"점": P, "얼굴": None}


def self_test(chk_path=None):
    ok = True
    def must(c, msg):
        nonlocal ok
        print(("  통과 " if c else "  실패 ") + msg)
        ok = ok and c
    W, H = 832, 1248
    # 자르기 계산
    t = {"x": 349.6, "y": 524.3, "크기": 516.0}
    r = plan_crop(t, {"x": 262.0, "y": 396.0, "크기": 363.0}, W, H); must(r["상태"] == "자름" and 1.4 < r["확대"] < 1.45, f"자르기 1.42배 {r}")
    x0, y0, x1, y1 = r["자름"]; s = W / (x1 - x0)
    must(abs((262 - x0) * s - 349.6) < 2 and abs((396 - y0) * s - 524.3) < 2, "자른 뒤 머리 자리가 배치와 같음")
    must(plan_crop(t, {"x": 400, "y": 300, "크기": 250}, W, H)["상태"].startswith("다시"), "2배 넘으면 다시 그리기")
    must(plan_crop(t, {"x": 350, "y": 520, "크기": 500}, W, H)["상태"].startswith("맞음"), "크기 같으면 자르지 않음")
    must(plan_crop(t, {"x": 350, "y": 520, "크기": 50}, W, H, trusted=False)["상태"].startswith("못 찾음"), "얼굴 틀 엉뚱한 크기는 못 찾음")
    # 오픈포즈 읽기(정규화·픽셀 둘 다)
    js = {"canvas_width": 416, "canvas_height": 624, "people": [{"pose_keypoints_2d": [100, 100, 1] + [0, 0, 0] * 17}]}
    must(abs(parse_kps(js, W, H)[0]["점"][0][0] - 200) < 1e-6, "자세 파일 좌표 되키움")
    js2 = {"people": [{"pose_keypoints_2d": [0.5, 0.5, 1] + [0, 0, 0] * 17}]}
    must(abs(parse_kps(js2, W, H)[0]["점"][0][1] - 624) < 1e-6, "정규화 좌표")
    # 따름 검사: 관절 있는 검수 JSON 으로
    if chk_path and os.path.exists(chk_path):
        chk = load_check(chk_path); W, H = screen_of(chk); dolls = dolls_of(chk, W, H)   # 그 배치 크기로 그린 셈
        dolls = {k: d for k, d in dolls.items() if sum(_inside(v, W, H) for v in d["점"].values()) >= 4}   # 시험용: 화면에 몸이 보이는 인형만
        if chk.get("관절") and dolls:
            same = [_fake_drawn(d, W, H, 3.0, i) for i, d in enumerate(dolls.values())]
            for p, d in zip(same, dolls.values()):   # 얼굴 점이 없으니 머리는 인형 값 그대로 줌
                if d["머리"]: p["머리"] = dict(d["머리"], 근거="시험")
            c = conform(dolls, same, W, H); must(c["판정"] == "따름", f"인형 그대로면 따름 {c['어긋남']} 인식률 {c['관절인식률']}")
            bent = json.loads(json.dumps([{"점": {k: list(v) for k, v in p["점"].items()}, "머리": p.get("머리")} for p in same]))
            for p in bent:
                P = {int(k): tuple(v) for k, v in p["점"].items()}
                if 2 in P and 3 in P:   # 오른팔을 반대로(든 팔이면 내리고, 내린 팔이면 머리 위로)
                    up = P[3][1] < P[2][1]; dy = 1 if up else -1
                    P[3] = (P[2][0] + 30, P[2][1] + dy * 200, 1.0); P[4] = (P[2][0] + 40, P[2][1] + dy * 380, 1.0)
                p["점"] = P
            c2 = conform(dolls, bent, W, H)
            if any(all(k in d["점"] and _inside(d["점"][k], W, H) for k in (2, 3)) for d in dolls.values()):
                must(c2["판정"] == "어긋남" and any("팔" in x for x in c2["어긋남"]), f"팔 바꾸면 어긋남 {c2['어긋남'][:2]}")
            else: print("  (팔이 화면 밖인 장 — 팔 시험 건너뜀)", c2["인물"])
            extra = same + [{"점": {0: (2000, 300, 1), 1: (2000, 400, 1), 2: (1950, 410, 1), 5: (2050, 410, 1), 14: (1990, 290, 1)}, "얼굴": None}]   # 짝짓기에서 늘 꼴찌가 되게 멀리
            c3 = conform(dolls, extra, W, H); must(any("배치에 없는 사람" in x for x in c3["어긋남"]), "사람이 하나 더 생기면 어긋남")
            feet = json.loads(json.dumps([{"점": {k: list(v) for k, v in p["점"].items()}, "머리": p.get("머리")} for p in same]))
            for p, d in zip(feet, dolls.values()):
                P = {int(k): tuple(v) for k, v in p["점"].items()}
                if not d["발보임"]: P[10] = (0.36 * W, 0.945 * H, 1.0)   # 화면 아래 끝 근처(832×1248 이면 300, 1180)
                p["점"] = P
            c4 = conform(dolls, feet, W, H)
            must(any("발" in x for x in c4["어긋남"]) or all(d["발보임"] for d in dolls.values()), "배치엔 발이 없는데 그림에 발이 나오면 어긋남")
        else: print("  (관절 칸 없는 검수 JSON — 따름 검사 시험 건너뜀)")
        W, H = 832, 1248
    # 화면 크기: 「화면」 칸 읽기 · 옛 JSON 기본값 · 4:3 배치를 완성 크기(1440×1080)로 늘려 견주기
    must(screen_of({}) == (832, 1248) and screen_of({"화면": [1152, 864]}) == (1152, 864), "검수 JSON 화면 크기 읽기(없으면 832x1248)")
    c43 = {"화면": [1152, 864], "인물": {"sae": {"머리가운데": [700.0, 300.0], "머리폭비율": 0.375, "화면점유": 0.1}},
           "관절": {"sae": {"점": {"0": [700, 330], "1": [700, 420], "10": [690, 1000]}, "앉음": False}}}
    h1 = doll_heads(c43); must(abs(h1["sae"]["x"] - 700) < 1e-6 and abs(h1["sae"]["크기"] - 432) < 1e-6, f"4:3 배치 그대로 {h1}")
    h2 = doll_heads(c43, 1440, 1080); must(abs(h2["sae"]["x"] - 875) < 1e-6 and abs(h2["sae"]["y"] - 375) < 1e-6 and abs(h2["sae"]["크기"] - 540) < 1e-6, f"1440x1080 으로 늘림 {h2}")
    d2 = dolls_of(c43, 1440, 1080)["sae"]; must(abs(d2["점"][1][0] - 875) < 1e-6 and d2["발보임"] is False and abs(d2["머리폭"] - 540) < 1e-6, f"관절·발 늘림 {d2}")
    must(main_target({"인물": {"a": {"머리가운데": [900, 300], "머리폭비율": 0.4}}}, 832, 1248)[0] is None, "옛 JSON: 832 밖 머리는 화면 밖")
    must(main_target(dict(c43), 1152, 864)[0] == "sae", "4:3: 가로 700 머리는 화면 안(옛 832 기준이면 놓침)")
    t43 = h1["sae"]; r43 = plan_crop(t43, {"x": 600.0, "y": 280.0, "크기": 300.0}, 1152, 864)
    must(r43["상태"] == "자름" and abs(r43["자름"][2] - r43["자름"][0] - 1152 / 1.44) < 1 and abs(r43["자름"][3] - r43["자름"][1] - 864 / 1.44) < 1, f"4:3 자르기 비율 유지 {r43}")
    # 2026-11-30 4:3 시험 「판단 못 함 · 화면 못 찾음 확대 None」 재현과 고침
    js3 = {"people": [{"pose_keypoints_2d": [0.5, 0.2, 1] + [0.5, 1.12, 1] + [0, 0, 0] * 16}]}   # 가까운 컷: 몸 점이 화면 아래로 조금 넘침(정규화 1.12)
    must(abs(parse_kps(js3, W, H)[0]["점"][0][0] - 416) < 1e-6, "정규화 좌표에 화면 밖 점(1.12)이 섞여도 픽셀로 잘못 읽지 않음")
    real = globals()["detect_dwpose"], globals()["detect_cascade"]
    tmp = os.path.join(tempfile.gettempdir(), "jjfit_시험"); os.makedirs(tmp, exist_ok=True)
    img = os.path.join(tmp, "c03b_43.png"); Image.new("RGB", (1152, 864), (200, 180, 170)).save(img)
    face = {0: (600.0, 330.0, 1.0), 1: (560.0, 700.0, 1.0), 14: (640.0, 300.0, 1.0), 15: (560.0, 300.0, 1.0), 16: (520.0, 320.0, 1.0)}
    calls = []
    def fake_dw(path, save=None):
        calls.append(os.path.basename(path)); w, h = Image.open(path).size
        if w == 1152: return [], "DWPose"                                   # 꽉 찬 얼굴 근접: 사람 0명
        p = (w - 1152) // 2; return [{"점": {k: (v[0] + p, v[1] + p, 1.0) for k, v in face.items()}, "얼굴": None}], "DWPose"
    globals()["detect_dwpose"] = fake_dw; globals()["detect_cascade"] = lambda *a, **k: (None, "얼굴 틀 파일 없음")
    try:
        ppl, why = find_people(img)
        must(len(calls) == 2 and calls[1].endswith("_여백.png") and len(ppl) == 1 and abs(ppl[0]["점"][0][0] - 600) < 1e-6 and abs(ppl[0]["점"][1][1] - 700) < 1e-6,
             f"DWPose 0명 → 흰 여백 사본으로 다시 찾고 좌표를 원래 그림으로 되돌림 ({why})")
        must("DWPose 0명" in why and "여백 DWPose 1명" in why, "찾기 까닭에 두 단계가 다 남음")
        globals()["detect_dwpose"] = lambda path, save=None: (None, "자세 인식 실패(메모리 비우고 다시 해도) CUDA out of memory")
        chk = {"화면": [1152, 864], "인물": {"sae": {"머리가운데": [575.9, 363.1], "머리폭비율": 0.375, "화면점유": 0.3}}, "관절": {"sae": {"점": {"0": [580, 380], "1": [560, 760]}, "앉음": False}}}
        cp = os.path.join(tmp, "c03b_43_검수.json"); json.dump(chk, open(cp, "w", encoding="utf-8"), ensure_ascii=False)
        dst = os.path.join(tmp, "c03b_43.png")
        for f in (dst[:-4] + ".json", dst[:-4] + "_원본.png"):
            if os.path.exists(f): os.remove(f)
        cf = check(dst, cp)
        fr = cf.get("화면맞춤") or {}
        must(cf["판정"] == "판단 못 함" and "CUDA out of memory" in cf["까닭"] and "CUDA out of memory" in fr.get("상태", ""),
             f"사람을 끝내 못 찾으면 까닭(자세 인식 실패 내용)을 지우지 않고 남김: {fr.get('상태')}")
        globals()["detect_dwpose"] = fake_dw
        os.remove(dst[:-4] + ".json")
        cf2 = check(dst, cp)
        must(cf2["판정"] != "판단 못 함" and (cf2.get("화면맞춤") or {}).get("확대") is not None, f"여백 다시 찾기로 머리를 세면 화면 맞춤·따름 판정이 나옴 ({cf2['판정']}, 확대 {(cf2.get('화면맞춤') or {}).get('확대')})")
    finally:
        globals()["detect_dwpose"], globals()["detect_cascade"] = real
    pi, pp = pad_image(img); must(Image.open(pi).size == (1152 + 2 * pp, 864 + 2 * pp) and pp == round(1152 * PAD), "여백 사본 크기")
    sp = shift_people([{"점": {0: (pp + 10.0, pp + 20.0, 1.0)}, "얼굴": None, "머리": {"x": pp + 5.0, "y": pp + 6.0, "크기": 50.0}}], pp, pp)[0]
    must(sp["점"][0][:2] == (10.0, 20.0) and sp["머리"]["x"] == 5.0, "여백 좌표 되돌림")
    kp = people_to_kps(sp and [sp], 1152, 864); back = parse_kps(kp, 1152, 864)
    must(abs(back[0]["점"][0][0] - 10) < 1e-6, "여백에서 찾은 사람을 자세 파일로 남겨도 다시 읽힘")
    # 2026-12-01 돌아선 몸의 팔 좌우(0230 k12e): 인형은 먼 쪽 팔로, 그림은 가까운 쪽 팔로 휴대폰을 내밂 → 같은 동작
    Dt = {1: (300, 300), 2: (265, 310), 5: (335, 310), 3: (330, 312), 4: (400, 312), 6: (338, 380), 7: (342, 440)}
    Pt = {1: (300, 300), 2: (265, 310), 5: (335, 310), 3: (262, 380), 4: (258, 440), 6: (405, 312), 7: (470, 312)}
    ac = arm_check(Dt, Pt, 100.0, 100.0, W, H); must(ac and not ac[0] and ac[2], f"돌아선 몸(어깨 폭 0.7): 팔 좌우를 바꿔 짝지으면 따름 {ac}")
    Df = {**Dt, 2: (220, 310), 5: (380, 310)}; Pf = {**Pt, 2: (220, 310), 5: (380, 310)}
    af = arm_check(Df, Pf, 100.0, 100.0, W, H); must(af and af[0] and not af[2], f"정면이 뚜렷한 몸(어깨 폭 1.6): 팔을 바꿔 든 것은 그대로 어긋남 {af}")
    # 2026-12-01 0330 k12e 재현: 몸 앞을 가로질러 휴대폰을 내민 팔 — 그림의 팔꿈치가 소매 속이라 아래로 찍혀 윗팔 각도만 62도 차, 손목(휴대폰) 자리는 같음
    Dk = {1: (323.9, 303.2), 2: (236.9, 334.8), 3: (365.8, 337.6), 4: (493.7, 324.2), 5: (400.6, 321.7), 6: (378.1, 419.1), 7: (410.4, 520.1)}
    Pk = dict(Dk); Pk[3] = (236.9 + 129 * math.cos(math.radians(63)), 334.8 + 129 * math.sin(math.radians(63))); Pk[4] = (480.0, 335.0)
    ak = arm_check(Dk, Pk, 206.0, 206.0, 1152, 864)
    must(ak and not ak[0] and ak[3] and "손목은 인형 손 자리" in ak[3][0], f"0330 k12e: 윗팔 각도만 다르고 손목 자리가 같으면 통과 + 경고 {ak}")
    Ph = dict(Dk); Ph[3] = (240.0, 440.0); Ph[4] = (245.0, 540.0)   # 휴대폰 든 팔을 내려 버린 그림 — 손목이 멂, 두 마디가 어긋남
    ah = arm_check(Dk, Ph, 206.0, 206.0, 1152, 864)
    must(ah and ah[0], f"0330 k12e: 내밀어야 할 팔을 내려뜨리면 그대로 어긋남 {ah}")
    Ps = dict(Dk); Ps[3] = (300.0, 335.0)   # 윗팔이 원근으로 짧게 보이는 그림(화면 길이 0.31 머리) — 각도는 견주지 않음
    as_ = arm_check(Dk, Ps, 206.0, 206.0, 1152, 864)
    must(as_ and not as_[0], f"원근으로 짧아진 마디는 각도를 견주지 않음 {as_}")
    # 가림 그림
    cf = {"짝": {"sae": 0}, "사람점": [{"점": {"0": [300, 400], "1": [300, 520], "2": [220, 540], "5": [380, 540], "14": [280, 380], "15": [320, 380]}}]}
    p = keep_mask(cf, ["sae"], W, H, "/tmp/_가림시험.png"); a = np.asarray(Image.open(p))
    must(a[450, 300] > 200 and a[100, 800] < 10, "가림 그림: 새댁 자리는 흰색, 먼 곳은 검정")
    must(keep_mask(cf, ["sin"], W, H, "/tmp/_x.png") is None, "짝 없는 인물은 가림 못 만듦 → None")
    # 2026-12-01 점경 컷: 인물 수·발 자리만(인형 색 덩어리·머리·팔 안 봄)
    cpt = {"화면": [1152, 864], "인물": {"sae": {"머리꼭대기": [500, 600], "발": [500, 690], "발화면안": True, "화면점유": 0.004},
                                       "sin": {"머리꼭대기": [560, 595], "발": [560, 692], "발화면안": True, "화면점유": 0.004}},
           "관절": {"sae": {"점": {"0": [500, 610], "10": [500, 688]}}, "sin": {"점": {"0": [560, 605], "10": [560, 690]}}}}
    cbig = {"화면": [1152, 864], "인물": {"sae": {"머리꼭대기": [500, 100], "발": [500, 800], "발화면안": True, "화면점유": 0.1}}}
    must(is_point(cpt) and not is_point(cbig) and not is_point({"화면": [1152, 864], "인물": {"sae": {"머리꼭대기": [500, 600], "발": [500, 900], "발화면안": False}}}),
         "점경 컷 판별: 무리 키 11% · 발 화면 안이면 점경, 큰 사람·발 화면 밖은 아님")
    dl = point_dolls(cpt)
    comp = {"인물": {"sae": {"인물": ["sae"], "맞춤": "발 닿는 점 · 사람별", "바닥판정": "바닥 위"}, "sin": {"인물": ["sin"], "맞춤": "발 닿는 점 · 사람별", "바닥판정": "바닥 위"}}}
    pc = point_conform(dl, [], 1152, 864, comp)
    must(pc["판정"] == "따름" and not pc["다시"], f"점경: 합성 2명·발 바닥 위면 따름(인형 색 덩어리 안 봄) {pc}")
    comp2 = {"인물": {"sae": dict(comp["인물"]["sae"], 바닥판정="바닥 밖")}}
    pc2 = point_conform(dl, [], 1152, 864, comp2)
    must(pc2["다시"] and any("인물수" in x for x in pc2["어긋남"]) and any("sae:발" in x for x in pc2["어긋남"]), f"점경: 한 명 빠짐·발 바닥 밖은 어긋남 {pc2['어긋남']}")
    p3 = point_conform(dl, [{"점": {i: (1, 1, 1) for i in range(5)}}], 1152, 864, None)
    must(p3["판정"] == "판단 못 함" and not p3["다시"], f"점경: 합성 기록 없고 자세 인식이 덜 찾으면 판단 못 함(다시 그리지 않음) {p3}")
    print("자체 검사", "통과" if ok else "실패")
    return ok


def _arg(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else default


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "자체검사"
    if cmd == "자체검사": sys.exit(0 if self_test(_arg("--검수")) else 1)
    if cmd == "자르기":
        img, chk, out = sys.argv[2], sys.argv[3], sys.argv[4]
        os.makedirs(out, exist_ok=True); dst = os.path.join(out, os.path.basename(img))
        if not os.path.exists(dst[:-4] + "_원본.png"): shutil.copyfile(img, dst)
        r = fit(dst, chk, _arg("--점"), _arg("--얼굴틀")); r.pop("사람", None)
        with open(dst[:-4] + "_자르기.json", "w", encoding="utf-8") as f: json.dump(r, f, ensure_ascii=False, indent=1)
        print(json.dumps(r, ensure_ascii=False, indent=1))
    elif cmd == "따름":
        r = check(sys.argv[2], sys.argv[3], _arg("--배치"), _arg("--점"), crop=False); r.pop("사람점", None)
        print(json.dumps(r, ensure_ascii=False, indent=1))
