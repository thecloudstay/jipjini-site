# -*- coding: utf-8 -*-
r"""동작 기록(카네기멜런대 동작 기록 자료, BVH) → 4.5등신 자세 뼈대 칸 그림.

2026-11-30 대표 「손발 움직임·달리기·뛰기·발차기 공개 모음 — 적용」.
이용 허가: 카네기멜런대는 쓰임에 제한을 두지 않음(판매 제품에 넣기 가능, 자료 자체 되팔기만 금지).
변환본(cgspeed, Bruce Hahne)도 추가 제한 없음.

방식: 동작 기록에서 뼈마디 「방향」만 꺼내고, 길이는 서기_45.png 의 4.5등신 마디 길이(pose45.py)를 입힌다.
      카메라 쪽으로 기울어진 뼈는 그만큼 짧게(투영) 그려 앞뒤 깊이감을 살린다.
      정면·옆 두 방향, 동작마다 칸을 고르게 뽑는다(움직이는 만화 원화 뼈대로도 씀).

  python mocap45.py <bvh 폴더> <출력 폴더>
"""
import math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pose45 as P

MOTIONS = {   # 이름: (파일, 칸 수, 쓸 구간 비율)
    "달리기": ("09_01", 8, (0.0, 1.0)), "걷기": ("16_15", 8, (0.1, 0.9)), "제자리점프": ("13_39", 8, (0.0, 1.0)),
    "앞으로뛰기": ("13_11", 8, (0.0, 1.0)), "발차기": ("10_01", 8, (0.0, 1.0)), "주먹지르기": ("02_05", 8, (0.0, 1.0)),
    "손흔들기": ("13_26", 8, (0.0, 0.5)), "앉았다일어나기": ("13_01", 8, (0.0, 1.0)), "비질": ("13_23", 8, (0.1, 0.6)),
    "창문닦기": ("13_20", 8, (0.1, 0.6)),
    # 2026-11-30 대표 「소품을 들고 있는 것, 물건을 고르는 것, 일상」 — 같은 자료의 일상·소품 동작(79번 연기자 등)
    "물건고르기": ("79_16", 8, (0.05, 0.95)), "무거운상자옮기기": ("79_25", 8, (0.05, 0.95)), "전화받기": ("79_36", 8, (0.05, 0.95)),
    "전화걸기": ("79_37", 8, (0.05, 0.95)), "커피마시기": ("79_41", 8, (0.05, 0.95)), "물마시기": ("79_38", 8, (0.05, 0.95)),
    "밥먹기": ("79_12", 8, (0.05, 0.95)), "액자걸기": ("79_20", 8, (0.05, 0.95)), "페인트칠": ("79_43", 8, (0.05, 0.95)),
    "빗자루질": ("79_55", 8, (0.05, 0.95)), "칠판쓰기": ("79_31", 8, (0.05, 0.95)), "겉옷입기": ("79_23", 8, (0.05, 0.95)),
    "빵썰기": ("79_09", 8, (0.05, 0.95)), "반죽젓기": ("79_13", 8, (0.05, 0.95)), "화분심기": ("79_27", 8, (0.05, 0.95)),
    "악수": ("79_06", 8, (0.05, 0.95)), "허리숙여줍기": ("26_09", 8, (0.05, 0.95)), "허리숙여들기": ("26_10", 8, (0.05, 0.95)),
    "까치발로손뻗기": ("13_10", 8, (0.05, 0.95)), "사다리오르기": ("13_33", 8, (0.05, 0.95)), "대걸레질": ("14_13", 8, (0.05, 0.95)),
    "병따서마시기": ("13_08", 8, (0.05, 0.95)),
}
# 동작마다 손에 든 물건 꼬리표(뼈대만으로는 물건이 안 그려짐) — 그림 주문의 자세가 이 동작이면 지시어에 더함
PROPS = {"물건고르기": "holding product, looking at object in hand, shopping", "무거운상자옮기기": "carrying cardboard box, holding box, heavy",
         "전화받기": "holding phone, phone to ear, talking on phone", "전화걸기": "holding smartphone, looking at phone",
         "커피마시기": "holding mug, drinking coffee", "물마시기": "holding glass, drinking water", "밥먹기": "eating, holding spoon, bowl",
         "액자걸기": "holding picture frame, hanging picture on wall, arms up", "페인트칠": "holding paint roller, painting wall",
         "빗자루질": "holding broom, sweeping", "칠판쓰기": "writing on board, holding marker", "겉옷입기": "putting on jacket",
         "빵썰기": "holding knife, slicing bread, cutting board", "반죽젓기": "holding bowl, whisk, mixing", "화분심기": "holding potted plant, gardening, crouching",
         "악수": "handshake, reaching out hand", "허리숙여줍기": "bending over, picking up object from floor", "허리숙여들기": "bending over, lifting box",
         "까치발로손뻗기": "tiptoes, reaching up, arm up", "사다리오르기": "climbing ladder", "대걸레질": "holding mop, mopping floor",
         "병따서마시기": "holding bottle, drinking", "비질": "holding broom, sweeping", "창문닦기": "holding cloth, wiping window"}

def parse(path):
    lines = open(path, encoding="utf-8", errors="ignore").read().split("\n")
    joints, stack, order, i = {}, [], [], 0
    while not lines[i].strip().startswith("MOTION"):
        t = lines[i].split()
        if t and t[0] in ("ROOT", "JOINT", "End"):
            name = t[1] if t[0] != "End" else stack[-1] + "_end"
            joints[name] = {"parent": stack[-1] if stack else None, "off": None, "ch": []}
            stack.append(name)
        elif t and t[0] == "OFFSET": joints[stack[-1]]["off"] = np.array(list(map(float, t[1:4])))
        elif t and t[0] == "CHANNELS": joints[stack[-1]]["ch"] = t[2:]; order.append(stack[-1])
        elif t and t[0] == "}": stack.pop()
        i += 1
    nf = int(lines[i + 1].split()[1]); data = np.array([list(map(float, l.split())) for l in lines[i + 3:i + 3 + nf] if l.strip()])
    return joints, order, data

def rot(axis, deg):
    r = math.radians(deg); c, s = math.cos(r), math.sin(r)
    return {"X": np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), "Y": np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]),
            "Z": np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])}[axis[0]]

def world(joints, order, row):
    vals, k = {}, 0
    for j in order:
        n = len(joints[j]["ch"]); vals[j] = row[k:k + n]; k += n
    pos, R = {}, {}
    for name, J in joints.items():   # 부모가 먼저 나오는 순서
        p = J["parent"]; off = J["off"] if J["off"] is not None else np.zeros(3)
        M = np.eye(3); t = np.zeros(3)
        for c, v in zip(J["ch"], vals.get(name, [])):
            if c.endswith("rotation"): M = M @ rot(c, v)
            else: t["XYZ".index(c[0])] = v
        if p is None: pos[name] = off + t; R[name] = M
        else: pos[name] = pos[p] + R[p] @ off; R[name] = R[p] @ M
    return pos

MAP = {0: "Head", 1: "Neck1", 2: "RightArm", 3: "RightForeArm", 4: "RightHand", 5: "LeftArm", 6: "LeftForeArm", 7: "LeftHand",
       8: "RightUpLeg", 9: "RightLeg", 10: "RightFoot", 11: "LeftUpLeg", 12: "LeftLeg", 13: "LeftFoot"}

def to2d(pw, cam_right, cam_up, cam_fwd):
    """뼈 방향만 쓰고 길이는 4.5등신 길이로. 카메라 쪽 기울기만큼 짧게(투영)."""
    g = {i: pw[n] for i, n in MAP.items()}
    def d(a, b, ln):
        v = g[b] - g[a]; v = v / (np.linalg.norm(v) + 1e-9)
        return np.array([v @ cam_right, -(v @ cam_up)]) * ln
    k = {1: np.array([0.0, 0.0])}
    hipmid = (g[8] + g[11]) / 2
    v = hipmid - g[1]; v = v / (np.linalg.norm(v) + 1e-9); k_hip = np.array([v @ cam_right, -(v @ cam_up)]) * P.TORSO
    for a, b, ln, src in ((1, 2, P.SHO, (1, 2)), (1, 5, P.SHO, (1, 5))): k[b] = k[a] + d(*src, ln)
    k[3] = k[2] + d(2, 3, P.UARM); k[4] = k[3] + d(3, 4, P.FARM); k[6] = k[5] + d(5, 6, P.UARM); k[7] = k[6] + d(6, 7, P.FARM)
    hv = g[11] - g[8]; hv = hv / (np.linalg.norm(hv) + 1e-9); hs = np.array([hv @ cam_right, -(hv @ cam_up)]) * P.HIP
    k[8] = k[1] + k_hip - hs; k[11] = k[1] + k_hip + hs
    k[9] = k[8] + d(8, 9, P.THIGH); k[10] = k[9] + d(9, 10, P.SHIN); k[12] = k[11] + d(11, 12, P.THIGH); k[13] = k[12] + d(12, 13, P.SHIN)
    k[0] = k[1] + d(1, 0, P.NECK_NOSE)
    # 눈·귀: 얼굴이 카메라를 얼마나 보는지(어깨 방향)로 정함
    sv = g[5] - g[2]; face = np.cross(cam_up, sv); facing = (face / (np.linalg.norm(face) + 1e-9)) @ (-cam_fwd)
    side = (sv / (np.linalg.norm(sv) + 1e-9)) @ cam_right   # 어깨가 화면 가로로 얼마나 펼쳐졌나
    n = k[0]
    if facing > 0.35:      # 정면 쪽
        k[14] = n + [-38, -27]; k[15] = n + [38, -27]; k[16] = n + [-88, -14]; k[17] = n + [88, -14]
    elif facing < -0.35:   # 뒤쪽: 귀만
        k[16] = n + [88, -14]; k[17] = n + [-88, -14]; del k[0]
    else:                  # 옆
        s = 1 if side < 0 else -1
        k[15 if s > 0 else 14] = n + [s * 20, -27]; k[17 if s > 0 else 16] = n + [-s * 70, -10]
    return {i: (float(p[0]), float(p[1])) for i, p in k.items()}

# ───────────── 칸 고르기(2026-12-01 대표 「동작 자료 지금 당장 반영」) ─────────────
# 「칸」은 동작 기록 원본의 칸 번호(초당 120칸). scene3d.pose_pw 가 {"동작기록": "16_15", "칸": N} 을 그대로 읽는다.
# 같은 파일·같은 기준이면 어느 컴퓨터에서나 같은 칸이 나온다(대표 컴퓨터 D:\art_train\자세\동작_원본 의 cgspeed 변환본과 같은 파일로 확인).
_CACHE = {}
def frames(path):
    """파일 → (전 칸 관절 세계 좌표 목록). 한 번만 계산."""
    if path not in _CACHE:
        joints, order, data = parse(path)
        F = [world(joints, order, r) for r in data]
        try:   # 100스타일 등 다른 뼈 이름(엑스센스) → 카네기멜런 이름으로 채움(doll3d.ALIAS, 없을 때만)
            import doll3d as _D
            for f in F:
                for a, b in _D.ALIAS.items():
                    if a in f and b not in f: f[b] = f[a]
        except Exception: pass
        for f in F:
            if "Hips" not in f and "RightUpLeg" in f and "LeftUpLeg" in f: f["Hips"] = (f["RightUpLeg"] + f["LeftUpLeg"]) / 2
        _CACHE[path] = F
    return _CACHE[path]

def _body_axes(pw):
    """몸 기준 앞(가로면)·왼쪽. 엉덩이 좌우로 정함."""
    lr = pw["LeftUpLeg"] - pw["RightUpLeg"]; lr = lr.copy(); lr[1] = 0; lr /= (np.linalg.norm(lr) + 1e-9)
    up = np.array([0.0, 1.0, 0.0]); fwd = np.cross(lr, up); fwd /= (np.linalg.norm(fwd) + 1e-9)
    return fwd, lr

def gait_keys(path, a=0.1, b=0.9):
    """걷기 주기 열쇠 4칸: 닿기(오른발 앞 뒤꿈치 닿음) → 지나기(왼발이 몸 밑을 지나감) → 반대 닿기(왼발 앞) → 반대 지나기(오른발이 지나감).
    방법: 걷는 방향 v(엉덩이가 구간 동안 옮겨 간 가로 방향)로 두 발목의 앞뒤 차 d = (오른발 - 왼발)·v 를 잰다.
      닿기 = d 가 가장 큰 칸(두 발이 가장 벌어지고 오른발이 앞) · 반대 닿기 = d 가 가장 작은 칸
      지나기 = 두 닿기 사이 d 가 0 을 지나는 칸(두 발이 겹침) — 이때 들린 발(높은 발)이 실제로 지나가는 발인지 높이로 확인
    가운데 구간에서 주기 하나를 고른다(처음·끝의 걷기 시작·멈춤 칸을 피함)."""
    F = frames(path); n = len(F); lo, hi = int(a * (n - 1)), int(b * (n - 1))
    root = np.array([f["Hips"] for f in F]); v = root[hi] - root[lo]; v[1] = 0; v /= (np.linalg.norm(v) + 1e-9)
    rf = np.array([f["RightFoot"] for f in F]); lf = np.array([f["LeftFoot"] for f in F])
    d = (rf - lf) @ v
    k = 7
    peaks = [i for i in range(lo + k, hi - k) if d[i] == d[i - k:i + k + 1].max() and d[i] > 0]
    vals = [i for i in range(lo + k, hi - k) if d[i] == d[i - k:i + k + 1].min() and d[i] < 0]
    mid = (lo + hi) // 2
    for c1 in sorted(peaks, key=lambda i: abs(i - mid)):
        c2s = [i for i in vals if i > c1]
        if not c2s: continue
        c2 = c2s[0]; nxt = [i for i in peaks if i > c2]
        if not nxt: continue
        c3 = nxt[0]
        p1 = c1 + int(np.argmin(np.abs(d[c1:c2 + 1]))); p2 = c2 + int(np.argmin(np.abs(d[c2:c3 + 1])))
        ok1 = lf[p1, 1] > rf[p1, 1]; ok2 = rf[p2, 1] > lf[p2, 1]   # 지나기에서 들린 발이 맞는가
        gmin = min(rf[:, 1].min(), lf[:, 1].min())
        h = lambda i: {"오른발높이": round(float(rf[i, 1] - gmin), 2), "왼발높이": round(float(lf[i, 1] - gmin), 2), "앞뒤차": round(float(d[i]), 2)}
        return {"파일": os.path.basename(path), "닿기": int(c1), "지나기": int(p1), "반대닿기": int(c2), "반대지나기": int(p2),
                "주기칸": int(c3 - c1), "들린발확인": bool(ok1 and ok2),
                "근거": {"닿기": h(c1), "지나기": h(p1), "반대닿기": h(c2), "반대지나기": h(p2)}}
    raise ValueError("걷기 주기를 못 찾음: " + path)

def pick(path, rule, a=0.05, b=0.95):
    """기준으로 칸 하나 고르기 → (칸, 값). 컷 지시에 맞는 순간을 사람 눈 대신 수치로 고른다.
    오른손최고·왼손최고·두손최고(낮은 손 기준) · 오른손앞최대(몸 앞으로 가장 뻗음) · 엉덩이최고(뛰어오른 꼭대기) · 엉덩이최저(가장 웅크림)
    · 머리최저(가장 숙임) · 오른손귀(오른손이 머리에 가장 가까움 — 전화) · 가운데"""
    F = frames(path); n = len(F); idx = range(max(int(a * (n - 1)), int(0.03 * n)), int(b * (n - 1)) + 1)
    def val(f):
        fwd, _ = _body_axes(f); hip = f["Hips"]
        if rule == "오른손최고": return f["RightHand"][1] - f["Head"][1]
        if rule == "왼손최고": return f["LeftHand"][1] - f["Head"][1]
        if rule == "두손최고": return min(f["RightHand"][1], f["LeftHand"][1]) - f["Head"][1]
        if rule == "오른손앞최대": return (f["RightHand"] - f["RightArm"]) @ fwd
        if rule == "엉덩이최고": return hip[1]
        if rule == "엉덩이최저": return -hip[1]
        if rule == "머리최저": return -(f["Head"][1] - hip[1])
        if rule == "오른손귀": return -np.linalg.norm(f["RightHand"] - f["Head"])
        if rule == "가운데": return 0.0
        raise KeyError(rule)
    if rule == "가운데": i = (idx.start + idx.stop) // 2; return i, 0.0
    best = max(idx, key=lambda i: val(F[i])); return int(best), round(float(val(F[best])), 3)

# ───────────── 2등신 꼬마 옆모습(엔딩·오프닝 꼬마 걷기) ─────────────
# 머리 높이 = 1. 몸(목~발바닥) 약 1 → 전체 약 2머리. 팔다리는 짧고 굵게. 4.5등신 길이(pose45)를 쓰지 않는다.
CHIBI = {"머리세로": 1.0, "머리가로": 1.08, "몸통": 0.40, "허벅지": 0.30, "정강이": 0.27, "윗팔": 0.24, "아랫팔": 0.21,
         "다리과장": 1.6, "팔과장": 2.2}   # 과장: 짧은 다리로도 다리가 번갈아 나가는 게 읽히게 흔들림 각도를 키움(애니 걷기 원화 관례)
CHIBI_COL = {"sae": (232, 92, 64), "sin": (52, 104, 214), "통장": (52, 168, 92), "엄마": (150, 78, 200), "강아지": (232, 168, 36)}

def _sag(pw, a, b, fwd, ex=1.0):
    """뼈 a→b 의 옆면(앞·위) 방향 단위 벡터(화면: 오른쪽 = 앞, 위 = 위). ex: 아래 방향에서 벌어진 각을 ex 배로(과장)."""
    v = pw[b] - pw[a]; x, y = float(v @ fwd), float(v[1])
    t = math.atan2(x, -y) * ex; t = max(-2.6, min(2.6, t))
    return np.array([math.sin(t), -math.cos(t)])

def chibi_side(pw, fwd):
    """동작 기록 한 칸 → 꼬마 옆모습 관절(머리 높이 1 단위, y 위로 +, 엉덩이 = 원점). 오른쪽을 보고 걷는다."""
    C = CHIBI; k = {"hip": np.zeros(2)}
    sp = _sag(pw, "Hips", "Neck1", fwd) if "Hips" in pw else np.array([0.0, 1.0])
    k["neck"] = k["hip"] + sp * C["몸통"]
    hd = _sag(pw, "Neck1", "Head", fwd); k["head"] = k["neck"] + hd * 0.45   # 머리 가운데(목에서 반 머리 위)
    for s, S in (("r", "Right"), ("l", "Left")):
        k[s + "sho"] = k["neck"] + np.array([0.0, -0.05])
        k[s + "elb"] = k[s + "sho"] + _sag(pw, S + "Arm", S + "ForeArm", fwd, C["팔과장"]) * C["윗팔"]
        k[s + "wri"] = k[s + "elb"] + _sag(pw, S + "ForeArm", S + "Hand", fwd, C["팔과장"] * 0.75) * C["아랫팔"]
        k[s + "kne"] = k["hip"] + _sag(pw, S + "UpLeg", S + "Leg", fwd, C["다리과장"]) * C["허벅지"]
        k[s + "ank"] = k[s + "kne"] + _sag(pw, S + "Leg", S + "Foot", fwd, C["다리과장"]) * C["정강이"]
    return k

def chibi_draw(k, who, path, size=1024, ground=0.85, height=0.60, near="r"):
    """꼬마 인형층(투명 바탕 RGBA, 단색 인형) + 같은 이름 _뼈대.png(오픈포즈 꼴). 모든 칸이 같은 축척·같은 자리:
    서기 키(머리 1 + 몸 1.0) = 화면 높이의 height, 엉덩이 가로 자리 = 가운데(제자리 걷기), 가장 낮은 발 = ground 선."""
    from PIL import Image, ImageDraw
    col = CHIBI_COL.get(who, (120, 120, 120)); far = tuple(int(c * 0.62) for c in col)
    stand_h = 1.0 + C_STAND()                      # 머리 꼭대기~발바닥(서기)
    s = size * height / stand_h
    foot_r = 0.09
    low = min(k["rank"][1], k["lank"][1]) - foot_r
    X = lambda p: (size / 2 + p[0] * s, size * ground - (p[1] - low) * s)
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    def cap(a, b, r, c):
        A, B = X(a), X(b); R = r * s
        d.line([A, B], fill=c, width=int(2 * R))
        for P_ in (A, B): d.ellipse([P_[0] - R, P_[1] - R, P_[0] + R, P_[1] + R], fill=c)
    def foot(an, c):
        A = X(an); R = foot_r * s
        d.ellipse([A[0] - R * 0.9, A[1] - R, A[0] + R * 2.0, A[1] + R * 0.9], fill=c)   # 발끝이 앞(오른쪽)
    fs = "l" if near == "r" else "r"
    if who == "강아지":   # 네 발: 뒷다리 = 사람 다리, 앞다리 = 반대 다리(대각 걸음). 몸은 가로
        by = 0.3 * min(k["rank"][1], k["lank"][1])   # 다리를 0.7 배로 줄였으니 몸을 내려 가장 낮은 발이 땅선에 닿게
        body_a, body_b = np.array([-0.35, by]), np.array([0.35, by + 0.03])
        for s_, c in ((fs, far), (near, col)):
            o = "l" if s_ == "r" else "r"
            for base, src in ((body_a, s_), (body_b, o)):
                kn = base + (k[src + "kne"] - k["hip"]) * 0.7; an = kn + (k[src + "ank"] - k[src + "kne"]) * 0.7
                cap(base, kn, 0.09, c); cap(kn, an, 0.065, c); foot(an, c)
            if s_ == fs: cap(body_a, body_b, 0.22, col)
        hc = body_b + np.array([0.28, 0.30]); R = 0.36 * s; H_ = X(hc)
        d.ellipse([H_[0] - R, H_[1] - R * 0.9, H_[0] + R, H_[1] + R * 0.9], fill=col)
        d.ellipse([H_[0] + R * 0.55, H_[1] - R * 0.05, H_[0] + R * 1.2, H_[1] + R * 0.45], fill=(250, 240, 220))   # 주둥이(앞 표시)
        cap(body_a, body_a + np.array([-0.18, 0.25]), 0.04, col)   # 꼬리
    else:
        for s_, c in ((fs, far),):   # 먼 쪽 팔다리 먼저(뒤에 깔림)
            cap(k["hip"], k[s_ + "kne"], 0.13, c); cap(k[s_ + "kne"], k[s_ + "ank"], 0.12, c); foot(k[s_ + "ank"], c)
            cap(k[s_ + "sho"], k[s_ + "elb"], 0.09, c); cap(k[s_ + "elb"], k[s_ + "wri"], 0.085, c)
        cap(k["hip"] + np.array([0, 0.08]), k["neck"] + np.array([0, -0.04]), 0.27, col)     # 둥근 몸통
        cap(k["hip"], k[near + "kne"], 0.13, col); cap(k[near + "kne"], k[near + "ank"], 0.12, col); foot(k[near + "ank"], col)
        hc = k["head"] + np.array([0.0, 0.08]); R = 0.5 * s; H_ = X(hc)
        d.ellipse([H_[0] - R * CHIBI["머리가로"], H_[1] - R, H_[0] + R * CHIBI["머리가로"], H_[1] + R], fill=col)
        e = X(hc + np.array([0.34, -0.02])); r = 0.07 * s
        d.ellipse([e[0] - r, e[1] - r * 1.3, e[0] + r, e[1] + r * 1.3], fill=(255, 255, 255))   # 눈 하나(앞 = 오른쪽 표시)
        ch = X(k["neck"] + (k["hip"] - k["neck"]) * 0.35 + np.array([0.17, 0])); r = 0.05 * s
        d.ellipse([ch[0] - r, ch[1] - r, ch[0] + r, ch[1] + r], fill=(255, 255, 255))      # 가슴표(몸이 오른쪽을 봄)
        lt = tuple(min(255, int(c * 1.18 + 20)) for c in col)   # 가까운 팔은 조금 밝게 — 몸통과 겹쳐도 팔이 읽히게
        cap(k[near + "sho"], k[near + "elb"], 0.09, lt); cap(k[near + "elb"], k[near + "wri"], 0.085, lt)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True); im.save(path)
    # 오픈포즈 꼴 뼈대(검은 바탕) — 기록·눈검수용
    sk = Image.new("RGB", (size, size), (0, 0, 0)); g = ImageDraw.Draw(sk)
    pts = {0: k["head"] + np.array([0.3, 0]), 1: k["neck"], 2: k["rsho"], 3: k["relb"], 4: k["rwri"], 5: k["lsho"], 6: k["lelb"], 7: k["lwri"],
           8: k["hip"], 9: k["rkne"], 10: k["rank"], 11: k["hip"], 12: k["lkne"], 13: k["lank"]}
    for i, (a_, b_) in enumerate(P.LIMBS):
        if a_ in pts and b_ in pts: g.line([X(pts[a_]), X(pts[b_])], fill=tuple(int(v * 0.6) for v in P.COLORS[i]), width=8)
    for i, p in pts.items():
        x, y = X(p); g.ellipse([x - 6, y - 6, x + 6, y + 6], fill=P.COLORS[i])
    sk.save(path[:-4] + "_뼈대.png")
    return {"발아래y": round(size * ground, 1), "엉덩이x": size / 2, "축척": round(s, 2)}

def C_STAND(): return CHIBI["몸통"] + CHIBI["허벅지"] + CHIBI["정강이"] + 0.09

def chibi_walk(path, out_dir, who_list=("sae", "sin", "엄마", "통장", "강아지")):
    """걷기 기록 → 열쇠 4칸 → 인물마다 꼬마 인형층 4장. → 칸 정보(dict)."""
    gk = gait_keys(path); F = frames(path)
    root = np.array([f["Hips"] for f in F]); v = root[gk["반대지나기"]] - root[gk["닿기"]]; v[1] = 0; v /= (np.linalg.norm(v) + 1e-9)
    info = {"칸": gk, "장": {}}
    for j, key in enumerate(("닿기", "지나기", "반대닿기", "반대지나기"), 1):
        k = chibi_side(F[gk[key]], v)
        for who in who_list:
            p = os.path.join(out_dir, f"{who}_걷기{j}_인형층.png")
            info["장"][f"{who}_{j}"] = dict(chibi_draw(k, who, p), 파일=p, 자세=key, 칸=gk[key])
    return info

def run(bvh_dir, out):
    for name, (fid, nfr, (a, b)) in MOTIONS.items():
        f = os.path.join(bvh_dir, f"{fid}.bvh")
        if not os.path.exists(f): print("없음", f); continue
        joints, order, data = parse(f)
        a = max(a, 0.03)   # 첫 칸들은 몸 맞추기용 「T자 자세」라 뺌
        idx = np.linspace(int(a * (len(data) - 1)), int(b * (len(data) - 1)), nfr).astype(int)
        for vn in ("정면", "옆"):
            d = os.path.join(out, f"{name}_{vn}"); os.makedirs(d, exist_ok=True)
            for j, fi in enumerate(idx):
                pw = world(joints, order, data[fi])
                lr = pw["LeftUpLeg"] - pw["RightUpLeg"]; lr[1] = 0; lr /= (np.linalg.norm(lr) + 1e-9)   # 칸마다 몸 기준 카메라(몸이 돌아도 같은 방향에서 봄)
                up = np.array([0.0, 1.0, 0.0]); fwd = np.cross(lr, up)
                cr, cf = (-lr, -fwd) if vn == "정면" else (fwd, lr)
                k = to2d(pw, cr, up, cf)
                P.draw_both(P.fit(k), os.path.join(d, f"{j + 1:02d}.png"))
        print("만듦", name, len(data), "칸 중", nfr)

if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else (r"D:\art_train\자세\동작" if os.name == "nt" else "동작_시험"))
