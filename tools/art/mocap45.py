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
