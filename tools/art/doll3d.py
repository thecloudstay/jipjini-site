# -*- coding: utf-8 -*-
r"""새댁 4.5등신 3D 인형 — 「쌍둥이 히나히마」 방식(3D 가 몸 비율·동작을 정하고, 그림 생성은 겉모습만 입힘).

2026-11-30 대표 「블렌더 … 이거 적용」: 등신이 무너지고 옷이 바뀌는 문제를 그림 생성에 맡기지 않는다.
 - 뼈대: 카네기멜런대 동작 기록(BVH)의 3D 관절 방향 + 서기_45 의 4.5등신 마디 길이(pose45.py)
 - 살: 머리(단발 머리카락 포함)·스웨터 몸통·넓은 바지·실내화를 덩어리로, 판9c 색으로
 - 카메라: 어느 각도에서든(몸 기준 돌리기) — 정면·3/4·옆·뒤
 - 내놓는 것: 색 안내 그림(그림 생성이 위에 덧그림) · 깊이 그림(깊이 제어) · 뼈대 그림(자세 제어)
블렌더 없이 계산만으로 그린다(어디서나 돌고 시험 가능). 블렌더는 배경(집지니 실내 입체)과 함께 쓰는 다음 단계용.

  python doll3d.py <bvh> <칸번호> <각도(도)> <출력 앞이름>
"""
import math, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pose45 as P

W, H = 832, 1216
COL = {"skin": (250, 226, 206), "hair": (112, 62, 32), "sweater": (250, 244, 205), "pants": (96, 201, 166), "slip": (240, 160, 150),
       "eye": (40, 40, 40), "brow": (25, 20, 20)}
BONE = {"Neck1": "Head", "RightArm": "RightForeArm", "RightForeArm": "RightHand", "LeftArm": "LeftForeArm", "LeftForeArm": "LeftHand",
        "RightUpLeg": "RightLeg", "RightLeg": "RightFoot", "LeftUpLeg": "LeftLeg", "LeftLeg": "LeftFoot"}

def skeleton(pw):
    """BVH 관절 → 4.5등신 길이로 다시 세운 3D 관절(목 기준)."""
    u = lambda a, b: (pw[b] - pw[a]) / (np.linalg.norm(pw[b] - pw[a]) + 1e-9)
    k = {"neck": np.zeros(3)}
    hipm = (pw["RightUpLeg"] + pw["LeftUpLeg"]) / 2
    k["hipm"] = k["neck"] + (hipm - pw["Neck1"]) / (np.linalg.norm(hipm - pw["Neck1"]) + 1e-9) * P.TORSO
    sv = u("RightArm", "LeftArm"); hv = u("RightUpLeg", "LeftUpLeg")
    k["rsho"] = k["neck"] - sv * P.SHO + np.array([0, -27, 0.0]); k["lsho"] = k["neck"] + sv * P.SHO + np.array([0, -27, 0.0])
    k["rhip"] = k["hipm"] - hv * P.HIP; k["lhip"] = k["hipm"] + hv * P.HIP
    k["relb"] = k["rsho"] + u("RightArm", "RightForeArm") * P.UARM; k["rwri"] = k["relb"] + u("RightForeArm", "RightHand") * P.FARM
    k["lelb"] = k["lsho"] + u("LeftArm", "LeftForeArm") * P.UARM; k["lwri"] = k["lelb"] + u("LeftForeArm", "LeftHand") * P.FARM
    k["rkne"] = k["rhip"] + u("RightUpLeg", "RightLeg") * P.THIGH; k["rank"] = k["rkne"] + u("RightLeg", "RightFoot") * P.SHIN
    k["lkne"] = k["lhip"] + u("LeftUpLeg", "LeftLeg") * P.THIGH; k["lank"] = k["lkne"] + u("LeftLeg", "LeftFoot") * P.SHIN
    k["head"] = k["neck"] + u("Neck1", "Head") * 120   # 머리 중심(4.5등신 머리 반지름 약 108)
    # 몸이 보는 방향(가슴 앞) — 얼굴·발끝·머리카락 위치에 씀
    up = np.array([0, 1.0, 0]); fwd = np.cross(sv, up); fwd /= (np.linalg.norm(fwd) + 1e-9)
    return k, fwd, up

def render(k, fwd, up, yaw_deg, out_prefix, exag=0.0):
    """몸 기준 카메라: yaw 0 = 정면, 90 = 옆(인물 오른쪽에서), 180 = 뒤. 정사영."""
    right_body = np.cross(up, fwd)
    a = math.radians(yaw_deg)
    cam_fwd = -(math.cos(a) * fwd + math.sin(a) * right_body)   # 카메라가 보는 방향(인물 쪽으로)
    cam_r = np.cross(up, -cam_fwd); cam_r /= np.linalg.norm(cam_r)
    zc0 = float(np.mean([p @ cam_fwd for p in k.values()]))   # (아래 칠하기에서 cz 이름을 따로 씀)
    ctr = k["hipm"] * 0.5 + k["neck"] * 0.5
    cx0, cy0 = float(ctr @ cam_r), -float(ctr @ up)
    SC = {}
    def proj(p):   # 화면 x, y, 깊이(클수록 멀다). exag>0 이면 원근 과장 — 몸 가운데 기준으로 카메라 쪽 손발이 커짐(애니 액션 문법)
        p = np.asarray(p, float); z = float(p @ cam_fwd)
        sc = min(1.6, max(0.75, 1.0 / max(0.4, 1.0 + float(exag) * (z - zc0) / 600.0))) if exag else 1.0
        x, y = float(p @ cam_r), -float(p @ up)
        SC[(round(x, 3), round(y, 3))] = sc
        return (cx0 + (x - cx0) * sc, cy0 + (y - cy0) * sc, z, sc)
    pts = {n: np.array(proj(p)[:3]) for n, p in k.items()}
    psc = {n: proj(p)[3] for n, p in k.items()}
    shapes = []   # (종류, 가, 나, 반지름, 색)
    cap = lambda a, b, r, c: shapes.append(("cap", pts[a], pts[b], r * (psc[a] + psc[b]) / 2, c))
    def sph(p, r, c):
        q = proj(p); shapes.append(("sph", np.array(q[:3]), None, r * q[3], c))
    # 몸
    cap("neck", "head", 22, "skin")
    cap("neck", "hipm", 78, "sweater"); cap("rsho", "lsho", 46, "sweater")
    for s, e, w in (("rsho", "relb", 32), ("relb", "rwri", 29), ("lsho", "lelb", 32), ("lelb", "lwri", 29)): cap(s, e, w, "sweater")
    for wr in ("rwri", "lwri"): sph(k[wr] + (k[wr] - k[wr.replace("wri", "elb")]) * 0.12, 22, "skin")
    cap("rhip", "lhip", 58, "pants")
    for s, e, w in (("rhip", "rkne", 46), ("rkne", "rank", 42), ("lhip", "lkne", 46), ("lkne", "lank", 42)): cap(s, e, w, "pants")
    for an in ("rank", "lank"):
        toe = k[an] + fwd * 38 + up * -14; shapes.append(("cap", np.array(proj(k[an] + up * -6)[:3]), np.array(proj(toe)[:3]), 30, "slip"))
    # 머리: 얼굴(살) + 단발 머리카락(뒤·위로 조금 크게 — 앞에서는 얼굴이 머리카락 밖으로 나옴) + 앞머리
    hc = k["head"]
    sph(hc, 100, "skin")
    sph(hc - fwd * 28 + up * 14, 113, "hair")
    shapes.append(("cap", np.array(proj(hc + up * 62 + fwd * 55 + right_body * -55)[:3]), np.array(proj(hc + up * 62 + fwd * 55 + right_body * 55)[:3]), 34, "hair"))   # 앞머리
    # 눈썹·눈(얼굴 앞면에 작은 덩어리)
    for s in (-1, 1):
        sph(hc + fwd * 96 + right_body * s * 38 + up * 4, 15, "eye")
        shapes.append(("cap", np.array(proj(hc + fwd * 94 + right_body * s * 22 + up * 34)[:3]), np.array(proj(hc + fwd * 90 + right_body * s * 56 + up * 34)[:3]), 7, "brow"))
    # 화면에 맞추기(발 아래 1090, 가로 가운데)
    if exag:   # 과장하면 몸이 커지므로 화면 높이에 다시 맞춤(머리~발 1050 안)
        ap = np.array([s[1][:2] for s in shapes] + [s[2][:2] for s in shapes if s[2] is not None])
        hgt = ap[:, 1].max() - ap[:, 1].min() + 240
        g = min(1.0, 1050.0 / hgt)
        if g < 1.0:
            shapes = [(kd, a1 * np.array([g, g, 1]), (b1 * np.array([g, g, 1]) if b1 is not None else None), r1 * g, c1) for kd, a1, b1, r1, c1 in shapes]
            pts = {n: v * np.array([g, g, 1]) for n, v in pts.items()}
    allp = np.array([s[1][:2] for s in shapes] + [s[2][:2] for s in shapes if s[2] is not None])
    rmax = 120
    x0, x1 = allp[:, 0].min() - rmax, allp[:, 0].max() + rmax; y1 = allp[:, 1].max() + 40
    off = np.array([W / 2 - (x0 + x1) / 2, 1090 - y1, 0])
    Z = np.full((H, W), np.inf); C = np.full((H, W, 3), 255, np.uint8); ID = np.full((H, W), -1)
    yy, xx = np.mgrid[0:H, 0:W]
    for i, (kind, p, q, r, c) in enumerate(shapes):
        p = p + off; q = q + off if q is not None else None
        lo = np.floor(np.minimum(p[:2], q[:2] if q is not None else p[:2]) - r).astype(int); hi = np.ceil(np.maximum(p[:2], q[:2] if q is not None else p[:2]) + r).astype(int)
        lo = np.clip(lo, 0, [W - 1, H - 1]); hi = np.clip(hi, 0, [W - 1, H - 1])
        X = xx[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1].astype(float); Y = yy[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1].astype(float)
        if kind == "sph": t = 0.0; cx, cy, cz = p
        else:
            d = q[:2] - p[:2]; L2 = d @ d + 1e-9
            t = np.clip(((X - p[0]) * d[0] + (Y - p[1]) * d[1]) / L2, 0, 1)
            cx = p[0] + t * d[0]; cy = p[1] + t * d[1]; cz = p[2] + t * (q[2] - p[2])
        d2 = (X - cx) ** 2 + (Y - cy) ** 2; m = d2 <= r * r
        z = cz - np.sqrt(np.maximum(r * r - d2, 0))
        sub = Z[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1]; win = m & (z < sub)
        sub[win] = z[win]
        C[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1][win] = COL[c]
        ID[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1][win] = list(COL).index(c)
    # 굵은 검은 윤곽선(재질 경계 + 바깥 윤곽) — 셀 애니 선 안내
    edge = np.zeros((H, W), bool)
    for dy, dx in ((0, 1), (1, 0), (1, 1), (0, 2), (2, 0)):
        ia = ID[:H - dy, :W - dx]; ib = ID[dy:, dx:]
        e = ia != ib; edge[:H - dy, :W - dx] |= e; edge[dy:, dx:] |= e
    zf = Z.copy(); zf[np.isinf(zf)] = np.nan
    big = np.abs(np.diff(np.nan_to_num(zf, nan=1e4), axis=0)) > 25
    edge[1:] |= big
    col = C.copy(); col[edge] = (20, 20, 20)
    Image.fromarray(col).save(out_prefix + "_색.png")
    zmin, zmax = np.nanmin(zf), np.nanmax(zf)
    dep = np.where(np.isnan(zf), 0, 40 + 215 * (1 - (zf - zmin) / (zmax - zmin + 1e-9))).astype(np.uint8)
    Image.fromarray(np.stack([dep] * 3, -1)).save(out_prefix + "_깊이.png")
    # 오픈포즈 뼈대(같은 화면 자리)
    op = {1: "neck", 2: "rsho", 3: "relb", 4: "rwri", 5: "lsho", 6: "lelb", 7: "lwri", 8: "rhip", 9: "rkne", 10: "rank", 11: "lhip", 12: "lkne", 13: "lank"}
    kk = {i: tuple((pts[n] + off)[:2]) for i, n in op.items()}
    facing = math.cos(a)
    nose = np.array(proj(k["head"] + fwd * 60)[:3]) + off; kk[0] = (nose[0], nose[1])
    if facing > 0.3: kk[14] = (nose[0] - 38, nose[1] - 27); kk[15] = (nose[0] + 38, nose[1] - 27); kk[16] = (nose[0] - 88, nose[1] - 14); kk[17] = (nose[0] + 88, nose[1] - 14)
    elif facing > -0.3:
        s = 1 if math.sin(a) > 0 else -1; kk[15 if s > 0 else 14] = (nose[0] - s * 20, nose[1] - 27); kk[17 if s > 0 else 16] = (nose[0] - s * 70, nose[1] - 10)
    P.draw(kk, out_prefix + ".png")   # 뼈대는 앞이름.png, 깊이는 앞이름_깊이.png — painter 가 자세·마네킹 깊이로 그대로 읽음
    return out_prefix

ALIAS = {"Neck": "Neck1", "UpperArm_R": "RightArm", "LowerArm_R": "RightForeArm", "Hand_R": "RightHand", "UpperArm_L": "LeftArm",
         "LowerArm_L": "LeftForeArm", "Hand_L": "LeftHand", "UpperLeg_R": "RightUpLeg", "LowerLeg_R": "RightLeg", "Foot_R": "RightFoot",
         "UpperLeg_L": "LeftUpLeg", "LowerLeg_L": "LeftLeg", "Foot_L": "LeftFoot",
         # 100스타일(엑스센스 뼈 이름) — 카네기멜런대 자료에는 RightArm 이 따로 있어 아래 줄은 그쪽에 영향 없음(없을 때만 채움)
         "RightHip": "RightUpLeg", "RightKnee": "RightLeg", "RightAnkle": "RightFoot", "LeftHip": "LeftUpLeg", "LeftKnee": "LeftLeg",
         "LeftAnkle": "LeftFoot", "RightShoulder": "RightArm", "RightElbow": "RightForeArm", "RightWrist": "RightHand",
         "LeftShoulder": "LeftArm", "LeftElbow": "LeftForeArm", "LeftWrist": "LeftHand"}   # 반다이남코 연구용 자료 뼈 이름 → 카네기멜런대 이름

def from_bvh(bvh, frame, yaw, out_prefix, exag=0.0):
    import mocap45 as M
    joints, order, data = M.parse(bvh)
    fi = min(len(data) - 1, max(0, int(frame)))
    pw = M.world(joints, order, data[fi])
    for a, b in ALIAS.items():
        if a in pw and b not in pw: pw[b] = pw[a]
    k, fwd, up = skeleton(pw)
    return render(k, fwd, up, yaw, out_prefix, exag)

def from_json(path, frame, yaw, out_prefix, exag=0.0):
    """anim_export.py 가 블렌더에서 뽑은 공개 3D 동작(JSON)으로 인형 세우기."""
    import json
    fr = json.load(open(path, encoding="utf-8"))["칸"]
    pw = {k: np.array(v, float) for k, v in fr[min(len(fr) - 1, max(0, int(frame)))].items()}
    if "Head" not in pw: pw["Head"] = pw["Neck1"] + np.array([0, 10.0, 0])
    k, fwd, up = skeleton(pw)
    return render(k, fwd, up, yaw, out_prefix, exag)

if __name__ == "__main__":
    print(from_bvh(sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), sys.argv[4]))
