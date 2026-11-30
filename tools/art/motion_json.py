# -*- coding: utf-8 -*-
r"""동작 JSON → 장면 인물 자세 — 블렌더에서 뽑은 공개 동작(anim_export.py, KayKit·Quaternius 전투·일상)을 scene3d 의 인물 「자세」 칸으로 받기 위한 읽개(2026-12-01 자산 창고 담당).

scene3d.py 는 다른 담당이 고치는 중이라 직접 고치지 않는다. 붙이는 자리는 scene3d.pose_pw 의 `if isinstance(spec, dict):` 바로 아래 세 줄:
    if spec.get("동작JSON"):
        import motion_json as MJ
        pw = MJ.pw_from_json(spec, warn, _art_dir());  return (pw, bool(spec.get("앉음"))) if pw is not None else (_pw_from_dirs({}), False)

인물 「자세」 칸(사전):
  {"동작JSON": "kaykit_character_animations_1_2/Sword_Attack",   ← D:\art_train\동작자료\칸\ 아래 상대 경로(.json 생략 가능) 또는 절대 경로
   "칸": 5 | "비율": 0.45,      ← 몇 번째 칸(0부터) 또는 동작 길이의 비율(0~1). 둘 다 없으면 가운데 칸
   "좌우바꿈": true,            ← 왼손잡이·거울 자세(오른쪽↔왼쪽 관절 맞바꿈)
   "숙임": 10,                  ← 윗몸을 엉덩이 기준 앞(+)·뒤(-)로(도) — 동작 기록(BVH) 칸과 같은 뜻
   "앉음": false}               ← 앉은 동작이면 참(카메라 높이 계산이 앉은 사람으로)
돌려줌: doll3d.skeleton 이 받는 관절 사전(Neck1·Head·Right/Left Arm·ForeArm·Hand·UpLeg·Leg·Foot, 있으면 Hips) 또는 None(경고에 사유).

「열쇠 자세 자동 고르기」(동작 감독 몫)와 겹치지 않게: 여기는 「정해진 동작·칸을 장면에 넣기」만 한다. 어느 칸이 열쇠 자세인지는 고르지 않는다.
"""
import json, math, os
import numpy as np

NEED = ("Neck1", "RightArm", "LeftArm", "RightUpLeg", "LeftUpLeg")
CHAIN = (("Arm", "ForeArm", "Hand"), ("UpLeg", "Leg", "Foot"))

def _path(name, art):
    p = str(name)
    if not os.path.isabs(p): p = os.path.join(art, "동작자료", "칸", *p.replace("\\", "/").split("/"))
    if not p.lower().endswith(".json"): p += ".json"
    base = os.path.realpath(os.path.join(art, "동작자료", "칸"))
    if not os.path.isabs(str(name)) and not os.path.realpath(p).startswith(base + os.sep): return None   # 위로 올라가는 경로 막음
    return p

def frame_index(spec, n):
    if spec.get("비율") is not None: i = int(round(float(spec["비율"]) * (n - 1)))
    elif spec.get("칸") is not None: i = int(spec["칸"])
    else: i = n // 2
    return min(n - 1, max(0, i))

def _mirror(pw):
    out = {}
    for k, v in pw.items():
        v = np.array(v, float); v[0] = -v[0]
        k2 = k.replace("Right", "\0").replace("Left", "Right").replace("\0", "Left")
        out[k2] = v
    return out

def _lean(pw, deg):
    if not deg or not all(k in pw for k in ("LeftUpLeg", "RightUpLeg")): return pw
    o = pw.get("Hips", (pw["LeftUpLeg"] + pw["RightUpLeg"]) / 2)
    ax = pw["LeftUpLeg"] - pw["RightUpLeg"]; ax = ax / (np.linalg.norm(ax) + 1e-9)
    t = math.radians(float(deg)); K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    Rm = np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * (K @ K)
    for n in list(pw):
        if not any(x in n for x in ("Leg", "Foot", "Toe", "Hip", "Knee", "Ankle")): pw[n] = o + Rm @ (pw[n] - o)
    return pw

def pw_from_json(spec, warn, art):
    p = _path(spec.get("동작JSON"), art)
    if not p or not os.path.exists(p): warn.append(f"동작 JSON 없음({spec.get('동작JSON')}) → 서기"); return None
    try: fr = json.load(open(p, encoding="utf-8"))["칸"]
    except Exception as e: warn.append(f"동작 JSON 읽기 실패({os.path.basename(p)}: {str(e)[:60]}) → 서기"); return None
    if not fr: warn.append(f"동작 JSON 칸 없음({os.path.basename(p)}) → 서기"); return None
    pw = {k: np.array(v, float) for k, v in fr[frame_index(spec, len(fr))].items()}
    miss = [k for k in NEED if k not in pw]
    if miss: warn.append(f"동작 JSON 에 관절 없음 {miss}({os.path.basename(p)}) → 서기"); return None
    if "Head" not in pw: pw["Head"] = pw["Neck1"] + np.array([0, 10.0, 0])
    for side in ("Right", "Left"):   # 빠진 끝 관절은 앞 뼈 방향으로 곧게 이어 붙임(손·발 뼈가 없는 뼈대)
        for a, b, c in CHAIN:
            A, B, C = side + a, side + b, side + c
            if B not in pw: pw[B] = pw[A] + np.array([0, -1.0, 0]) * 0.3
            if C not in pw: pw[C] = pw[B] + (pw[B] - pw[A])
    if spec.get("좌우바꿈"): pw = _mirror(pw)
    return _lean(pw, spec.get("숙임"))

def self_test():
    import tempfile, sys
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m, flush=True); ok = ok and bool(c)
    art = tempfile.mkdtemp(prefix="동작json_"); d = os.path.join(art, "동작자료", "칸", "kk"); os.makedirs(d)
    base = {"Neck1": [0, 150, 0], "Head": [0, 165, 0], "Hips": [0, 100, 0], "RightArm": [-18, 145, 0], "RightForeArm": [-20, 120, 0], "RightHand": [-21, 98, 0],
            "LeftArm": [18, 145, 0], "LeftForeArm": [20, 120, 0], "LeftHand": [21, 98, 0], "RightUpLeg": [-9, 100, 0], "RightLeg": [-9, 55, 0], "RightFoot": [-9, 10, 0],
            "LeftUpLeg": [9, 100, 0], "LeftLeg": [9, 55, 0], "LeftFoot": [9, 10, 0]}
    raise_r = dict(base, RightForeArm=[-20, 170, 0], RightHand=[-21, 195, 0])
    json.dump({"출처": "가짜.glb", "동작": "Sword_Attack", "칸": [base, raise_r, base]}, open(os.path.join(d, "Sword_Attack.json"), "w", encoding="utf-8"))
    nohand = {k: v for k, v in base.items() if "Hand" not in k and "Head" != k}
    json.dump({"칸": [nohand]}, open(os.path.join(d, "NoHand.json"), "w", encoding="utf-8"))
    json.dump({"칸": [{"Neck1": [0, 1, 0]}]}, open(os.path.join(d, "Bad.json"), "w", encoding="utf-8"))
    w = []
    pw = pw_from_json({"동작JSON": "kk/Sword_Attack", "칸": 1}, w, art)
    must(pw is not None and pw["RightHand"][1] > pw["Head"][1] and not w, "칸 1: 오른손이 머리 위(검 들어 올림)")
    must(pw_from_json({"동작JSON": "kk/Sword_Attack", "비율": 0.5}, w, art)["RightHand"][1] > 150, "비율 0.5 → 가운데 칸")
    pm = pw_from_json({"동작JSON": "kk/Sword_Attack", "칸": 1, "좌우바꿈": True}, w, art)
    must(pm["LeftHand"][1] > 150 and pm["RightHand"][1] < 150 and pm["LeftHand"][0] > 0, "좌우바꿈: 왼손이 올라가고 x 뒤집힘")
    pl = pw_from_json({"동작JSON": "kk/Sword_Attack", "칸": 0, "숙임": 30}, w, art)
    must(pl["Neck1"][2] != 0 and abs(pl["LeftFoot"][2]) < 1e-9, "숙임: 윗몸만 기울고 발은 그대로")
    pn = pw_from_json({"동작JSON": "kk/NoHand"}, w, art)
    must(pn is not None and "RightHand" in pn and "Head" in pn, "손·머리 관절 없는 뼈대도 이어 붙여 씀")
    w = []; must(pw_from_json({"동작JSON": "kk/Bad"}, w, art) is None and "관절 없음" in w[0], "핵심 관절 없으면 None + 경고")
    w = []; must(pw_from_json({"동작JSON": "kk/없음"}, w, art) is None and w, "파일 없으면 None + 경고")
    w = []; must(pw_from_json({"동작JSON": "../../밖"}, w, art) is None, "위로 올라가는 경로 막음")
    try:   # doll3d.skeleton 이 그대로 받는지(4.5등신으로 다시 세움)
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import doll3d as D
        k, fwd, up = D.skeleton(pw)
        must(k["rwri"][1] > k["neck"][1] and abs(np.linalg.norm(fwd) - 1) < 1e-6, "doll3d.skeleton 으로 4.5등신 관절이 섬(오른 손목이 목보다 위)")
    except ImportError as e: print("  건너뜀 doll3d 불러오기", e)
    print("자체 검사 통과" if ok else "자체 검사 실패", flush=True)
    return ok

if __name__ == "__main__":
    import sys
    sys.exit(0 if self_test() else 1)
