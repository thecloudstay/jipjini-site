# -*- coding: utf-8 -*-
r"""입체 배치(3D 콘티) — 열쇠 그림 한 장의 방·인물·가구·카메라를 계산으로 세워 「이 구도대로」 따라 그릴 안내 그림을 만든다.

2026-11-30 대표 「3D 미리 작업 후 2D 씌우기」: 순서는 뼈대 → 3D 입체 → 2D.
글 지시만으로 그리면 전신 일색·정면 시선·원근 어긋남·공중에 뜸이 생긴다. 넷 다 입체 배치에서 기하로 정해지는 것이라 여기서 먼저 정한다.
 - 인물: doll3d.skeleton(4.5등신 마디 길이) 그대로, 같은 바닥면(발바닥 높이 0)에 여럿 세움. 키는 사람마다(남자 조금 크게)
 - 머리: 「시선」 대상(인물·가구·카메라·좌표)을 향해 돌림(몸 기준 좌우 80도·위아래 40도까지)
 - 카메라: 화면 크기(전신·무릎·허리·가슴·얼굴·아주 가까이·끼워 넣기)와 각도(눈높이·올려보기·내려보기·바로 위·기울임·어깨 너머·뒷모습·옆)로
   자리·높이·화각을 계산(인물 키 기준 화면 비율로 거리를 풀어 냄). 원근 투영
 - 화면 크기(2026-11-30 대표 「본편 4:3, 쇼츠는 본편에서 세로로 잘라 씀」): 배치 파일 「공통」 또는 장마다 "화면": [가로, 세로].
   없으면 옛 세로 832×1248. 본편 열쇠 그림 권장 1152×864(4:3). 머리 크기 기준은 화면의 짧은 변(세로 화면=가로, 가로 화면=세로).
   검수 JSON 에 「화면」과 쇼츠(9:16) 세로 자르기 안전 여부(「쇼츠안전」「쇼츠자르기중심x」)를 적는다
 - 방: 바닥 격자·벽·문(높이 2.1)·창·가구 상자를 같은 카메라로(지평선 = 카메라 높이)
 - 내놓는 것(장마다): <id>_배치.png(인물마다 다른 단색 덩어리 + 바닥 격자 + 가구 상자), <id>_깊이.png, <id>_뼈대.png(여러 인물 오픈포즈),
   <id>_검수.json(머리 꼭대기·발 위치, 키 비율, 발이 화면 안인지, 지평선 높이, 시선 각도, 자체 검사 결과). 묶음엔 모음표.png 와 검수_전체.json
블렌더 없이 넘파이·필로우 계산만으로.

  python scene3d.py <배치 목록.json> <출력 폴더>
  python scene3d.py --자체검사

배치 목록: 장 하나(dict) · 장 목록(list) · {"공통": {...}, "장": [...]} (공통의 방·가구·인물을 장마다 덮어 씀, 인물은 「누구」로 합침).
좌표: 방 바닥 왼쪽 앞 구석이 원점, 「자리」 [가로 x, 세로 y](미터), 높이 z. 방향·방위는 나침반식(0 = +세로 쪽, 90 = +가로 쪽).
카메라 「방위」 = 대상에서 본 카메라가 있는 쪽.
"""
import json, math, os, sys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import doll3d as D
import pose45 as P

DEFAULT_SCREEN = (832, 1248)   # 옛 세로 화면(「화면」 없는 배치 파일·옛 검수 JSON 의 기준)
SCREEN_43 = (1152, 864)         # 본편 4:3 열쇠 그림 권장(약 100만 화소, 32의 배수)
W, H = DEFAULT_SCREEN           # 지금 장의 화면 — run_shot 이 장마다 set_screen 으로 바꾼다

def screen_of(shot):
    """장(공통이 합쳐진 뒤)의 「화면」 [가로, 세로] → (가로, 세로). 없으면 옛 값. 이상한 값은 ValueError."""
    s = shot.get("화면") if isinstance(shot, dict) else None
    if not s: return DEFAULT_SCREEN
    w, h = int(s[0]), int(s[1])
    if not (256 <= w <= 2048 and 256 <= h <= 2048): raise ValueError(f"화면 크기 {w}x{h} — 256~2048 사이여야 함")
    return w, h

def set_screen(wh):
    global W, H
    W, H = int(wh[0]), int(wh[1])

def short_side(): return min(W, H)
UP = np.array([0.0, 0.0, 1.0])
NEAR = 0.04
KEY = {"sae": {"키": 1.58, "색": (232, 92, 64)}, "sin": {"키": 1.70, "색": (52, 104, 214)},
       "엄마": {"키": 1.55, "색": (150, 78, 200)}, "통장": {"키": 0.30, "색": (150, 205, 150)},
       # 조연·단역 인형 색(2026-12-01 무대 감독 — art/인물/<id>.json 설정 가안 기준, 주연 넷·서로 끼리 안 겹치게). 키는 설정 등신과 나이로 어림
       "broker": {"키": 1.68, "색": (128, 92, 56)}, "guard": {"키": 1.68, "색": (84, 104, 64)}, "builder": {"키": 1.72, "색": (214, 120, 36)},
       "banjang": {"키": 1.56, "색": (222, 120, 168)}, "teller": {"키": 1.62, "색": (36, 140, 150)}, "grandpa": {"키": 1.62, "색": (150, 146, 120)},
       "kid": {"키": 1.10, "색": (240, 210, 40)}, "ajeossi": {"키": 1.72, "색": (196, 196, 184)}, "youngmom": {"키": 1.60, "색": (110, 186, 232)},
       "delivery": {"키": 1.72, "색": (170, 36, 44)}, "seller": {"키": 1.50, "색": (112, 78, 134)}}   # 인물마다 정해진 인형 색(보라=엄마). 순서로 색이 바뀌지 않게   # 기본 키(미터)·색. 다른 인물은 「키」「성별」로
PALETTE = [(232, 92, 64), (52, 104, 214), (52, 168, 92), (150, 78, 200), (232, 168, 36), (30, 170, 180)]
HEIGHT = {"남": 1.70, "여": 1.58, "아이": 1.15}

# 화면 크기: (방식, 값들, 세로 화각)
#  세로: 머리 꼭대기를 위 비율 자리에, 자르는 곳(발바닥·무릎·엉덩이·가슴)을 아래 비율 자리에
#  머리폭: 머리 가로 폭이 화면 너비의 몇 배, 머리 가운데 세로 자리
#  폭: 끼워 넣기 — 대상 점 둘레 실제 폭(미터)
SIZES = {
    "원경": ("세로", (0.50, "발", 0.86), 50), "전신": ("세로", (0.10, "발", 0.90), 46), "무릎": ("세로", (0.09, "무릎", 0.97), 42),
    "허리": ("세로", (0.09, "엉덩이", 0.97), 40), "가슴": ("세로", (0.10, "가슴", 0.97), 36),
    "얼굴": ("머리폭", (0.62, 0.42), 30), "아주 가까이": ("머리폭", (1.00, 0.46), 26), "끼워 넣기": ("폭", (0.45,), 34),
}
# 가로 화면(가로 > 세로)에서만 바꾸는 값: 얼굴 근접 머리 폭을 짧은 변의 0.62 → 0.50.
#  까닭: 4:3 에서 쇼츠(9:16)로 자르는 띠 너비가 세로×0.5625(864 기준 486px)라, 0.62(536px)면 얼굴이 띠보다 넓어 쇼츠에서 늘 잘림.
#  0.50(432px)이면 띠 안에 들어가고, 화면 높이의 절반을 머리가 차지해 근접 느낌은 그대로. 「아주 가까이」는 일부러 꽉 채우는 장이라 그대로.
SIZES_WIDE = {"얼굴": ("머리폭", (0.55, 0.42), 30)}
NEED_HEAD = {"얼굴": 0.5, "아주 가까이": 0.9}; NEED_HEAD_WIDE = {"얼굴": 0.50, "아주 가까이": 0.9}
def size_spec(size): return SIZES_WIDE[size] if (W > H and size in SIZES_WIDE) else SIZES[size]
SIZE_ALIAS = {"초근접": "아주 가까이", "아주가까이": "아주 가까이", "근접": "얼굴", "끼워넣기": "끼워 넣기", "인서트": "끼워 넣기", "풀샷": "전신", "상반신": "허리"}
# 각도: (올려다/내려다 각(도) — 대상 기준 카메라 높낮이, 기울임(도))
ANGLES = {"눈높이": (0, 0), "올려보기": (-22, 0), "내려보기": (32, 0), "바로 위": (89, 0), "기울임": (0, 13), "어깨 너머": (0, 0),
          "뒷모습": (6, 0), "옆": (0, 0), "반측면": (0, 0)}
ANGLE_ALIAS = {"바로위": "바로 위", "어깨너머": "어깨 너머", "옆모습": "옆", "뒤": "뒷모습", "정면": "눈높이"}

# ───────────────────────── 기록·잠금 ─────────────────────────
_LOG = None
def log(*a):
    s = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(x) for x in a)
    print(s, flush=True)
    if _LOG:
        try:
            with open(_LOG, "a", encoding="utf-8") as f: f.write(s + "\n")
        except Exception: pass

class Lock:
    """같은 출력 폴더에 두 번 동시에 돌지 않게. 2시간 넘은 잠금은 죽은 것으로 보고 치움."""
    def __init__(self, folder): self.p = os.path.join(folder, ".scene3d.lock"); self.fd = None
    def __enter__(self):
        if os.path.exists(self.p) and time.time() - os.path.getmtime(self.p) > 7200: os.remove(self.p)
        self.fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(self.fd, str(os.getpid()).encode()); return self
    def __exit__(self, *a):
        os.close(self.fd)
        try: os.remove(self.p)
        except Exception: pass

# ───────────────────────── 작은 셈 ─────────────────────────
def nrm(v):
    v = np.asarray(v, float); n = np.linalg.norm(v); return v / n if n > 1e-12 else v
def compass(deg):
    a = math.radians(deg); return np.array([math.sin(a), math.cos(a), 0.0])
def ang(u, v):
    return math.degrees(math.acos(float(np.clip(np.dot(nrm(u), nrm(v)), -1, 1))))
def deg_of(v):
    return math.degrees(math.atan2(v[0], v[1])) % 360

# ───────────────────────── 자세 ─────────────────────────
# 몸 기준 방향(왼쪽 +x, 위 +y, 앞 +z). 길이는 doll3d.skeleton 이 4.5등신 길이로 다시 입힌다
STAND = {"rua": (-0.12, -1, 0.02), "rfa": (-0.05, -1, 0.15), "lua": (0.12, -1, 0.02), "lfa": (0.05, -1, 0.15),
         "rth": (-0.02, -1, 0), "rsh": (0, -1, 0), "lth": (0.02, -1, 0), "lsh": (0, -1, 0), "spine": (0, -1, 0), "neck": (0, 1, 0)}
POSE3 = {
    "서기": {},
    "한팔들기": {"rua": (-0.35, 1, 0.15), "rfa": (-0.1, 1, 0.25)},
    "두팔들기": {"rua": (-0.45, 1, 0.1), "rfa": (-0.25, 1, 0.1), "lua": (0.45, 1, 0.1), "lfa": (0.25, 1, 0.1)},
    "손내밀기": {"rua": (-0.05, -0.35, 1), "rfa": (0.05, -0.1, 1), "lua": (0.05, -0.35, 1), "lfa": (-0.05, -0.1, 1)},
    "두손모으기": {"rua": (0.15, -1, 0.35), "rfa": (0.7, 0.3, 0.6), "lua": (-0.15, -1, 0.35), "lfa": (-0.7, 0.3, 0.6)},
    "허리손": {"rua": (-0.7, -0.7, -0.1), "rfa": (0.6, -0.5, 0.2), "lua": (0.7, -0.7, -0.1), "lfa": (-0.6, -0.5, 0.2)},
    "걷기": {"rth": (0, -1, 0.35), "rsh": (0, -1, -0.05), "lth": (0, -1, -0.3), "lsh": (0, -1, -0.45),
             "rua": (-0.1, -1, -0.3), "lua": (0.1, -1, 0.3)},
    "고개숙이기": {"neck": (0, 1, 0.45), "spine": (0, -1, -0.08)},
    "엎드림": {"rth": (0, -0.08, 1), "rsh": (0, -1, 0.05), "lth": (0, -0.08, 1), "lsh": (0, -1, 0.05),   # 앉아서 상체를 식탁 쪽으로 숙여 팔 위에 엎드림(잠든 뒷모습)
             "spine": (0, -1, -1.9), "neck": (0, 1, 0.9),
             "rua": (-0.25, -0.45, 1), "rfa": (0.35, -0.1, 1), "lua": (0.25, -0.45, 1), "lfa": (-0.35, -0.1, 1)},
    "앉기": {"rth": (0, -0.08, 1), "rsh": (0, -1, 0.05), "lth": (0, -0.08, 1), "lsh": (0, -1, 0.05),
             "rua": (-0.1, -1, 0.25), "rfa": (0.1, -0.3, 1), "lua": (0.1, -1, 0.25), "lfa": (-0.1, -0.3, 1)},
}
SITTING = {"앉기", "엎드림", "앉기_45", "차마시기_45"}
FRONT2D = {0: None}
SIDE2D = {"옆걷기_45", "달리기_45"}
FULL = {(2, 3): P.UARM, (3, 4): P.FARM, (5, 6): P.UARM, (6, 7): P.FARM, (8, 9): P.THIGH, (9, 10): P.SHIN, (11, 12): P.THIGH, (12, 13): P.SHIN}

def _pw_from_dirs(d):
    g = dict(STAND); g.update({k: v for k, v in d.items() if k in STAND})
    v = {k: nrm(x) for k, x in g.items()}
    pw = {"Neck1": np.zeros(3), "Head": v["neck"]}
    hipm = v["spine"]
    pw["RightUpLeg"] = hipm + np.array([-0.1, 0, 0]); pw["LeftUpLeg"] = hipm + np.array([0.1, 0, 0])
    pw["RightArm"] = np.array([-0.2, -0.05, 0]); pw["LeftArm"] = np.array([0.2, -0.05, 0])
    for side, s in (("Right", "r"), ("Left", "l")):
        pw[side + "ForeArm"] = pw[side + "Arm"] + v[s + "ua"]; pw[side + "Hand"] = pw[side + "ForeArm"] + v[s + "fa"]
        pw[side + "Leg"] = pw[side + "UpLeg"] + v[s + "th"]; pw[side + "Foot"] = pw[side + "Leg"] + v[s + "sh"]
    return pw

def _dirs_from_2d(name, k):
    """pose45 의 2D 자세 → 3D 방향. 앞에서 본 그림에서 짧아진 뼈는 그만큼 앞(+z)으로 나온 것으로 본다."""
    side = name in SIDE2D
    def d3(a, b, full):
        dx, dy = k[b][0] - k[a][0], k[b][1] - k[a][1]; l2 = math.hypot(dx, dy)
        fz = math.sqrt(max(full * full - l2 * l2, 0)) if full else 0.0
        if side: return (0.0, -dy, dx)
        return (dx, -dy, fz)
    out = {"rua": d3(2, 3, P.UARM), "rfa": d3(3, 4, P.FARM), "lua": d3(5, 6, P.UARM), "lfa": d3(6, 7, P.FARM),
           "rth": d3(8, 9, P.THIGH), "rsh": d3(9, 10, P.SHIN), "lth": d3(11, 12, P.THIGH), "lsh": d3(12, 13, P.SHIN)}
    hm = ((k[8][0] + k[11][0]) / 2, (k[8][1] + k[11][1]) / 2)
    out["spine"] = (0.0, -(hm[1] - k[1][1]), hm[0] - k[1][0]) if side else (hm[0] - k[1][0], -(hm[1] - k[1][1]), 0.0)
    return out

def _art_dir():
    return os.environ.get("JJ_ART") or (r"D:\art_train" if os.name == "nt" else HERE)

def pose_pw(spec, warn):
    """자세 이름·동작 기록 칸 → (관절 dict, 앉음 여부). 모르는 이름은 서기."""
    if isinstance(spec, dict):
        import mocap45 as M
        path = spec.get("동작파일")
        if not path:
            fid = spec.get("동작기록") or (M.MOTIONS.get(spec.get("동작"), (None,))[0])
            bdir = os.environ.get("JJ_BVH_DIR") or os.path.join(_art_dir(), "자세", "동작_원본")
            path = os.path.join(bdir, f"{fid}.bvh") if fid else None
        if path and os.path.exists(path):
            joints, order, data = M.parse(path)
            fi = min(len(data) - 1, max(0, int(spec.get("칸", 30))))
            pw = M.world(joints, order, data[fi])
            for a, b in D.ALIAS.items():
                if a in pw and b not in pw: pw[b] = pw[a]
            lean = float(spec.get("숙임") or 0)   # 덧붙임(2026-12-01 동작 감독): 윗몸을 엉덩이 기준 앞(+)·뒤(-)로 기울임(도) — 감정 실린 자세를 상업 가능 동작 기록 + 기울기로
            if lean and "Hips" in pw and "LeftUpLeg" in pw and "RightUpLeg" in pw:
                ax = pw["LeftUpLeg"] - pw["RightUpLeg"]; ax = ax / (np.linalg.norm(ax) + 1e-9); o = pw["Hips"]
                t = math.radians(lean); K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
                Rm = np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * (K @ K)   # 왼쪽 축 둘레 — 앞으로 숙이는 쪽이 + (오른손 법칙: 왼쪽 축, 위→앞)
                for n in list(pw):
                    if not any(x in n for x in ("Leg", "Foot", "Toe", "Hip", "Knee", "Ankle")): pw[n] = o + Rm @ (pw[n] - o)
            return pw, False
        warn.append(f"동작 기록 없음({path}) → 서기"); return _pw_from_dirs({}), False
    name = (spec or "서기").strip()
    if name in POSE3: return _pw_from_dirs(POSE3[name]), name in SITTING
    for nm in (name, name + "_45"):
        if nm in P.POSES: return _pw_from_dirs(_dirs_from_2d(nm, P.POSES[nm])), nm in SITTING
    warn.append(f"자세 「{name}」 모름 → 서기"); return _pw_from_dirs({}), False

# ───────────────────────── 인물 ─────────────────────────
def _body_shapes(k, fwd):
    """doll3d.render 와 같은 덩어리(몸 기준 단위). 머리는 시선이 정해진 뒤 따로."""
    sh = []
    cap = lambda a, b, r, part: sh.append(("cap", k[a], k[b], r, part))
    cap("neck", "head", 22, "목")
    cap("neck", "hipm", 78, "몸통"); cap("rsho", "lsho", 46, "몸통")
    for s, e, w in (("rsho", "relb", 32), ("relb", "rwri", 29)): cap(s, e, w, "오른팔")
    for s, e, w in (("lsho", "lelb", 32), ("lelb", "lwri", 29)): cap(s, e, w, "왼팔")
    for wr, part in (("rwri", "오른팔"), ("lwri", "왼팔")):
        sh.append(("sph", k[wr] + (k[wr] - k[wr.replace("wri", "elb")]) * 0.12, None, 22, part))
    cap("rhip", "lhip", 58, "다리")
    for s, e, w in (("rhip", "rkne", 46), ("rkne", "rank", 42), ("lhip", "lkne", 46), ("lkne", "lank", 42)): cap(s, e, w, "다리")
    up = np.array([0, 1.0, 0])
    for an in ("rank", "lank"):
        sh.append(("cap", k[an] + up * -6, k[an] + fwd * 38 + up * -14, 30, "발"))
        sh.append(("sph", k[an] + fwd * 58 + up * -16, None, 20, "발끝"))   # 덧붙임(2026-11-30): 밝은 발끝 — 옆·뒤에서도 발이 어느 쪽을 향하는지
    # 덧붙임(2026-11-30 기술 감독 원인 분석: 대칭 색 덩어리라 그림 모델이 몸 방향을 못 읽음) — 가슴 앞에 밝은 표시(옷깃·단추 자리)
    ch = k["neck"] + (k["hipm"] - k["neck"]) * 0.30
    sh.append(("sph", ch + fwd * 62, None, 30, "가슴표"))
    sh.append(("cap", ch + fwd * 58 + up * 40 + np.cross(up, fwd) * 30, ch + fwd * 64, 10, "가슴표"))
    sh.append(("cap", ch + fwd * 58 + up * 40 - np.cross(up, fwd) * 30, ch + fwd * 64, 10, "가슴표"))
    return sh

_REF_H = None
def _ref_height():
    """서기 인형의 머리카락 꼭대기~실내화 바닥(단위). 키(미터)를 이 값으로 나눠 축척을 정한다."""
    global _REF_H
    if _REF_H is None:
        k, fwd, up = D.skeleton(_pw_from_dirs({}))
        lo = min(min(a[1], b[1] if b is not None else a[1]) - r for _, a, b, r, _ in _body_shapes(k, fwd))
        hc = k["head"]; hi = (hc + up * 14)[1] + 113
        _REF_H = hi - lo
    return _REF_H

class Person:
    def __init__(self, spec, idx, warn):
        self.id = spec.get("누구") or f"p{idx}"; self.spec = spec
        base = KEY.get(self.id, {})
        self.h = float(spec.get("키") or base.get("키") or HEIGHT.get(spec.get("성별"), 1.6))
        self.color = tuple(spec.get("색") or base.get("색") or PALETTE[idx % len(PALETTE)])
        self.pos = np.array(list(spec.get("자리", [1.0, 1.0]))[:2] + [0.0], float)
        self.base = float(spec.get("바닥높이") or 0.0)   # 덧붙임: 받침면(책상 윗면 등) 높이(m). 발바닥이 이 높이에 닿는다
        self.dir = spec.get("몸방향")
        pw, self.sitting = pose_pw(spec.get("자세"), warn)
        k, fwd, up = D.skeleton(pw)
        fwd = fwd.copy(); fwd[1] = 0; fwd = nrm(fwd)
        left = np.cross(up, fwd)
        self.k_loc = {n: np.array([p @ left, p @ up, p @ fwd]) for n, p in k.items()}
        self.s = self.h / _ref_height()
        self.warn = warn

    def place(self, direction):
        self.dir = float(direction) % 360
        f = compass(self.dir); l = np.cross(UP, f)
        self.bf, self.bl = f, l
        hip = self.k_loc["hipm"]
        def w(p):   # 몸 기준(단위) → 세계(미터). 엉덩이 가운데가 「자리」 위
            q = (np.asarray(p, float) - np.array([hip[0], 0, hip[2]])) * self.s
            return self.pos + l * q[0] + UP * q[1] + f * q[2]
        self.J = {n: w(p) for n, p in self.k_loc.items()}
        fl = np.array([0, 0, 1.0])
        sh = _body_shapes(self.k_loc, fl)
        self.shapes = [(kd, w(a), (w(b) if b is not None else None), r * self.s, part) for kd, a, b, r, part in sh]
        lo = min(min(a[2], b[2] if b is not None else a[2]) - r for _, a, b, r, _ in self.shapes)
        dz = -lo + self.base   # 발바닥을 바닥(또는 「바닥높이」로 지정한 받침면)에 — 뜸 방지
        self.shapes = [(kd, a + UP * dz, (b + UP * dz if b is not None else None), r, part) for kd, a, b, r, part in self.shapes]
        self.J = {n: p + UP * dz for n, p in self.J.items()}
        self.hc = self.J["head"]
        self.look(self.hc + self.bf)

    def reach(self, rt, lt):
        """두 마디 역운동학: 손목을 목표 점으로(팔꿈치는 아래·바깥으로 굽힘). 몸 덩어리 다시 만듦."""
        a, b = P.UARM * self.s, P.FARM * self.s
        for side, tgt in (("r", rt), ("l", lt)):
            if tgt is None: continue
            S = self.J[side + "sho"]; T = np.asarray(tgt, float); d = T - S; L = np.linalg.norm(d)
            L2 = min(max(L, abs(a - b) + 1e-3), a + b - 1e-3); dn = d / (L + 1e-9)
            T = S + dn * L2
            out = -self.bl if side == "r" else self.bl
            pole = nrm(-UP + 0.6 * out - 0.2 * self.bf); pole = nrm(pole - dn * (pole @ dn))
            x = (a * a - b * b + L2 * L2) / (2 * L2); y = math.sqrt(max(a * a - x * x, 0))
            self.J[side + "elb"] = S + dn * x + pole * y; self.J[side + "wri"] = T
            if L > a + b: self.warn.append(f"{self.id} 손이 목표까지 {L - (a + b):.2f}m 모자람")
        part = {"r": "오른팔", "l": "왼팔"}
        keep = [s for s in self.shapes if s[4] not in part.values()]
        for sd in ("r", "l"):
            j = self.J
            keep.append(("cap", j[sd + "sho"], j[sd + "elb"], 32 * self.s, part[sd]))
            keep.append(("cap", j[sd + "elb"], j[sd + "wri"], 29 * self.s, part[sd]))
            keep.append(("sph", j[sd + "wri"] + (j[sd + "wri"] - j[sd + "elb"]) * 0.12, None, 22 * self.s, part[sd]))
        self.shapes = keep

    def add_finger(self, side="r", length=0.13):
        """(덧붙임) 삿대질: 손목에서 아래팔 방향으로 곧게 뻗은 손가락 한 개(가는 막대). 끝 점은 finger_tip."""
        j = self.J; w, e = j[side + "wri"], j[side + "elb"]; d = nrm(w - e)
        self.finger_tip = w + d * length
        part = {"r": "오른팔", "l": "왼팔"}[side]
        self.shapes.append(("cap", w + d * 0.02, self.finger_tip, 10 * self.s, part))

    def look(self, target):
        """머리를 대상 쪽으로. 몸 기준 좌우 80도·위아래 40도까지만(넘치면 검사에서 걸림)."""
        g = nrm(np.asarray(target, float) - self.hc)
        yaw = math.degrees(math.atan2(g @ self.bl, g @ self.bf)); pit = math.degrees(math.asin(float(np.clip(g[2], -1, 1))))
        yaw = max(-80, min(80, yaw)); pit = max(-40, min(35, pit))
        y, p = math.radians(yaw), math.radians(pit)
        self.hf = math.cos(p) * (math.cos(y) * self.bf + math.sin(y) * self.bl) + math.sin(p) * UP
        self.hl = nrm(np.cross(UP, self.hf)); self.hu = np.cross(self.hf, self.hl)
        self.target = np.asarray(target, float)

    def head_shapes(self):
        s, hc, hf, hl, hu = self.s, self.hc, self.hf, self.hl, self.hu
        sh = [("sph", hc, None, 100 * s, "얼굴"), ("sph", hc - hf * 28 * s + hu * 14 * s, None, 113 * s, "머리카락"),
              ("cap", hc + (hu * 62 + hf * 55 - hl * 55) * s, hc + (hu * 62 + hf * 55 + hl * 55) * s, 34 * s, "머리카락")]
        for t in (-1, 1):
            sh.append(("sph", hc + (hf * 92 + hl * t * 38 + hu * 4) * s, None, 15 * s, "눈"))
        sh.append(("sph", hc + (hf * 98 - hu * 22) * s, None, 13 * s, "코"))   # 덧붙임(2026-11-30): 코 — 옆얼굴에서 얼굴 앞쪽이 튀어나와 보이게
        return sh

    def all_shapes(self): return self.shapes + self.head_shapes()
    def top(self): return float(self.hc[2] + (14 * self.hu[2]) * self.s + 113 * self.s)
    def eye(self): return self.hc + (self.hf * 60 + self.hu * 4) * self.s
    def head_r(self): return 113 * self.s
    def cut(self, name):
        J = self.J; c = (J["rhip"] + J["lhip"]) / 2
        if name == "발": return np.array([c[0], c[1], self.base])
        if name == "무릎": return (J["rkne"] + J["lkne"]) / 2
        if name == "엉덩이": return J["hipm"]
        if name == "가슴": return J["neck"] + (J["hipm"] - J["neck"]) * 0.42
        return J["hipm"]
    def hands(self): return (self.J["rwri"] + self.J["lwri"]) / 2

class BoxDoll(Person):
    """(덧붙임 2026-11-30) 상자 인형 — 통장처럼 사람이 아닌 물건 캐릭터. 세로로 선 납작한 상자(가로·두께·높이) + 앞면 눈 두 개 + 짧은 팔 두 개.
    사람 인형(Person)과 같은 이름의 값·함수를 내어 카메라·검수·그리기가 그대로 쓴다. 둥근 머리 없음.
    인물 항목: {"종류": "상자", "누구", "자리", "몸방향", "키"(높이 m, 기본 0.30), "가로"(0.18), "두께"(0.03), "색", "자세"(서기·두팔들기·고개숙이기), "시선", "바닥높이"}"""
    상자 = True
    def __init__(self, spec, idx, warn):
        self.id = spec.get("누구") or f"p{idx}"; self.spec = spec
        self.h = float(spec.get("키") or 0.30); self.w = float(spec.get("가로") or 0.18); self.t = float(spec.get("두께") or 0.03)
        self.color = tuple(spec.get("색") or PALETTE[idx % len(PALETTE)])
        self.pos = np.array(list(spec.get("자리", [1.0, 1.0]))[:2] + [0.0], float)
        self.base = float(spec.get("바닥높이") or 0.0)
        self.dir = spec.get("몸방향"); self.sitting = False; self.warn = warn
        nm = spec.get("자세") if isinstance(spec.get("자세"), str) else "서기"
        self.pose = nm if nm in ("서기", "두팔들기", "고개숙이기") else "서기"
        if nm not in ("서기", "두팔들기", "고개숙이기"): warn.append(f"{self.id} 상자 인형 자세 「{nm}」 모름 → 서기")
        self.s = self.w / 2 / 113.0   # 사람 인형 머리 반지름(113단위)에 맞춘 축척(뼈대 그림용)

    def place(self, direction):
        self.dir = float(direction) % 360
        f = compass(self.dir); l = np.cross(UP, f); self.bf, self.bl = f, l
        lean = math.radians(20 if self.pose == "고개숙이기" else 0)
        ey = math.cos(lean) * UP + math.sin(lean) * f; ez = math.cos(lean) * f - math.sin(lean) * UP; ex = l
        self.ex, self.ey, self.ez = ex, ey, ez
        c = self.pos + ey * self.h / 2
        corners = [c + ex * a * self.w / 2 + ey * b * self.h / 2 + ez * g * self.t / 2 for a in (-1, 1) for b in (-1, 1) for g in (-1, 1)]
        dz = self.base - min(q[2] for q in corners)      # 가장 낮은 모서리를 받침면에 — 뜸 방지
        self.c = c + UP * dz; self._lo = min(q[2] for q in corners) + dz
        self.boxes = [(self.c, ex, ey, ez, np.array([self.w / 2, self.h / 2, self.t / 2]))]
        top = self.c + ey * self.h / 2; bot = self.c - ey * self.h / 2
        self.hc = self.c + ey * self.h * 0.20           # 눈 높이(아래서 70%)
        J = {"neck": top, "head": self.hc, "hipm": bot, "rhip": bot - ex * self.w * 0.25, "lhip": bot + ex * self.w * 0.25,
             "rkne": bot - ex * self.w * 0.25, "lkne": bot + ex * self.w * 0.25, "rank": bot - ex * self.w * 0.3 - ez * 0.0, "lank": bot + ex * self.w * 0.3}
        up_arm = self.pose == "두팔들기"; al = 0.09
        for sd, sg in (("r", -1), ("l", 1)):
            root = self.c + ex * sg * self.w / 2 + ey * self.h * 0.12
            d = nrm(ex * sg * 0.62 + ey * (0.78 if up_arm else -0.78)); mid = root + d * al * 0.5; end = root + d * al
            J[sd + "sho"], J[sd + "elb"], J[sd + "wri"] = root, mid, end
        self.J = J
        self.arms = [("cap", J[sd + "sho"], J[sd + "wri"], 0.013, "오른팔" if sd == "r" else "왼팔") for sd in ("r", "l")]
        self.arms += [("sph", J[sd + "wri"], None, 0.018, "오른팔" if sd == "r" else "왼팔") for sd in ("r", "l")]
        self.look(self.hc + self.bf)

    def reach(self, rt, lt): pass
    def add_finger(self, side="r", length=0.13): pass

    def look(self, target):
        g = nrm(np.asarray(target, float) - self.hc)
        yaw = math.degrees(math.atan2(g @ self.bl, g @ self.bf)); pit = math.degrees(math.asin(float(np.clip(g[2], -1, 1))))
        yaw = max(-80, min(80, yaw)); pit = max(-40, min(35, pit))
        y, p = math.radians(yaw), math.radians(pit)
        self.hf = math.cos(p) * (math.cos(y) * self.bf + math.sin(y) * self.bl) + math.sin(p) * UP
        self.hl = nrm(np.cross(UP, self.hf)); self.hu = np.cross(self.hf, self.hl)
        self.target = np.asarray(target, float)
        # 눈 두 개: 상자 앞면 위에서 시선 쪽으로 조금 쏠림
        gx = float(np.clip(g @ self.ex, -1, 1)); gy = float(np.clip(g @ self.ey, -1, 1))
        face = self.hc + self.ez * (self.t / 2 + 0.002)
        self.eyes = [("sph", face + self.ex * (sg * self.w * 0.24 + gx * 0.012) + self.ey * gy * 0.01, None, 0.014 * self.w / 0.18, "눈") for sg in (-1, 1)]

    def head_shapes(self): return self.eyes
    def all_shapes(self): return self.arms + self.eyes          # 그릴 둥근 덩어리(상자는 따로 boxes)
    def occl_shapes(self):                                          # 가림 계산용 근사(납작한 기둥)
        b = self.c - self.ey * self.h / 2; t = self.c + self.ey * self.h / 2
        return [("cap", b, t, self.t * 1.5, "몸통")]
    def top(self): return float(max(self.c[2] + abs(self.ey[2]) * self.h / 2 + abs(self.ez[2]) * self.t / 2, self.c[2]))
    def sole(self): return self._lo
    def eye(self): return self.hc + self.hf * 0.02
    def head_r(self): return self.w / 2
    def cut(self, name):
        J = self.J
        if name == "발": return np.array([J["hipm"][0], J["hipm"][1], self.base])
        if name == "무릎": return J["hipm"]
        if name == "엉덩이": return J["hipm"]
        if name == "가슴": return J["hipm"] - self.ey * self.h * 0.40      # 상자 인형은 작아서 「가슴」 자르는 곳을 바닥 아래 40%(높이 기준)에 — 팔·바닥 여백이 생김
        return J["hipm"]
    def hands(self): return (self.J["rwri"] + self.J["lwri"]) / 2

def make_person(spec, idx, warn):
    return BoxDoll(spec, idx, warn) if spec.get("종류") == "상자" else Person(spec, idx, warn)

# ───────────────────────── 카메라 ─────────────────────────
class Cam:
    def __init__(self, C, L, vfov, roll=0.0, upref=None):
        self.C = np.asarray(C, float); self.L = np.asarray(L, float); self.vfov = vfov; self.roll = roll; self.upref = upref
        self.update()
    def update(self):
        f = nrm(self.L - self.C); upr = UP if abs(f @ UP) < 0.985 else (self.upref if self.upref is not None else np.array([0, 1.0, 0]))
        r = nrm(np.cross(f, upr)); u = np.cross(r, f)
        if self.roll:
            a = math.radians(self.roll); r, u = r * math.cos(a) + u * math.sin(a), -r * math.sin(a) + u * math.cos(a)
        self.f, self.r, self.u = f, r, u
        self.fp = (H / 2) / math.tan(math.radians(self.vfov) / 2)
    def proj(self, p):
        d = np.asarray(p, float) - self.C; z = d @ self.f
        if z < NEAR: return (float("nan"), float("nan"), z)
        return (W / 2 + self.fp * (d @ self.r) / z, H / 2 - self.fp * (d @ self.u) / z, z)
    def aim(self, pt, ut, vt, it=12):
        for _ in range(it):
            u, v, z = self.proj(pt)
            if not np.isfinite(u): self.L = np.asarray(pt, float); self.update(); continue
            if abs(u - ut) < 0.3 and abs(v - vt) < 0.3: break
            self.L = self.L + self.r * (u - ut) / self.fp * z - self.u * (v - vt) / self.fp * z; self.update()
    def hfov(self): return math.degrees(2 * math.atan((W / 2) / self.fp))
    def pitch(self): return math.degrees(math.asin(float(np.clip(self.f @ UP, -1, 1))))
    def horizon(self):
        h = self.f.copy(); h[2] = 0
        if np.linalg.norm(h) < 1e-3: return None
        u, v, z = self.proj(self.C + nrm(h) * 1e5)
        return None if not np.isfinite(v) else float(v)

def _bisect(fn, lo, hi, want, n=48, increasing=True):
    """fn(x) 가 want 가 되는 x(로그 눈금)."""
    a, b = math.log(lo), math.log(hi)
    for _ in range(n):
        m = (a + b) / 2; y = fn(math.exp(m))
        if (y < want) == increasing: a = m
        else: b = m
    return math.exp((a + b) / 2)

def norm_size(s):
    s = (s or "허리").strip(); s = SIZE_ALIAS.get(s.replace(" ", ""), SIZE_ALIAS.get(s, s))
    for k in SIZES:
        if k.replace(" ", "") == s.replace(" ", ""): return k
    return "허리"
def norm_angle(a):
    a = (a or "눈높이").strip(); a = ANGLE_ALIAS.get(a.replace(" ", ""), ANGLE_ALIAS.get(a, a))
    for k in ANGLES:
        if k.replace(" ", "") == a.replace(" ", ""): return k
    return "눈높이"

def _occluded(cam, pt, others):
    """카메라 → 점 사이를 다른 인물 덩어리가 막는가(선분 위 40점과 덩어리 거리)."""
    t = np.linspace(0.02, 0.97, 40)[:, None]; seg = cam.C[None, :] + (np.asarray(pt, float) - cam.C)[None, :] * t
    for p in others:
        for kind, a, b, r, part in (p.occl_shapes() if hasattr(p, "occl_shapes") else p.all_shapes()):
            if b is None: d = np.linalg.norm(seg - a, axis=1)
            else:
                ab = b - a; u = np.clip(((seg - a) @ ab) / (ab @ ab + 1e-12), 0, 1); d = np.linalg.norm(seg - (a + u[:, None] * ab), axis=1)
            if (d < r * 0.95).any(): return True
    return False

def solve_camera(scene):
    """방위가 주어지지 않으면 기본 방위에서 좌우로 조금씩 돌려 대상 얼굴이 다른 인물에 가리지 않는 첫 자리를 고른다."""
    cs = scene["카메라_원본"]; angle = norm_angle(cs.get("각도"))
    if cs.get("묶음"):   # 덧붙임(2026-12-01 시점 묶음): 조감·부감·앙각·창밖 등은 camera_presets 가 카메라를 풂(카메라묶음.json)
        import camera_presets as CP; return CP.solve(scene)
    first = _solve_camera(scene, None)
    if cs.get("방위") is not None or angle in ("어깨 너머", "바로 위", "뒷모습") or norm_size(cs.get("크기")) == "끼워 넣기": return first
    cam, size, angle, main, persons, note, az0 = first
    if not isinstance(main, Person): return first
    tg = persons or [main]
    room = scene["방"]
    def in_furniture(C):   # 카메라가 가구 속(또는 바로 위 30cm 안)에 들어가면 안 됨
        for f in scene.get("가구") or []:
            sx, sy, sz = (list(f.get("크기", [1, 0.6, 0.75])) + [0.75])[:3]; a = math.radians(float(f.get("방향", 0)))
            dx, dy = C[0] - f["자리"][0], C[1] - f["자리"][1]
            lx, ly = dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
            if abs(lx) < sx / 2 + 0.15 and abs(ly) < sy / 2 + 0.15 and C[2] < float(f.get("바닥", 0)) + sz + 0.3: return True
        return False
    def in_room(C): return bool(room.get("야외")) or (0.1 <= C[0] <= room["가로"] - 0.1 and 0.1 <= C[1] <= room["세로"] - 0.1)
    def clean(c, strict=True):
        if in_furniture(c.C) or (strict and not in_room(c.C)): return False
        return not any(_occluded(c, p.eye(), [q for q in scene["인물"] if q is not p]) for p in tg)
    offs = [0, 15, -15, 30, -30, 45, -45] + ([180, 165, 195, 150, 210] if len(tg) >= 2 else []) + [60, -60, 80, -80]
    for strict in (True, False):   # 먼저 방 안에서, 안 되면 방 밖(벽 하나 잘라 냄)도
        for off in offs:
            r = first if off == 0 else _solve_camera(scene, az0 + off)
            if clean(r[0], strict):
                if off: r[5].append(f"기본 방위 {az0 % 360:.0f}도는 얼굴 가림·가구·벽에 걸려 {off:+d}도 돌림")
                if not strict: r[5].append("카메라가 방 밖 — 가까운 벽을 잘라 그림")
                return r
    first[5].append("어느 방위에서도 얼굴이 가리거나 가구에 걸림 — 방위·자리를 직접 정할 것"); return first

UP_PITCH_MAX = 20.5   # 올려보기 숙임각 상한(도). 넘으면 턱 밑에서 봐 얼굴이 안 보이고 머리가 위로 잘림

def _solve_camera(scene, az_force):
    """카메라 「화면내림」(0~0.4): 풀린 카메라를 위로 돌려 주인공을 화면 아래쪽으로 내림(위쪽을 실제 사진·글 자리로 비울 때). 0.25 = 머리 가운데가 화면 높이 75% 지점."""
    r = _solve_camera_p(scene, az_force); sh = scene["카메라_원본"].get("화면내림")
    if sh and isinstance(r[3], Person):
        cam = r[0]; cam.aim(r[3].hc, W * 0.5, H * (0.5 + float(sh))); r[5].append(f"화면내림 {float(sh):.2f}: 주인공을 화면 아래로 내림")
    return r

def _solve_camera_p(scene, az_force):
    """올려보기는 숙임각이 상한(+20도)을 넘지 않게 높낮이를 -22도부터 0도 쪽으로 줄여 가며 풂(직접 「높낮이각」을 준 장은 그대로 — 검사가 알림)."""
    cs = scene["카메라_원본"]; r = _solve_camera0(scene, az_force)
    if norm_angle(cs.get("각도")) != "올려보기" or cs.get("높낮이각") is not None or r[0].pitch() <= UP_PITCH_MAX: return r
    best = r
    try:
        for e in (-18, -15, -12, -9, -6, -3, 0):
            cs["높낮이각"] = e; r2 = _solve_camera0(scene, az_force); best = r2
            if r2[0].pitch() <= UP_PITCH_MAX:
                r2[5].append(f"올려보기 숙임각 {r[0].pitch():.0f}도 → 높낮이 {e}도로 낮춤(상한 +20도)"); return r2
    finally: cs.pop("높낮이각", None)
    return best

def _solve_camera0(scene, az_force):
    cs = scene["카메라_원본"]; size = norm_size(cs.get("크기")); angle = norm_angle(cs.get("각도"))
    mode, vals, vfov = size_spec(size); vfov = float(cs.get("화각") or vfov)
    elev, roll = ANGLES[angle]; roll = float(cs.get("기울기", roll))
    if cs.get("높낮이각") is not None: elev = float(cs["높낮이각"])   # 덧붙임: 대상 기준 카메라 높낮이(도, +=위에서 내려봄, -=아래서 올려봄)
    tg = cs.get("보는대상") or [p.id for p in scene["인물"]][:1]
    if isinstance(tg, str): tg = [tg]
    people = [scene["찾기"](t) for t in tg]
    persons = [x for x in people if isinstance(x, Person)]
    main = people[0]
    note = []
    room = scene["방"]
    rc = np.array([room["가로"] / 2, room["세로"] / 2, 0])
    # 대상 기준점(가로 자리)
    if isinstance(main, Person): anchor = main.hc.copy() if len(persons) < 2 or angle == "어깨 너머" else np.mean([p.hc for p in persons[:2]], 0)
    else: anchor = scene["점"](tg[0])
    # 방위(대상에서 본 카메라 쪽)
    if cs.get("방위") is not None: az = float(cs["방위"])
    elif angle == "뒷모습" and isinstance(main, Person): az = main.dir + 180
    elif len(persons) >= 2 and angle != "어깨 너머":
        line = persons[1].pos - persons[0].pos; perp = nrm(np.cross(UP, line))
        if (rc - anchor)[:2] @ perp[:2] < 0: perp = -perp   # 방 안쪽(카메라 놓을 자리가 넓은 쪽)
        az = deg_of(perp)
    elif isinstance(main, Person):
        side = 90 if angle == "옆" else (40 if angle == "반측면" else 25)
        c1, c2 = main.dir + side, main.dir - side
        az = c1 if (rc - anchor)[:2] @ compass(c1)[:2] >= (rc - anchor)[:2] @ compass(c2)[:2] else c2
    else: az = 180.0
    if az_force is not None: az = az_force
    adir = compass(az)

    # ── 어깨 너머: 카메라 자리를 앞사람 어깨 뒤로 정하고 화각으로 크기를 맞춤
    if angle == "어깨 너머" and len(persons) >= 2:
        A, B = persons[0], persons[1]
        toA = nrm((A.hc - B.hc) * np.array([1, 1, 0])); sideB = np.cross(UP, toA)   # B 기준 왼쪽
        sgn = -1.0 if cs.get("어깨", "오른") == "오른" else 1.0
        back = float(cs.get("뒤로", 0.42))
        def place(lat):
            return B.hc - toA * back + sideB * sgn * lat + UP * (0.04 + (B.eye()[2] - B.hc[2]))
        def sep(lat):   # 두 머리의 각 간격 / (각 반지름 합)
            C = place(lat); da, db = A.hc - C, B.hc - C
            ra = math.asin(min(1, A.head_r() / np.linalg.norm(da))); rb = math.asin(min(1, B.head_r() / np.linalg.norm(db)))
            return math.radians(ang(da, db)) / (ra + rb)
        lat = _bisect(sep, 0.02, 2.0, float(cs.get("겹침", 1.05)))
        C = place(lat); cam = Cam(C, A.hc, vfov, roll)
        wfrac = vals[0] if mode == "머리폭" else 0.45
        def hw(vf):
            cam.vfov = vf; cam.update(); cam.aim(A.hc, W * (0.5 - sgn * 0.08), H * (vals[1] if mode == "머리폭" else 0.40))
            u, v, z = cam.proj(A.hc); return 2 * cam.fp * A.head_r() / z / short_side()
        vf = _bisect(hw, 8, 100, wfrac, increasing=False); hw(vf)
        note.append(f"어깨 너머: {B.id} 머리 뒤 {back:.2f}m·옆 {lat:.2f}m")
        return cam, size, angle, main, persons, note, az

    # ── 끼워 넣기: 대상 점 둘레 실제 폭
    if mode == "폭" or not isinstance(main, Person):
        P0 = anchor if not isinstance(main, Person) else main.hands()
        e = {"눈높이": 8, "올려보기": -20, "내려보기": 65, "바로 위": 89}.get(angle, elev or 8)
        if cs.get("높낮이각") is not None: e = float(cs["높낮이각"])
        wid = float(cs.get("폭") or vals[0] if mode == "폭" else 1.2)
        cam = Cam(P0 + 1.0 * (adir * math.cos(math.radians(e)) + UP * math.sin(math.radians(e))), P0, vfov, roll, upref=-adir)
        d = (wid / 2) / math.tan(math.radians(cam.hfov()) / 2)
        cam.C = P0 + d * (adir * math.cos(math.radians(e)) + UP * math.sin(math.radians(e))); cam.L = P0.copy(); cam.update()
        return cam, size, angle, main, persons, note, az

    # ── 바로 위: 대상 인물 머리·발을 모두 화면 가운데 70% 안에
    if angle == "바로 위":
        pts = [q for p in persons for q in (p.hc, p.cut("발"))]
        ctr = np.mean(pts, 0); ctr[2] = 0
        cam = Cam(ctr + UP * 3, ctr, vfov, roll, upref=-adir)
        def spread(hgt):
            cam.C = ctr + UP * hgt + adir * 0.001; cam.L = ctr.copy(); cam.update()
            us = [cam.proj(q) for q in pts]; return max(max(abs(u - W / 2) / W, abs(v - H / 2) / H) for u, v, z in us) * 2
        hgt = _bisect(spread, 1.8, 40, 0.70, increasing=False); spread(hgt)
        if hgt > room["높이"]:
            vf = _bisect(lambda x: (setattr(cam, "C", ctr + UP * (room["높이"] - 0.05) + adir * 0.001), setattr(cam, "vfov", x), cam.update(), spread(room["높이"] - 0.05))[-1], 10, 140, 0.70, increasing=False)
            cam.vfov = vf; spread(room["높이"] - 0.05); note.append("천장 높이에 맞춰 화각을 넓힘")
        return cam, size, angle, main, persons, note, az

    # ── 세로·머리폭: 거리로 크기를 풂(카메라 높이 = 대상 눈높이 ± 각도)
    if angle in ("올려보기",): base_h = main.cut("가슴")[2]
    else: base_h = main.eye()[2]
    S = np.array([anchor[0], anchor[1], base_h])
    e = math.radians(elev)
    zmax = room["높이"] - 0.08 if (cs.get("방안") is not False and not room.get("야외")) else 99
    cam = Cam(S + adir, S, vfov, roll)
    clamp = {"v": False}
    if mode == "세로":
        top_t, cut_name, bot_t = vals
        # 덧붙임(2026-11-30): 「위기준」: "손" 이면 든 손(손목+주먹)도 위 끝 후보로 — 팔 번쩍 장에서 손이 위로 잘리지 않게 머리 위 여백을 늘림.
        #  「위자리」「아래자리」(0~1.12)로 위 끝·자르는 곳의 화면 비율을 장마다 바꿀 수 있음(크기 이름은 그대로)
        hand_top = cs.get("위기준") == "손"
        if hand_top: top_t = 0.03
        top_t = float(cs.get("위자리", top_t)); bot_t = float(cs.get("아래자리", bot_t))
        grp = persons or [main]
        def T():   # 화면에서 가장 높이 오는 머리 꼭대기(카메라가 돌아 앞뒤가 생기면 가까운 사람이 더 크게 보임 — 키만으로 고르면 틀림)
            tops = [np.array([p.hc[0], p.hc[1], p.top()]) for p in grp]
            if hand_top:
                for p in grp:
                    if hasattr(p, "J") and "rwri" in p.J:
                        for sd in ("r", "l"):
                            w_, e_ = p.J[sd + "wri"], p.J[sd + "elb"]; tops.append(w_ + (w_ - e_) * 0.12 + UP * 22 * p.s)
            return min(tops, key=lambda q: cam.proj(q)[1] if np.isfinite(cam.proj(q)[1]) else 1e9)
        def Bp():
            if cut_name != "발": return main.cut(cut_name)
            # 전신·원경: 대상 모두의 발 중 화면에서 가장 낮은 것(주인공 발만 보면 앞사람 발이 잘림)
            c = [q for p in grp for q in [p.cut("발")] + [p.J[a] * np.array([1, 1, 0]) + UP * p.base for a in ("rank", "lank")]]
            return max(c, key=lambda q: cam.proj(q)[1] if np.isfinite(cam.proj(q)[1]) else -1e9)
        hpts = [p.hc for p in persons] or [main.hc]
        def ev():
            hc = np.mean(hpts, 0)
            for _ in range(4):   # 가로: 대상들 머리 가운데를 화면 가운데로, 세로: 머리 꼭대기·자르는 곳의 가운데를 목표 가운데로
                uT, vT, _ = cam.proj(T()); uB, vB, _ = cam.proj(Bp()); uh, vh, zh = cam.proj(hc)
                if not (np.isfinite(vT) and np.isfinite(vB) and np.isfinite(uh)): break
                du = uh - W / 2; dv = (vT + vB) / 2 - H * (top_t + bot_t) / 2
                cam.L = cam.L + cam.r * du / cam.fp * zh - cam.u * dv / cam.fp * zh; cam.update()
            uT, vT, _ = cam.proj(T()); uB, vB, _ = cam.proj(Bp())
            return (vB - vT) / H if np.isfinite(vT) and np.isfinite(vB) else 9.0
        want = bot_t - top_t
    else:
        wfrac, vc = vals
        def ev():
            cam.aim(main.hc, W / 2, H * vc, 6)
            u, v, z = cam.proj(main.hc); return 2 * cam.fp * main.head_r() / z / short_side() if z > NEAR else 9.0
        want = wfrac
    def at(d):
        C = S + d * (adir * math.cos(e) + UP * math.sin(e))
        clamp["v"] = False
        if C[2] > zmax: C[2] = zmax; clamp["v"] = True
        if C[2] < 0.12: C[2] = 0.12; clamp["v"] = True
        cam.C = C; cam.L = S.copy() if np.linalg.norm(C - S) > 1e-3 else S + adir; cam.update(); cam.vfov = vfov; cam.update()
        return ev()
    d = _bisect(at, 0.15, 60, want, increasing=False); at(d)
    if abs(ev() - want) > 0.02:   # 높이가 막혀 거리로 못 맞추면 화각으로
        vf = _bisect(lambda x: (setattr(cam, "vfov", x), cam.update(), ev())[-1], 6, 140, want, increasing=False)
        cam.vfov = vf; cam.update(); ev(); note.append(f"카메라 높이 제한({cam.C[2]:.2f}m) → 화각 {vf:.0f}도로 맞춤")
    # 여럿이면 가로로 다 들어올 때까지 물러남(세로 화면에서 주로 걸림 — 가로 화면은 대개 물러나지 않고 들어옴)
    if len(persons) >= 2 and mode == "세로":
        for i in range(60):
            ok = True
            for p in persons:   # 세로 화면 두 사람: 얼굴(눈 앞쪽)이 들어오면 됨 — 뒤통수는 잘려도 됨
                for q in (p.eye(), p.hc + p.hf * p.head_r()):
                    u, v, z = cam.proj(q)
                    if not (np.isfinite(u) and W * 0.04 < u < W * 0.96): ok = False
            if ok: break
            d *= 1.04; C = S + d * (adir * math.cos(e) + UP * math.sin(e)); C[2] = min(max(C[2], 0.12), zmax)
            cam.C = C; cam.update()
            for _ in range(4):
                uT, vT, zT = cam.proj(T()); uh, vh, zh = cam.proj(np.mean(hpts, 0))
                cam.L = cam.L + cam.r * (uh - W / 2) / cam.fp * zh - cam.u * (vT - H * vals[0]) / cam.fp * zT; cam.update()
        if i: note.append(f"두 사람이 가로에 다 들어오도록 {1.04 ** i:.2f}배 물러남")
    return cam, size, angle, main, persons, note, az

# ───────────────────────── 그리기 ─────────────────────────
ROOM_COL = {"바닥": (222, 218, 208), "격자": (150, 144, 134), "천장": (246, 246, 244), "문": (168, 138, 104), "창": (190, 214, 230), "하늘": (214, 230, 240),
            "벽": [(236, 235, 232), (226, 225, 222), (231, 230, 227), (221, 220, 217)], "선": (70, 70, 70)}
FURN_COL = [(196, 172, 138), (170, 160, 150), (150, 170, 160), (186, 160, 170)]
OUT_FAR = 600.0   # 바깥(방.야외): 길 바닥을 배치 구역 밖으로 이만큼(미터) 넓혀 지평선까지 이어지게

def _rays(cam):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    x = (xx + 0.5 - W / 2) / cam.fp; y = -(yy + 0.5 - H / 2) / cam.fp
    d = cam.f[None, None, :] + x[..., None] * cam.r[None, None, :] + y[..., None] * cam.u[None, None, :]
    return d.astype(np.float64)   # 길이 1 이 아님: t 는 곧 카메라 깊이(z)

def render(scene, cam, persons_all):
    room = scene["방"]; RW, RD, RH = room["가로"], room["세로"], room["높이"]
    dirs = _rays(cam); C = cam.C
    Z = np.full((H, W), np.inf); ID = np.full((H, W), -1, np.int32); COL = np.full((H, W, 3), 255, np.uint8)
    # 방: 평면 6개(바닥·천장·벽 4) — 카메라가 안쪽 면을 보는 것만(방 밖 카메라면 가까운 벽은 잘라 냄)
    planes = [("바닥", 2, 0.0, +1), ("천장", 2, RH, -1), ("벽서", 0, 0.0, +1), ("벽동", 0, RW, -1), ("벽남", 1, 0.0, +1), ("벽북", 1, RD, -1)]
    lim = [RW, RD, RH]
    outdoor = bool(room.get("야외"))   # 덧붙임(2026-11-30): 바깥 장소 — 천장·벽 4장 없이 길 바닥을 지평선 쪽으로 넓힘(하늘 = 맞은 것 없음)
    lo_lim = [-OUT_FAR, -OUT_FAR, 0.0] if outdoor else [0.0, 0.0, 0.0]
    if outdoor: lim = [RW + OUT_FAR, RD + OUT_FAR, RH]
    hitp = {}
    for i, (nm, ax, val, sg) in enumerate(planes):
        if outdoor and i > 0: continue
        if (C[ax] - val) * sg <= 0: continue
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (val - C[ax]) / dirs[..., ax]
        P3 = C[None, None, :] + dirs * t[..., None]
        ok = (t > NEAR)
        for o in range(3):
            if o != ax: ok &= (P3[..., o] >= lo_lim[o] - 1e-6) & (P3[..., o] <= lim[o] + 1e-6)
        win = ok & (t < Z)
        Z[win] = t[win]; ID[win] = i; hitp[i] = (P3, win)
    # 바닥·벽 칠하기 + 격자(0.5m)
    WP = C[None, None, :] + dirs * np.where(np.isfinite(Z), Z, 0)[..., None]
    COL[ID == 0] = ROOM_COL["바닥"]; COL[ID == 1] = ROOM_COL["천장"]
    if outdoor: COL[ID < 0] = ROOM_COL["하늘"]   # 덧붙임(2026-11-30): 바깥 하늘은 옅은 하늘색 — 흰색이면 방 벽이 남은 것처럼 읽힘
    for i in range(2, 6): COL[ID == i] = ROOM_COL["벽"][i - 2]
    grid = np.zeros((H, W), bool)
    for i, axes in ((0, (0, 1)), (2, (1, 2)), (3, (1, 2)), (4, (0, 2)), (5, (0, 2))):
        m = ID == i
        if not m.any(): continue
        g = 0.5 if i == 0 else 1.0
        if outdoor:   # 바깥: 격자는 배치 구역(방 가로·세로) 안 바닥에만 — 멀리 가면 줄이 뭉개져 무늬가 됨
            m = m & (WP[..., 0] >= 0) & (WP[..., 0] <= RW) & (WP[..., 1] >= 0) & (WP[..., 1] <= RD)
        for ax in axes:
            if i > 0 and ax == 2: continue   # 벽은 세로줄만(가로줄은 지평선과 헷갈림)
            q = np.floor(WP[..., ax] / g)
            e = np.zeros((H, W), bool); e[:, 1:] |= q[:, 1:] != q[:, :-1]; e[1:, :] |= q[1:, :] != q[:-1, :]
            grid |= e & m & np.roll(m, 1, 0) & np.roll(m, 1, 1)
    # 문·창
    wall_ax = {"서": (2, 1), "동": (3, 1), "남": (4, 0), "북": (5, 0)}
    alias = {"왼": "서", "오른": "동", "앞": "남", "뒤": "북"}
    for kind in ("문", "창"):
        for o in scene.get(kind) or []:
            wv = alias.get(o.get("벽"), o.get("벽", "북")); pid, ax = wall_ax.get(wv, (5, 0))
            c = float(o.get("자리", 1.0)); wd = float(o.get("폭", 0.9 if kind == "문" else 1.2))
            z0 = float(o.get("아래", 0.0 if kind == "문" else 0.9)); z1 = z0 + float(o.get("높이", 2.1 if kind == "문" else 1.2))
            m = (ID == pid) & (np.abs(WP[..., ax] - c) <= wd / 2) & (WP[..., 2] >= z0) & (WP[..., 2] <= z1)
            COL[m] = ROOM_COL[kind]; ID[m] = 10 + (0 if kind == "문" else 1)
    COL[grid & (ID == 0)] = ROOM_COL["격자"]
    COL[grid & (ID >= 2) & (ID <= 5)] = (205, 203, 198)
    # 가구 상자(방향 돌림 가능)
    for fi, fu in enumerate(scene.get("가구") or []):
        cx, cy = fu["자리"][:2]; sx, sy, sz = (list(fu.get("크기", [1, 0.6, 0.75])) + [0.75])[:3]; z0 = float(fu.get("바닥", 0.0))
        a = math.radians(float(fu.get("방향", 0))); ex = np.array([math.cos(a), -math.sin(a), 0]); ey = np.array([math.sin(a), math.cos(a), 0])
        o = C - np.array([cx, cy, z0 + sz / 2]); lo_ = np.array([-sx / 2, -sy / 2, -sz / 2]); hi_ = -lo_
        ez = UP
        if fu.get("세움각"):   # 덧붙임: 상자를 가로축(ex) 둘레로 눕히거나 세움(도). 휴대폰을 얼굴 쪽으로 기울이는 데 씀
            pa = math.radians(float(fu["세움각"])); ey, ez = math.cos(pa) * ey + math.sin(pa) * UP, -math.sin(pa) * ey + math.cos(pa) * UP
        ol = np.array([o @ ex, o @ ey, o @ ez]); dl = np.stack([dirs @ ex, dirs @ ey, dirs @ ez], -1)
        with np.errstate(divide="ignore", invalid="ignore"):
            t1 = (lo_ - ol) / dl; t2 = (hi_ - ol) / dl
        tn = np.nanmax(np.minimum(t1, t2), -1); tf = np.nanmin(np.maximum(t1, t2), -1)
        hit = (tn <= tf) & (tn > NEAR) & (tn < Z)
        face = np.argmax(np.where(np.minimum(t1, t2) == tn[..., None], 1, 0), -1)
        base = np.array(fu.get("색") or FURN_COL[fi % len(FURN_COL)], float)
        shade = np.choose(face, [0.82, 0.70, 1.0])
        Z[hit] = tn[hit]; ID[hit] = 100 + fi * 3 + face[hit]
        COL[hit] = np.clip(base[None, :] * shade[hit][:, None], 0, 255).astype(np.uint8)
    # 인물(원근 덩어리 굽기) — 인물마다 한 빛깔, 부위마다 밝기만 다르게
    # 부위 번호(PID)는 앞 9개 순서를 바꾸지 말 것(검수의 PID 표와 같음). 2026-11-30: 앞뒤 표시(코·가슴표·발끝)를 뒤에 더하고 머리카락을 몸보다 어둡게
    SHADE = {"몸통": 1.0, "목": 0.9, "오른팔": 0.86, "왼팔": 0.86, "다리": 0.72, "발": 0.55, "얼굴": None, "머리카락": 0.5, "눈": 0.3,
             "코": 0.78, "가슴표": None, "발끝": None}
    LIGHT = {"얼굴": 0.5, "가슴표": 0.82, "발끝": 0.75}
    PID = {nm: j for j, nm in enumerate(SHADE)}
    yy, xx = np.mgrid[0:H, 0:W]
    cover = {}
    for pi, pr in enumerate(persons_all):
        base = np.array(pr.color, float)
        own = np.zeros((H, W), bool)
        for kind, a, b, r, part in pr.all_shapes():
            sc = SHADE[part]
            col = (base + (255 - base) * LIGHT.get(part, 0.3)) if sc is None else base * sc
            if part == "코": col = (base + (255 - base) * 0.5) * sc   # 얼굴색보다 조금 어둡게
            col = np.clip(col, 0, 255).astype(np.uint8)
            pid = 1000 + pi * 20 + PID[part]
            if kind == "sph":
                u, v, z = cam.proj(a)
                if not np.isfinite(u) or z < r * 0.6: continue
                pa = np.array([u, v]); pb = pa; za = zb = z; ra = rb = cam.fp * r / z
            else:
                da, db = (a - cam.C) @ cam.f, (b - cam.C) @ cam.f
                if da < NEAR and db < NEAR: continue
                nr = NEAR * 1.05
                if da < nr: a = a + (b - a) * (nr - da) / (db - da)
                if db < nr: b = b + (a - b) * (nr - db) / (da - db)
                ua, va, za = cam.proj(a); ub, vb, zb = cam.proj(b)
                pa, pb = np.array([ua, va]), np.array([ub, vb]); ra, rb = cam.fp * r / za, cam.fp * r / zb
            rmax = max(ra, rb)
            lo = np.floor(np.minimum(pa, pb) - rmax).astype(int); hi = np.ceil(np.maximum(pa, pb) + rmax).astype(int)
            lo = np.clip(lo, 0, [W - 1, H - 1]); hi = np.clip(hi, 0, [W - 1, H - 1])
            if (hi <= lo).any(): continue
            X = xx[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1].astype(float); Y = yy[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1].astype(float)
            dd = pb - pa; L2 = dd @ dd
            t = np.clip(((X - pa[0]) * dd[0] + (Y - pa[1]) * dd[1]) / L2, 0, 1) if L2 > 1e-9 else np.zeros_like(X)
            cx_, cy_ = pa[0] + t * dd[0], pa[1] + t * dd[1]; rr = ra + t * (rb - ra); zz = za + t * (zb - za)
            d2 = (X - cx_) ** 2 + (Y - cy_) ** 2; m = d2 <= rr * rr
            zpix = zz - np.sqrt(np.maximum(rr * rr - d2, 0)) * zz / cam.fp
            sub = Z[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1]; win = m & (zpix < sub)
            sub[win] = zpix[win]
            COL[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1][win] = col
            ID[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1][win] = pid
            own[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1] |= m
        for (bc, bex, bey, bez, hs) in getattr(pr, "boxes", []):   # 덧붙임: 상자 인형의 납작한 상자(앞면·옆면·윗면 밝기만 다르게)
            o = C - bc; ol = np.array([o @ bex, o @ bey, o @ bez]); dl = np.stack([dirs @ bex, dirs @ bey, dirs @ bez], -1)
            with np.errstate(divide="ignore", invalid="ignore"):
                t1 = (-hs - ol) / dl; t2 = (hs - ol) / dl
            tmin = np.minimum(t1, t2); tn = np.nanmax(tmin, -1); tf = np.nanmin(np.maximum(t1, t2), -1)
            hit = (tn <= tf) & (tn > NEAR) & (tn < Z)
            fc = np.argmax(np.where(np.isnan(tmin), -np.inf, tmin), -1)
            sg = -np.sign(np.take_along_axis(dl, fc[..., None], -1)[..., 0])
            front = (fc == 2) & (sg > 0); topf = (fc == 1) & (sg > 0); botf = (fc == 1) & (sg < 0)
            shade = np.where(front, 1.0, np.where(topf, 0.92, np.where(botf, 0.6, np.where(fc == 2, 0.7, 0.8))))
            pidm = np.where(front, PID["얼굴"], np.where(topf, PID["목"], np.where(botf, PID["다리"], PID["몸통"])))
            Z[hit] = tn[hit]; ID[hit] = (1000 + pi * 20 + pidm[hit]).astype(np.int32)
            COL[hit] = np.clip(base[None, :] * shade[hit][:, None], 0, 255).astype(np.uint8)
            own |= hit
        cover[pr.id] = own
    # 윤곽선: 다른 덩어리끼리 경계 + 깊이가 크게 뛰는 곳
    edge = np.zeros((H, W), bool)
    for dy, dx in ((0, 1), (1, 0)):
        ia, ib = ID[:H - dy, :W - dx], ID[dy:, dx:]
        e = (ia != ib) & ~(((ia == 0) & (ib >= 10) & (ib < 12)) & False)
        edge[:H - dy, :W - dx] |= e
    out = COL.copy()
    pe = edge & (ID >= 1000)
    out[edge] = ROOM_COL["선"]
    for pi, pr in enumerate(persons_all):
        m = pe & (ID >= 1000 + pi * 20) & (ID < 1020 + pi * 20)
        out[m] = (np.array(pr.color) * 0.45).astype(np.uint8)
    # 깊이(가까울수록 밝게, 1/거리)
    zf = np.where(np.isfinite(Z), Z, np.nan)
    inv = 1.0 / np.maximum(zf, NEAR)
    lo_, hi_ = np.nanpercentile(inv, 1), np.nanmax(inv)
    dep = np.where(np.isnan(zf), 0, 20 + 235 * np.clip((inv - lo_) / (hi_ - lo_ + 1e-9), 0, 1)).astype(np.uint8)
    vis = {pr.id: (int((ID[cover[pr.id]] // 20 == (1000 + pi * 20) // 20).sum()), int(cover[pr.id].sum())) for pi, pr in enumerate(persons_all)}
    head_vis = {}
    for pi, pr in enumerate(persons_all):
        hid = 1000 + pi * 20 + PID["얼굴"]; head_vis[pr.id] = int((ID == hid).sum())
    return out, dep, vis, head_vis, ID

def skeleton_img(cam, persons_all):
    im = Image.new("RGB", (W, H), (0, 0, 0)); d = ImageDraw.Draw(im)
    for pr in persons_all:
        J = pr.J; s = pr.s
        pts3 = {1: J["neck"], 2: J["rsho"], 3: J["relb"], 4: J["rwri"], 5: J["lsho"], 6: J["lelb"], 7: J["lwri"], 8: J["rhip"], 9: J["rkne"],
                10: J["rank"], 11: J["lhip"], 12: J["lkne"], 13: J["lank"], 0: pr.hc + pr.hf * 92 * s}
        toC = nrm(cam.C - pr.hc)
        if pr.hf @ toC > -0.2:
            pts3[14] = pr.hc + (pr.hf * 88 - pr.hl * 38 + pr.hu * 22) * s; pts3[15] = pr.hc + (pr.hf * 88 + pr.hl * 38 + pr.hu * 22) * s
        else: del pts3[0]
        if -pr.hl @ toC > -0.3: pts3[16] = pr.hc + (-pr.hl * 98 + pr.hu * 8) * s
        if pr.hl @ toC > -0.3: pts3[17] = pr.hc + (pr.hl * 98 + pr.hu * 8) * s
        k = {}
        for i, p in pts3.items():
            u, v, z = cam.proj(p)
            if np.isfinite(u): k[i] = (u, v)
        sc = max(2, int(cam.fp * 0.012 / max(1e-3, (pr.hc - cam.C) @ cam.f)))
        for i, (a, b) in enumerate(P.LIMBS):
            if a in k and b in k: d.line([k[a], k[b]], fill=tuple(int(c * 0.6) for c in P.COLORS[i]), width=min(14, sc * 2))
        for i in range(18):
            if i in k: x, y = k[i]; r = min(8, sc); d.ellipse([x - r, y - r, x + r, y + r], fill=P.COLORS[i])
    return im

# ───────────────────────── 장 하나 ─────────────────────────
def _merge(common, shot):
    if not common: return shot
    out = json.loads(json.dumps(common, ensure_ascii=False));
    for k, v in shot.items():
        if k == "인물" and isinstance(out.get("인물"), list):
            byid = {p.get("누구"): p for p in out["인물"]}
            for p in v:
                if p.get("누구") in byid: byid[p["누구"]].update(p)
                else: out["인물"].append(p)
        elif k == "카메라" and isinstance(out.get("카메라"), dict): out["카메라"] = dict(out["카메라"], **v)
        else: out[k] = v
    return out

def build(shot):
    warn = []
    room = dict({"가로": 4.0, "세로": 3.5, "높이": 2.4}, **(shot.get("방") or {}))
    persons = [make_person(p, i, warn) for i, p in enumerate(shot.get("인물") or [])]
    byid = {p.id: p for p in persons}
    furn = shot.get("가구") or []
    scene = {"방": room, "인물": persons, "가구": furn, "문": shot.get("문"), "창": shot.get("창"), "카메라_원본": shot.get("카메라") or {}}
    if scene["문"] is None: scene["문"] = [{"벽": "북", "자리": room["가로"] * 0.8, "폭": 0.9}]
    def point(t):
        if isinstance(t, (list, tuple)):
            v = list(map(float, t)); return np.array(v + [1.2] * (3 - len(v)))
        t = str(t)
        if t.endswith(".손가락") and t[:-4] in byid and hasattr(byid[t[:-4]], "finger_tip"): return byid[t[:-4]].finger_tip
        if t.endswith(".손") and t[:-2] in byid: return byid[t[:-2]].hands()
        if t in byid: return byid[t].eye() if hasattr(byid[t], "hf") else byid[t].pos + UP * byid[t].h * 0.85
        for f in furn:
            if t in (f.get("종류"), f.get("이름")):
                sz = (list(f.get("크기", [1, 0.6, 0.75])) + [0.75])[:3]; return np.array([f["자리"][0], f["자리"][1], float(f.get("바닥", 0)) + sz[2]])
        warn.append(f"대상 「{t}」 모름 → 방 가운데"); return np.array([room["가로"] / 2, room["세로"] / 2, 1.2])
    scene["점"] = point
    scene["찾기"] = lambda t: byid.get(t) if (isinstance(t, str) and t in byid) else t
    # 몸 방향(없으면 시선 대상 쪽) → 세우기
    for p in persons:
        d = p.spec.get("몸방향")
        if d is None or d == "자동":
            tg = p.spec.get("시선")
            if tg and tg != "카메라":
                q = byid[tg].pos if tg in byid else point(tg); d = deg_of(q - p.pos)
            else: d = 0.0
        p.place(float(d))
    # 손 목표
    for p in persons:
        h = p.spec.get("손목표")
        if not h: continue
        if isinstance(h, str) and h in byid:
            o = byid[h]; M = (p.pos + o.pos) / 2
            M[2] = min(p.J["hipm"][2], o.J["hipm"][2]) + 0.16 * min(p.h, o.h)
            p.reach(M - p.bl * 0.065 * p.h / 1.6, M + p.bl * 0.065 * p.h / 1.6)
        elif isinstance(h, dict): p.reach(point(h["오른손"]) if h.get("오른손") is not None else None, point(h["왼손"]) if h.get("왼손") is not None else None)
        else: q = point(h); p.reach(q - p.bl * 0.06, q + p.bl * 0.06)
    for p in persons:   # 덧붙임: 삿대질 손가락 {"손가락": "오른"|"왼"}
        fg = p.spec.get("손가락")
        if fg: p.add_finger("l" if str(fg).startswith("왼") else "r", float(p.spec.get("손가락길이", 0.13)))
    # 시선(카메라 말고)
    for p in persons:
        tg = p.spec.get("시선")
        if tg and tg != "카메라": p.look(point(tg))
    cam, size, angle, main, tpersons, note, _az = solve_camera(scene)
    for p in persons:
        if p.spec.get("시선") == "카메라": p.look(cam.C)
    return scene, cam, size, angle, main, tpersons, note, warn

def measure(shot, scene, cam, size, angle, main, tpersons, note, warn, vis, head_vis, ID=None):
    persons = scene["인물"]; res = {"id": shot.get("id"), "크기": size, "각도": angle, "화면": [W, H], "주의": warn + note}
    if W % 32 or H % 32: res["주의"].append(f"화면 {W}x{H} 가 32의 배수가 아님(그림 프로그램이 잘라 맞춤 — 1152x864 권장)")
    hz = cam.horizon()
    res["카메라"] = {"자리": [round(float(x), 3) for x in cam.C], "높이": round(float(cam.C[2]), 3), "보는점": [round(float(x), 3) for x in cam.L],
                    "세로화각": round(cam.vfov, 1), "가로화각": round(cam.hfov(), 1), "숙임각": round(cam.pitch(), 1), "기울기": cam.roll,
                    "방안": bool(0 <= cam.C[0] <= scene["방"]["가로"] and 0 <= cam.C[1] <= scene["방"]["세로"] and 0 <= cam.C[2] <= scene["방"]["높이"])}
    res["지평선"] = {"화면y": None if hz is None else round(hz, 1), "비율": None if hz is None else round(hz / H, 3), "카메라높이m": round(float(cam.C[2]), 3)}
    P_ = {}
    for p in persons:
        top = np.array([p.hc[0], p.hc[1], p.top()])
        ut, vt, zt = cam.proj(top); feet = [cam.proj(p.J[a] * np.array([1, 1, 0]) + UP * p.base) for a in ("rank", "lank")]
        foot_in = [bool(np.isfinite(u) and 0 <= u < W and 0 <= v < H) for u, v, z in feet]
        uf = float(np.mean([f[0] for f in feet])); vf = float(np.mean([f[1] for f in feet]))
        sole = p.sole() if hasattr(p, "sole") else min(min(a[2], b[2] if b is not None else a[2]) - r for _, a, b, r, _ in p.all_shapes())
        sole -= p.base   # 「바닥높이」로 지정한 받침면 위를 0 으로 본다
        uh, vh, zh = cam.proj(p.hc); hpx = 2 * cam.fp * p.head_r() / zh if zh > NEAR else None
        hw = None if hpx is None else hpx / W
        gerr = ang(p.hf, p.target - p.hc)
        q = {"머리꼭대기": [round(ut, 1), round(vt, 1)] if np.isfinite(ut) else None, "발": [round(uf, 1), round(vf, 1)] if np.isfinite(uf) else None,
             "키비율": round((vf - vt) / H, 3) if np.isfinite(vf) and np.isfinite(vt) else None, "발화면안": all(foot_in),
             "머리폭비율": None if hw is None else round(hw, 3), "머리폭px": None if hpx is None else round(hpx, 1),
             "머리폭짧은변비율": None if hpx is None else round(hpx / short_side(), 3), "머리가운데": [round(uh, 1), round(vh, 1)] if np.isfinite(uh) else None,
             "발바닥높이m": round(float(sole), 4), "키m": p.h, "몸방향": round(p.dir, 1), "보이는비율": round(vis[p.id][0] / max(1, vis[p.id][1]), 3), "화면점유": round(vis[p.id][0] / (W * H), 3),
             "얼굴보이는점수": head_vis[p.id], "시선오차도": round(gerr, 1), "카메라와시선각": round(ang(p.hf, cam.C - p.hc), 1)}
        for c in ("무릎", "엉덩이", "가슴"):
            u, v, z = cam.proj(p.cut(c)); q[c + "y비율"] = round(v / H, 3) if np.isfinite(v) else None
        q["바닥높이m"] = p.base
        if getattr(p, "상자", False): q["종류"] = "상자"; q["무릎y비율"] = None   # 상자 인형엔 무릎이 없다
        P_[p.id] = q
    res["인물"] = P_
    res["시선"] = {}
    for a in persons:
        for b in persons:
            if a is b: continue
            res["시선"][f"{a.id}→{b.id}"] = round(ang(a.hf, b.eye() - a.hc), 1)
    # 자체 검사
    fails = []
    for p in persons:
        if abs(P_[p.id]["발바닥높이m"]) > 0.002: fails.append(f"{p.id} 발바닥 높이 {P_[p.id]['발바닥높이m']}m(뜸)")
        if P_[p.id]["시선오차도"] > 15: fails.append(f"{p.id} 시선이 대상에서 {P_[p.id]['시선오차도']}도(몸 방향을 대상 쪽으로)")
        if p.spec.get("시선") not in (None, "카메라") and P_[p.id]["카메라와시선각"] < 15 and P_[p.id]["보이는비율"] > 0.05 \
                and ang(p.target - p.hc, cam.C - p.hc) > 25:
            fails.append(f"{p.id} 카메라를 정면으로 봄(대상은 다른 쪽)")
    if isinstance(main, Person):
        m = P_[main.id]; ht = m["머리꼭대기"]; hc_ = m["머리가운데"]
        inside = lambda pt: pt is not None and 0 <= pt[0] < W and 0 <= pt[1] < H
        if angle == "바로 위":
            for p in tpersons:
                if not inside(P_[p.id]["머리가운데"]) or not P_[p.id]["발화면안"]: fails.append(f"바로 위: {p.id} 이(가) 화면 밖")
        elif size in ("전신", "원경"):
            lo, hi = (0.70, 0.90) if size == "전신" else (0.2, 0.45)
            if len(tpersons) >= 2:   # 여럿: 무리 전체(가장 높은 머리 꼭대기 ~ 가장 낮은 발)의 높이 비율로 본다
                tops = [P_[p.id]["머리꼭대기"][1] for p in tpersons if P_[p.id]["머리꼭대기"]]; fts = [P_[p.id]["발"][1] for p in tpersons if P_[p.id]["발"]]
                gr = round((max(fts) - min(tops)) / H, 3) if tops and fts else None; res["무리키비율"] = gr
                if not (gr and lo <= gr <= hi): fails.append(f"{size}: 무리 키비율 {gr}(기대 {lo}~{hi})")
                for p in tpersons:
                    if not P_[p.id]["발화면안"] or not inside(P_[p.id]["머리꼭대기"]): fails.append(f"{size}: {p.id} 머리·발이 화면 밖")
            else:
                if not (m["키비율"] and lo <= m["키비율"] <= hi): fails.append(f"{size}: 키비율 {m['키비율']}(기대 {lo}~{hi})")
                if not m["발화면안"] or not inside(ht): fails.append(f"{size}: 머리·발이 화면 밖")
        elif size in ("무릎", "허리", "가슴"):
            cut = {"무릎": "무릎", "허리": "엉덩이", "가슴": "가슴"}[size]; cy = m[cut + "y비율"]
            if not inside(ht): fails.append(f"{size}: 머리 꼭대기가 화면 밖")
            if cy is None or not (0.85 <= cy <= 1.12): fails.append(f"{size}: {cut} 자리 {cy}(기대 0.85~1.12)") if not getattr(main, "상자", False) else None
            box = getattr(main, "상자", False)   # 상자 인형은 바닥 접촉면이 보여도 전신 취급을 하지 않음
            if m["발화면안"] and not box: fails.append(f"{size}: 발이 화면에 들어옴(전신처럼 보임)")
            if size == "가슴" and not box and (m["엉덩이y비율"] or 0) < 1.0: fails.append("가슴: 엉덩이가 화면 안(상체만이어야)")
        elif size in ("얼굴", "아주 가까이"):
            need = (NEED_HEAD_WIDE if W > H else NEED_HEAD)[size]   # 짧은 변 기준(세로 화면은 곧 가로 폭 기준 — 옛 값과 같음)
            if (m["머리폭짧은변비율"] or 0) < need: fails.append(f"{size}: 머리 폭 {m['머리폭짧은변비율']}(짧은 변 기준, 기대 {need} 이상)")
            if not inside(hc_): fails.append(f"{size}: 머리 가운데가 화면 밖")
            if (m["무릎y비율"] or 9) < 1.0: fails.append(f"{size}: 무릎까지 보임")
        for p in tpersons:
            if angle == "어깨 너머" and p is not tpersons[0]:
                pv = P_[p.id]["화면점유"]; hx = (P_[p.id]["머리가운데"] or [0])[0]
                if not (0.03 <= pv <= 0.45) or 0.25 * W < hx < 0.75 * W:
                    fails.append(f"어깨 너머: {p.id} 이(가) 화면 가장자리에 걸려야 함(점유 {pv}, 머리 x {hx})")
                continue
            if angle != "바로 위" and not inside(P_[p.id]["머리가운데"]): fails.append(f"{p.id} 머리가 화면 밖")
            if angle not in ("뒷모습",) and P_[p.id]["얼굴보이는점수"] < 200: fails.append(f"{p.id} 얼굴이 거의 안 보임")
        if angle == "어깨 너머" and head_vis[main.id] < 0.5 * (math.pi * (P_[main.id]["머리폭비율"] or 0) ** 2 * W * W / 4) * 0.55:
            fails.append(f"어깨 너머: {main.id} 얼굴이 앞사람에 많이 가림")
    else:
        u, v, z = cam.proj(scene["점"](shot["카메라"]["보는대상"][0]) if not isinstance(main, np.ndarray) else main)
    if size == "끼워 넣기":
        tgt = cam.L; u, v, z = cam.proj(tgt); wd = 2 * z * math.tan(math.radians(cam.hfov()) / 2)
        res["끼워넣기"] = {"대상화면": [round(u, 1), round(v, 1)], "화면실제폭m": round(wd, 3)}
        if not (0.25 * W <= u <= 0.75 * W and 0.25 * H <= v <= 0.75 * H): fails.append("끼워 넣기: 대상이 가운데에 없음")
        if wd > 0.6 and not shot["카메라"].get("풍경"):   # 풍경 컷(건물 전체·거리)은 「풍경」: true 로 넓은 폭을 허용
            fails.append(f"끼워 넣기: 화면 폭 {wd:.2f}m(0.6 이하)")
    if W > H and isinstance(main, Person) and len(tpersons) >= 2 and angle not in ("어깨 너머", "바로 위"):
        # 가로 화면 기준: 여럿을 나란히 잡는 장은 물러나지 않고(세로 화면처럼 크기가 무너지지 않고) 모두 가로 8~92% 안에
        for p in tpersons:
            hc_p = P_[p.id]["머리가운데"]
            if hc_p is None or not (0.08 * W <= hc_p[0] <= 0.92 * W): fails.append(f"가로 화면: {p.id} 머리가 좌우 가장자리(8% 밖)")
        if any("물러남" in n for n in note): fails.append("가로 화면: 두 사람을 넣으려고 물러남(크기 기준이 무너짐 — 자리 간격을 좁힐 것)")
    # ── 눈으로 보면 걸리는 것들(2026-11-30 작화 검수에서 자동 검사가 놓친 자리) ──
    fails += eye_checks(cam, scene, size, angle, main, tpersons, P_, ID, vis, res, bool(shot.get("검사완화")))
    if (shot.get("카메라") or {}).get("묶음"):   # 덧붙임(2026-12-01 시점 묶음): 크기 규칙을 묶음 규칙(인물키·발·하늘·방 밖 비율)으로
        import camera_presets as CP; fails = CP.check(shot, scene, cam, ID, res, fails)
    res.update(shorts_safe(cam, main, tpersons, P_))
    res["검사"] = {"통과": not fails, "걸림": fails}
    real = [p for p in persons if p.spec.get("종류") != "상자"]   # 통장 같은 상자 인형은 축 기준에서 뺀다
    tr = [p for p in tpersons if p.spec.get("종류") != "상자"]
    if len(tr) >= 2: pair = tr[:2]
    elif len(tr) == 1 and len(real) >= 2:   # 한 사람 장: 시선이 가는 인물(통장 같은 상자 포함)과 잇는 시선 축, 없으면 다른 사람
        gz = tr[0].spec.get("시선"); gp = [p for p in persons if p is not tr[0] and isinstance(gz, str) and p.id == gz]
        pair = [tr[0], gp[0]] if gp else [tr[0], [p for p in real if p is not tr[0]][0]]
    else: pair = None   # 물건·상자 인형만 잡는 끼워 넣기/가슴은 축 검사에서 제외(어느 쪽에서 봐도 사람 좌우가 안 뒤집힘)
    if pair:   # 180도 규칙 확인용: 장면 주인공 두 사람을 잇는 축의 어느 쪽에 카메라가 있나(묶음에서 비교)
        a_, b_ = pair; ln = b_.pos - a_.pos; v = cam.C - (a_.pos + b_.pos) / 2
        res["축"] = {"쌍": [a_.id, b_.id], "쪽": int(np.sign(ln[0] * v[1] - ln[1] * v[0])),
                     "자리": [[round(float(x), 2) for x in a_.pos[:2]], [round(float(x), 2) for x in b_.pos[:2]]]}   # 자리가 다르면 다른 장면(축이 새로 생김)
    return res

PID = {nm: j for j, nm in enumerate(("몸통", "목", "오른팔", "왼팔", "다리", "발", "얼굴", "머리카락", "눈", "코", "가슴표", "발끝"))}   # render 의 부위 번호와 같게
FACE_SIZES = ("얼굴", "아주 가까이", "가슴", "허리", "무릎")   # 얼굴이 보여야 하는 크기
def eye_checks(cam, scene, size, angle, main, tpersons, P_, ID, vis, res, relax=False):
    """눈검수에서 잡힌 것을 기계로: ① 가장자리 잘림 ② 인물 겹침 ③ 얼굴 방향(뒤통수만) ④ 올려보기 숙임 상한 ⑤ 인형 색.
    어깨 너머의 가까운 사람·뒷모습·바로 위·끼워 넣기·상자 인형(통장)은 일부 항목에서 뺀다."""
    f = []
    for p in scene["인물"]:   # ⑤ 인형 색이 인물 정의와 다름
        if p.id in KEY and tuple(int(c) for c in p.color) != tuple(KEY[p.id]["색"]):
            f.append(f"{p.id} 인형 색 {tuple(int(c) for c in p.color)} 가 인물 정의 {KEY[p.id]['색']} 와 다름")
    if relax: return f   # 자체검사용 시험 장(일부러 인물을 가까이·가장자리에 둠)은 색만 본다
    pitch = cam.pitch()
    if angle == "올려보기" and pitch > UP_PITCH_MAX: f.append(f"올려보기 숙임각 {pitch:.0f}도(상한 +20도 — 높낮이각을 낮출 것)")  # ④
    if not isinstance(main, Person) or angle == "바로 위" or size == "끼워 넣기": return f
    focus = [p for p in tpersons if not (angle == "어깨 너머" and p is not tpersons[0])]
    J = None
    try: J = screen_joints(cam, scene["인물"])
    except Exception: pass
    two = len(tpersons) >= 2 and angle != "어깨 너머"
    for p in focus:
        q = P_[p.id]
        if getattr(p, "상자", False) or not q["머리가운데"] or q["머리폭px"] is None: continue
        hx, hy = q["머리가운데"]; r = q["머리폭px"] / 2
        # ① 가장자리 잘림
        if size != "아주 가까이":
            if hy - r < 0.0 * H + 2 or q["머리꼭대기"][1] < 0.012 * H: f.append(f"{p.id} 머리가 화면 위 가장자리에 닿거나 잘림(머리 꼭대기 y {q['머리꼭대기'][1]})")
            if hx - r * 1.12 < 0.012 * W or hx + r * 1.12 > 0.988 * W: f.append(f"{p.id} 머리가 좌우 가장자리에 닿거나 잘림")
        if two and not (0.14 * W <= hx <= 0.86 * W): f.append(f"{p.id} 이(가) 화면 양끝으로 밀림(머리 x {hx:.0f})")
        if J and p.id in J and size in ("원경", "전신", "무릎", "허리", "가슴"):
            pt = J[p.id]["점"]
            for n, lab in (("1", "목"), ("2", "오른어깨"), ("5", "왼어깨")):
                if n in pt and not (0.005 * W <= pt[n][0] <= 0.995 * W): f.append(f"{p.id} {lab} 가 좌우로 잘림(몸통이 가장자리 밖)"); break
            for n, lab in (("4", "오른손"), ("7", "왼손")):
                if n in pt and pt[n][1] < 0 and pt[n][1] < hy: f.append(f"{p.id} 든 {lab} 이 화면 위로 잘림"); break
            for n, lab in (("4", "오른손"), ("7", "왼손")):
                if n in pt and 0 <= pt[n][1] <= H and not (0 <= pt[n][0] <= W): res["주의"].append(f"{p.id} {lab} 이 좌우로 화면 밖(든 팔이 잘렸는지 확인)")
        # ③ 얼굴 방향·얼굴 보임
        if angle != "뒷모습" and size in FACE_SIZES:
            if q["카메라와시선각"] > 105: f.append(f"{p.id} 카메라에 뒤통수·이마만 보임(얼굴 방향과 카메라 {q['카메라와시선각']}도)")
            area = math.pi * r * r
            if area > 0 and q["얼굴보이는점수"] / area < 0.10 and size != "아주 가까이" and len(tpersons) == 1: f.append(f"{p.id} 얼굴이 보이는 면이 머리의 {q['얼굴보이는점수'] / area * 100:.0f}%뿐")
            if ID is not None and size in ("얼굴", "아주 가까이", "가슴"):
                pi = [x.id for x in scene["인물"]].index(p.id); fid = 1000 + pi * 20 + PID["얼굴"]
                ys, xs = np.nonzero(ID == fid)
                if len(xs) > 200 and not (0.2 * W <= xs.mean() <= 0.8 * W): f.append(f"{p.id} 얼굴 면이 화면 가장자리 쪽에 치우침(얼굴 중심 x {xs.mean():.0f})")
        # ② 인물 겹침
        if ID is not None:
            pi = [x.id for x in scene["인물"]].index(p.id); lo, hi = 1000 + pi * 20, 1020 + pi * 20
            yy, xx = np.ogrid[:H, :W]; disk = (xx - hx) ** 2 + (yy - hy) ** 2 <= (r * 0.9) ** 2
            if disk.any():
                other = (ID[disk] >= 1000) & ~((ID[disk] >= lo) & (ID[disk] < hi))
                own = ((ID[disk] >= lo) & (ID[disk] < hi)).mean()
                if other.mean() > 0.15: f.append(f"{p.id} 얼굴 앞을 다른 인물이 {other.mean() * 100:.0f}% 가림")
                elif own < 0.55 and 0 <= hx < W and 0 <= hy < H: f.append(f"{p.id} 얼굴이 물건에 가림(머리 원의 {own * 100:.0f}%만 보임)")
            if len(tpersons) == 1 and size in FACE_SIZES:
                oth = ((ID >= 1000) & ~((ID >= lo) & (ID < hi))).mean()
                if oth > 0.12: res["주의"].append(f"한 사람 장인데 다른 인물이 화면의 {oth * 100:.0f}% 를 차지(얼굴만 가리지 않으면 통과 — 눈으로 확인)")
    for p in scene["인물"]:   # 통장 같은 상자 인형이 이야기의 주체인 장: 다른 인물 몸에 가려 안 보이면 안 됨
        if getattr(p, "상자", False) and vis[p.id][1] > 400 and vis[p.id][0] / vis[p.id][1] < 0.7 and size not in ("바로 위",):
            f.append(f"{p.id} 이(가) 다른 인물·물건에 {100 - vis[p.id][0] * 100 // vis[p.id][1]}% 가려져 안 보임")
    return f

def shorts_safe(cam, main, tpersons, P_):
    """쇼츠(9:16) 세로 자르기 안전 영역: 높이 그대로 두고 너비 = 높이×9/16 인 띠. 가운데 띠 안에 주인공 머리(가운데 ± 반지름)가 다 들어오면 안전.
    벗어나면 머리가 띠 가운데 오도록(화면 밖으로는 못 나가게) 자를 가운데 x 를 적는다. 끼워 넣기(사람 아님)는 대상 점 기준."""
    sw = H * 9 / 16
    if isinstance(main, Person) and P_.get(main.id, {}).get("머리가운데"):
        u = P_[main.id]["머리가운데"][0]; r = (P_[main.id]["머리폭px"] or 0) / 2; who = main.id
    else:
        u, _, _ = cam.proj(cam.L); r = 0.0; who = "대상점"
    out = {"쇼츠띠너비": round(sw, 1), "쇼츠기준": who}
    if sw >= W:   # 이미 9:16 보다 좁은 화면 — 자를 것 없음
        out.update({"쇼츠안전": True, "쇼츠자르기중심x": round(W / 2, 1), "쇼츠옮김px": 0.0}); return out
    if not np.isfinite(u):
        out.update({"쇼츠안전": False, "쇼츠자르기중심x": round(W / 2, 1), "쇼츠옮김px": 0.0, "쇼츠주의": "주인공 머리가 화면 밖"}); return out
    l0 = W / 2 - sw / 2
    safe = l0 <= u - r and u + r <= l0 + sw
    cx = W / 2 if safe else min(max(u, sw / 2), W - sw / 2)
    out.update({"쇼츠안전": bool(safe), "쇼츠자르기중심x": round(cx, 1), "쇼츠옮김px": round(cx - W / 2, 1)})
    if not safe:
        out["쇼츠주의"] = (f"머리 폭 {2 * r:.0f}px 가 띠 {sw:.0f}px 보다 넓음" if 2 * r > sw else
                         f"가운데 띠 밖 — 자를 띠를 {'오른' if cx > W / 2 else '왼'}쪽으로 {abs(cx - W / 2):.0f}px 옮길 것")
        if 2 * r <= sw and not (cx - sw / 2 <= u - r and u + r <= cx + sw / 2): out["쇼츠주의"] += "(화면 끝이라 옮겨도 머리 일부 잘림)"
    out_of = [p.id for p in tpersons if P_.get(p.id, {}).get("머리가운데") and not (cx - sw / 2 <= P_[p.id]["머리가운데"][0] <= cx + sw / 2)]
    if out_of: out["쇼츠띠밖인물"] = out_of
    return out

def plan_view(scene, cam, size=300):
    """위에서 본 배치도(모음표용): 방·격자·가구·인물(몸 방향 화살표·시선 선)·카메라(화각 부채꼴)."""
    room = scene["방"]; RW, RD = room["가로"], room["세로"]
    pts = [np.array([0, 0]), np.array([RW, RD]), cam.C[:2]]
    lo = np.min(pts, 0) - 0.4; hi = np.max(pts, 0) + 0.4; sc = size / max(hi - lo)
    im = Image.new("RGB", (size, size), (255, 255, 255)); d = ImageDraw.Draw(im)
    T = lambda p: ((p[0] - lo[0]) * sc, size - (p[1] - lo[1]) * sc)
    for x in np.arange(0, RW + 1e-6, 0.5): d.line([T((x, 0)), T((x, RD))], fill=(225, 225, 225))
    for y in np.arange(0, RD + 1e-6, 0.5): d.line([T((0, y)), T((RW, y))], fill=(225, 225, 225))
    d.rectangle([T((0, RD)), T((RW, 0))], outline=(90, 90, 90), width=2)
    for fi, f in enumerate(scene.get("가구") or []):
        sx, sy = f.get("크기", [1, 0.6])[:2]; cx, cy = f["자리"][:2]
        a = math.radians(float(f.get("방향", 0))); ex = np.array([math.cos(a), -math.sin(a)]); ey = np.array([math.sin(a), math.cos(a)])
        cs = [np.array([cx, cy]) + ex * sx / 2 * i + ey * sy / 2 * j for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        d.polygon([T(c) for c in cs], fill=FURN_COL[fi % 4], outline=(90, 90, 90))
    for p in scene["인물"]:
        c = T(p.pos); r = 0.16 * sc
        d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=p.color)
        d.line([c, T(p.pos[:2] + p.bf[:2] * 0.35)], fill=(40, 40, 40), width=2)
        g = nrm(p.hf * np.array([1, 1, 0]))
        d.line([T(p.hc[:2]), T(p.hc[:2] + g[:2] * 0.8)], fill=p.color, width=1)
    c = T(cam.C[:2]); fh = nrm(cam.f * np.array([1, 1, 0])) if abs(cam.f[2]) < 0.98 else nrm(cam.u * np.array([1, 1, 0]))
    hf = math.radians(cam.hfov() / 2)
    for s in (-1, 1):
        rv = np.array([fh[0] * math.cos(s * hf) - fh[1] * math.sin(s * hf), fh[0] * math.sin(s * hf) + fh[1] * math.cos(s * hf)])
        d.line([c, T(cam.C[:2] + rv * 1.6)], fill=(200, 60, 60), width=1)
    d.ellipse([c[0] - 5, c[1] - 5, c[0] + 5, c[1] + 5], fill=(200, 60, 60))
    return im

def screen_joints(cam, persons_all):
    """(덧붙임 2026-11-30, 따름 검사용) 인물별 화면 관절 좌표 — 오픈포즈 18점 번호(skeleton_img 와 같은 점·같은 보임 규칙).
    기존 출력·계산은 그대로 두고 검수 JSON 에 「관절」 칸만 더한다. 화면 밖 점도 좌표는 적는다(안/밖은 받는 쪽이 판단)."""
    out = {}
    for pr in persons_all:
        J = pr.J; s = pr.s
        pts3 = {1: J["neck"], 2: J["rsho"], 3: J["relb"], 4: J["rwri"], 5: J["lsho"], 6: J["lelb"], 7: J["lwri"], 8: J["rhip"], 9: J["rkne"],
                10: J["rank"], 11: J["lhip"], 12: J["lkne"], 13: J["lank"], 0: pr.hc + pr.hf * 92 * s}
        toC = nrm(cam.C - pr.hc)
        if pr.hf @ toC > -0.2:
            pts3[14] = pr.hc + (pr.hf * 88 - pr.hl * 38 + pr.hu * 22) * s; pts3[15] = pr.hc + (pr.hf * 88 + pr.hl * 38 + pr.hu * 22) * s
        else: del pts3[0]
        if -pr.hl @ toC > -0.3: pts3[16] = pr.hc + (-pr.hl * 98 + pr.hu * 8) * s
        if pr.hl @ toC > -0.3: pts3[17] = pr.hc + (pr.hl * 98 + pr.hu * 8) * s
        k = {}
        for i, p in pts3.items():
            u, v, z = cam.proj(p)
            if np.isfinite(u) and np.isfinite(v): k[str(i)] = [round(float(u), 1), round(float(v), 1)]
        out[pr.id] = {"점": k, "앉음": bool(pr.sitting), "색": [int(c) for c in pr.color]}
    return out

def run_shot(shot, out_dir):
    prev = (W, H); set_screen(screen_of(shot))
    try: return _run_shot(shot, out_dir)
    finally: set_screen(prev)

def _run_shot(shot, out_dir):
    scene, cam, size, angle, main, tpersons, note, warn = build(shot)
    col, dep, vis, head_vis, ID = render(scene, cam, scene["인물"])
    sid = str(shot.get("id") or "장")
    pre = os.path.join(out_dir, sid)
    Image.fromarray(col).save(pre + "_배치.png")
    Image.fromarray(np.stack([dep] * 3, -1)).save(pre + "_깊이.png")
    skeleton_img(cam, scene["인물"]).save(pre + "_뼈대.png")
    res = measure(shot, scene, cam, size, angle, main, tpersons, note, warn, vis, head_vis, ID)
    res["파일"] = {"배치": pre + "_배치.png", "깊이": pre + "_깊이.png", "뼈대": pre + "_뼈대.png"}
    if shot.get("설명"): res["설명"] = shot["설명"]
    try: res["관절"] = screen_joints(cam, scene["인물"])   # 덧붙임(따름 검사용)
    except Exception as e: res["관절오류"] = str(e)[:200]
    with open(pre + "_검수.json", "w", encoding="utf-8") as f: json.dump(res, f, ensure_ascii=False, indent=1)
    return res, plan_view(scene, cam)

# ───────────────────────── 모음표 ─────────────────────────
def _font(sz):
    for p in (r"C:\Windows\Fonts\malgun.ttf", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
              "/usr/share/fonts/truetype/nanum/NanumGothic.ttf", "/System/Library/Fonts/AppleSDGothicNeo.ttc"):
        if os.path.exists(p):
            try: return ImageFont.truetype(p, sz)
            except Exception: pass
    return ImageFont.load_default()

def contact(results, plans, out_path):
    tw, th = 300, 450; pw = 300; pad = 14; head = 92
    cols = min(3, len(results)); rows = math.ceil(len(results) / cols)
    cell_w = tw + pw + pad; cell_h = th + head + pad
    im = Image.new("RGB", (cols * cell_w + pad, rows * cell_h + pad), (255, 255, 255)); d = ImageDraw.Draw(im)
    f1, f2 = _font(18), _font(14)
    for i, (r, pl) in enumerate(zip(results, plans)):
        x0 = pad + (i % cols) * cell_w; y0 = pad + (i // cols) * cell_h
        g = Image.open(r["파일"]["배치"]); sc_ = min(tw / g.width, th / g.height); gw, gh = int(g.width * sc_), int(g.height * sc_)
        g = g.resize((gw, gh)); im.paste(g, (x0, y0 + head))
        im.paste(pl, (x0 + tw + 6, y0 + head)); dp = Image.open(r["파일"]["깊이"]).resize((tw // 3, th // 3)); im.paste(dp, (x0 + tw + 6, y0 + head + pw + 8))
        d.rectangle([x0, y0 + head, x0 + gw - 1, y0 + head + gh - 1], outline=(28, 31, 27))
        if gw > gh and r.get("쇼츠띠너비"):   # 가로 화면: 쇼츠로 자를 띠를 가는 선으로
            cx_ = r["쇼츠자르기중심x"] * sc_; hw_ = r["쇼츠띠너비"] * sc_ / 2
            for xx in (cx_ - hw_, cx_ + hw_): d.line([x0 + xx, y0 + head, x0 + xx, y0 + head + gh - 1], fill=(31, 94, 46) if r.get("쇼츠안전") else (180, 40, 40))
        ok = r["검사"]["통과"]
        d.text((x0, y0), f"{r['id']}  ·  {r['크기']} · {r['각도']} · {r['화면'][0]}x{r['화면'][1]}", fill=(28, 31, 27), font=f1)
        c = r["카메라"]
        d.text((x0, y0 + 26), f"카메라 높이 {c['높이']:.2f}m · 숙임 {c['숙임각']:+.0f}도 · 화각 {c['세로화각']:.0f}도 · 지평선 {r['지평선']['비율']}", fill=(107, 112, 103), font=f2)
        ks = " · ".join(f"{k} 키{v['키비율']} 머리폭{v['머리폭비율']}" for k, v in r["인물"].items())
        d.text((x0, y0 + 46), ks[:70], fill=(107, 112, 103), font=f2)
        warn = [w for w in r["주의"] if "180도" in w]
        msg = ("검사 통과" if ok else "걸림: " + " / ".join(r["검사"]["걸림"])) + ("  |  " + warn[0] if warn else "")
        d.text((x0, y0 + 66), msg[:60], fill=(31, 94, 46) if ok and not warn else (180, 40, 40), font=f2)
    im.save(out_path)

def load_shots(path):
    with open(path, encoding="utf-8") as f: data = json.load(f)
    if isinstance(data, dict) and "장" in data: return [_merge(data.get("공통"), s) for s in data["장"]]
    if isinstance(data, dict): return [data]
    return data

def run_batch(list_path, out_dir):
    global _LOG
    os.makedirs(out_dir, exist_ok=True); _LOG = os.path.join(out_dir, "scene3d_기록.txt")
    try:
        with Lock(out_dir):
            shots = load_shots(list_path); results, plans = [], []
            log("시작", list_path, f"{len(shots)}장")
            for s in shots:
                try:
                    r, pl = run_shot(s, out_dir); results.append(r); plans.append(pl)
                    log(" ", r["id"], r["크기"], r["각도"], "통과" if r["검사"]["통과"] else "걸림 " + " / ".join(r["검사"]["걸림"]))
                except Exception as e:
                    import traceback; log("  실패", s.get("id"), repr(e)); log(traceback.format_exc())
            sides = {}
            for r in results:   # 같은 두 인물의 장들끼리 카메라가 축을 넘나들면 경고(180도 규칙)
                if r.get("축"):   # 같은 두 사람이 같은 자리에 선 장끼리만 비교(자리가 바뀐 장면은 새 축)
                    ps = {i: tuple(p) for i, p in zip(r["축"]["쌍"], r["축"]["자리"])}
                    sides.setdefault((tuple(sorted(r["축"]["쌍"])), tuple(ps[i] for i in sorted(ps))), []).append(r)
            for (k, _pp), rs in sides.items():
                sg = [r["축"]["쪽"] * (1 if r["축"]["쌍"][0] == k[0] else -1) for r in rs]
                if len(set(x for x in sg if x)) > 1:
                    maj = max(set(sg), key=sg.count)
                    for r, x in zip(rs, sg):
                        if x and x != maj: r["주의"].append(f"180도 규칙: {k[0]}·{k[1]} 축을 넘음(다른 장과 반대쪽)"); log("  경고", r["id"], "축 넘음")
            if results:
                contact(results, plans, os.path.join(out_dir, "모음표.png"))
                with open(os.path.join(out_dir, "검수_전체.json"), "w", encoding="utf-8") as f: json.dump(results, f, ensure_ascii=False, indent=1)
            n_ok = sum(r["검사"]["통과"] for r in results)
            log("끝", f"{len(results)}장 중 통과 {n_ok}")
            return results
    except FileExistsError:
        log("이미 도는 중(잠금)", out_dir); return None

# ───────────────────────── 자체 검사 ─────────────────────────
def self_test(out_dir=None):
    import tempfile
    out_dir = out_dir or tempfile.mkdtemp(prefix="scene3d_")
    base = {"방": {"가로": 4.0, "세로": 3.5, "높이": 2.4}, "가구": [{"종류": "책상", "자리": [3.2, 2.8], "크기": [1.2, 0.6, 0.75]}],
            "인물": [{"누구": "sae", "자리": [1.7, 1.4], "자세": "서기", "시선": "sin"}, {"누구": "sin", "자리": [2.3, 1.4], "자세": "한팔들기", "시선": "sae"}]}
    shots = []
    for sz in ("전신", "무릎", "허리", "가슴", "얼굴", "아주 가까이"):
        for an in ("눈높이", "올려보기", "내려보기", "옆", "뒷모습", "기울임"):
            if an == "뒷모습" and sz in ("얼굴", "아주 가까이"): continue
            shots.append(dict(base, id=f"검사_{sz}_{an}".replace(" ", ""), 카메라={"크기": sz, "각도": an, "보는대상": ["sae"]}))
    shots.append(dict(base, id="검사_두사람_허리", 카메라={"크기": "허리", "각도": "눈높이", "보는대상": ["sae", "sin"]}))
    ots = dict(base, 인물=[base["인물"][0], dict(base["인물"][1], 자세="서기")])
    shots.append(dict(ots, id="검사_어깨너머", 카메라={"크기": "얼굴", "각도": "어깨 너머", "보는대상": ["sae", "sin"]}))
    shots.append(dict(base, id="검사_바로위", 카메라={"크기": "전신", "각도": "바로 위", "보는대상": ["sae", "sin"]}))
    shots.append(dict(base, id="검사_끼워넣기", 카메라={"크기": "끼워 넣기", "각도": "내려보기", "보는대상": ["책상"]}))
    # (덧붙임) 상자 인형 + 바닥높이(책상 위) + 삿대질 손가락 + 휴대폰 세움각
    desk = {"종류": "상자", "누구": "통장", "자리": [3.2, 2.8], "키": 0.30, "색": [150, 205, 150], "자세": "두팔들기", "시선": "sae", "바닥높이": 0.75}
    for sz in ("가슴", "얼굴", "아주 가까이"):
        shots.append(dict(base, id=f"검사_상자_{sz}".replace(" ", ""), 인물=[base["인물"][0], desk], 카메라={"크기": sz, "각도": "눈높이", "보는대상": ["통장"], "방위": 200}))
    shots.append(dict(base, id="검사_상자_고개숙임", 인물=[base["인물"][0], dict(desk, 자세="고개숙이기")], 카메라={"크기": "가슴", "각도": "내려보기", "보는대상": ["통장"], "방위": 200}))
    shots.append(dict(base, id="검사_바닥높이_사람", 인물=[dict(base["인물"][0], 바닥높이=0.2), base["인물"][1]], 카메라={"크기": "전신", "각도": "눈높이", "보는대상": ["sae"]}))
    shots.append(dict(base, id="검사_삿대질", 인물=[dict(base["인물"][0], 자세="한팔들기", 손목표={"오른손": [2.0, 1.4, 1.3]}, 손가락="오른"), base["인물"][1]],
                      카메라={"크기": "끼워 넣기", "각도": "올려보기", "보는대상": ["sae.손가락"], "방위": 180, "폭": 0.25}))
    shots.append(dict(base, id="검사_휴대폰기울임", 가구=[{"종류": "휴대폰", "자리": [2.0, 1.4], "크기": [0.08, 0.16, 0.01], "바닥": 1.0, "방향": 180, "세움각": 50}],
                      카메라={"크기": "끼워 넣기", "각도": "눈높이", "보는대상": ["휴대폰"], "방위": 90, "높낮이각": 30, "폭": 0.3}))
    for nm in list(P.POSES) + list(POSE3):
        shots.append(dict(base, id=f"검사_자세_{nm}", 인물=[{"누구": "sae", "자리": [1.7, 1.4], "자세": nm, "몸방향": 90}], 카메라={"크기": "전신", "보는대상": ["sae"]}))
    # 4:3 본편 판(1152×864) — 같은 크기·각도 기준이 가로 화면에서도 맞는지 + 가로 화면용(두 사람 나란히) 구도
    n_old = len(shots); F43 = list(SCREEN_43)
    for sz in ("원경", "전신", "무릎", "허리", "가슴", "얼굴", "아주 가까이"):
        for an in ("눈높이", "올려보기", "내려보기", "옆", "뒷모습", "기울임"):
            if an == "뒷모습" and sz in ("얼굴", "아주 가까이"): continue
            if sz == "원경" and an != "눈높이": continue
            shots.append(dict(base, id=f"검사43_{sz}_{an}".replace(" ", ""), 화면=F43, 카메라={"크기": sz, "각도": an, "보는대상": ["sae"]}))
    for sz in ("전신", "무릎", "허리", "가슴"):
        shots.append(dict(base, id=f"검사43_두사람_{sz}", 화면=F43, 카메라={"크기": sz, "각도": "눈높이", "보는대상": ["sae", "sin"]}))
    shots.append(dict(base, id="검사43_두사람_가슴_내려보기", 화면=F43, 카메라={"크기": "가슴", "각도": "내려보기", "보는대상": ["sae", "sin"]}))
    shots.append(dict(ots, id="검사43_어깨너머", 화면=F43, 카메라={"크기": "얼굴", "각도": "어깨 너머", "보는대상": ["sae", "sin"]}))
    shots.append(dict(base, id="검사43_바로위", 화면=F43, 카메라={"크기": "전신", "각도": "바로 위", "보는대상": ["sae", "sin"]}))
    shots.append(dict(base, id="검사43_끼워넣기", 화면=F43, 카메라={"크기": "끼워 넣기", "각도": "내려보기", "보는대상": ["책상"]}))
    side = dict(base, 인물=[dict(base["인물"][0], 자리=[1.0, 1.4]), dict(base["인물"][1], 자리=[2.6, 1.4])])   # 쇼츠 띠 밖 시험: 두 사람을 멀리
    shots.append(dict(side, id="검사43_쇼츠띠밖", 화면=F43, 카메라={"크기": "전신", "각도": "눈높이", "보는대상": ["sae", "sin"]}))
    for sh in shots:   # 시험 장은 두 사람을 일부러 가까이·가장자리에 둔 것이 많음 → 눈검수 항목은 아래 「눈검수_」 장에서 따로 시험
        sh["검사완화"] = True
    shots.append(dict(base, id="눈검수_가장자리잘림", 화면=F43, 검사완화=False, 인물=[dict(base["인물"][0], 자리=[0.2, 1.4]), dict(base["인물"][1], 자리=[3.4, 1.4])], 카메라={"크기": "허리", "각도": "눈높이", "보는대상": ["sae", "sin"]}))
    os.makedirs(out_dir, exist_ok=True); p = os.path.join(out_dir, "자체검사_배치.json")
    with open(p, "w", encoding="utf-8") as f: json.dump(shots, f, ensure_ascii=False)
    res = run_batch(p, out_dir) or []
    neg = [r for r in res if r["id"].startswith("눈검수_")]   # 일부러 걸려야 하는 장
    bad = [r for r in res if not r["검사"]["통과"] and not r["id"].startswith("눈검수_")]
    extra = []
    for r in neg:
        if r["검사"]["통과"]: extra.append(f"{r['id']}: 걸려야 하는 장이 통과함(새 검수 항목이 안 걸림)")
    def must(c, msg):
        if not c: extra.append(msg)
    must(all(r["화면"] == list(DEFAULT_SCREEN) for r in res[:n_old]), "「화면」 없는 장은 832x1248 이어야")
    must(all(r["화면"] == F43 for r in res[n_old:]), "4:3 장의 검수 JSON 「화면」이 1152x864 가 아님")
    for r in res:
        must(all(k in r for k in ("쇼츠안전", "쇼츠자르기중심x", "쇼츠띠너비")), f"{r['id']} 쇼츠 칸 없음")
        w_, h_ = r["화면"]; sw = h_ * 9 / 16
        must(sw / 2 - 0.1 <= r["쇼츠자르기중심x"] <= w_ - sw / 2 + 0.1 or sw >= w_, f"{r['id']} 쇼츠 자르기 띠가 화면 밖")
        if r["쇼츠안전"]: must(abs(r["쇼츠자르기중심x"] - w_ / 2) < 0.2, f"{r['id']} 안전인데 띠를 옮김")
    for r in res[n_old:]:
        im_ = Image.open(r["파일"]["배치"]); must(im_.size == tuple(F43), f"{r['id']} 배치 그림 크기 {im_.size}")
        must(Image.open(r["파일"]["뼈대"]).size == tuple(F43) and Image.open(r["파일"]["깊이"]).size == tuple(F43), f"{r['id']} 뼈대·깊이 크기")
    byid = {r["id"]: r for r in res}
    t = byid.get("검사43_두사람_가슴", {})
    must(not any("물러남" in n for n in t.get("주의", [])), "4:3 두 사람 가슴: 물러나지 않고 들어와야")
    t = byid.get("검사43_쇼츠띠밖", {})
    hx = (t.get("인물", {}).get("sae", {}).get("머리가운데") or [0])[0]
    must(t and not t["쇼츠안전"] and (t["쇼츠옮김px"] > 0) == (hx > F43[0] / 2) and abs(t["쇼츠자르기중심x"] - min(max(hx, F43[1] * 9 / 32), F43[0] - F43[1] * 9 / 32)) < 1,
         f"쇼츠띠밖: 띠를 주인공 머리 쪽으로 옮겨 머리가 띠 가운데 와야(머리 x {hx}, 중심 {t.get('쇼츠자르기중심x')})")
    t = byid.get("검사43_얼굴_눈높이", {})
    must(t.get("쇼츠안전") is True, f"4:3 얼굴 근접은 쇼츠 띠 안에 머리가 들어와야({t.get('쇼츠주의')})")
    # 공통의 「화면」이 장마다 퍼지는가, 장의 「화면」이 공통을 덮는가
    ms = [_merge({"화면": F43}, {"id": "a"}), _merge({"화면": F43}, {"id": "b", "화면": [832, 1248]})]
    must(screen_of(ms[0]) == tuple(F43) and screen_of(ms[1]) == (832, 1248) and screen_of({}) == DEFAULT_SCREEN, "공통·장 「화면」 합치기")
    try: screen_of({"화면": [100, 50]}); must(False, "엉뚱한 화면 크기를 막아야")
    except ValueError: pass
    must((W, H) == DEFAULT_SCREEN, "장을 다 돈 뒤 화면이 기본값으로 돌아와야")
    print(f"자체 검사: {len(res)}장 중 통과 {len(res) - len(bad)} (4:3 {len(res) - n_old}장 포함) · 화면·쇼츠 확인 걸림 {len(extra)}")
    for r in bad: print("  걸림", r["id"], r["검사"]["걸림"])
    for x in extra: print("  걸림", x)
    return not bad and not extra and len(res) == len(shots)

if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] in ("--자체검사", "--selftest"):
        sys.exit(0 if self_test(sys.argv[2] if len(sys.argv) > 2 else None) else 1)
    if len(sys.argv) < 3:
        print(__doc__); sys.exit(2)
    r = run_batch(sys.argv[1], sys.argv[2])
    sys.exit(0 if r else 1)
