# -*- coding: utf-8 -*-
r"""뼈대 인형 — 블렌더 없이 도는 계산 쪽(2026-12-01 3D 감독). 맵핑표 읽기·뼈 이름 대응·4.5등신 비율·자세 풀이·뼈 앞뒤 계산·시험.

블렌더 안에서 도는 쪽은 set_rig.py. 이 파일은 numpy 만 쓰므로 어느 컴퓨터에서나 시험된다.
  python set_rig_core.py 자체검사            가짜 자료로 맵핑표·비율·풀이·바닥 닿음을 시험(블렌더 필요 없음)
  python set_rig_core.py 맵핑표쓰기 [경로]    기본 맵핑표(JSON)를 파일로 씀(사람이 열어 고치는 표)

좌표(뼈대 안): x = 인물 오른쪽 · y = 앞 · z = 위, 원점 = 엉덩이 가운데. 몸방향 d(도, 북 0·동 90)이면 물체를 z 둘레로 −d 도 돌려 놓는다(scene3d 와 같은 규칙).
몸 기준 방향(왼쪽 +, 위 +, 앞 +)은 scene3d 자세표와 같고, 이 파일 안에서 (x,y,z) = (−왼쪽, 앞, 위)로 바꾼다.
허가: 이 파일은 직접 만든 것. 동작 기록(BVH)은 카네기멜런대 자료(쓰임 제한 없음, 자료 자체 되팔기만 금지).
"""
import json, math, os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DEF_MAP_PATH = os.path.join(HERE, "뼈대맵핑표.json")
# 고침 2026-12-01(뼈대 원인 ②, 시험 2): 547판 표(손소품표 없음)와 548판 표가 둘 다 「버전 1」이라 D:\art_train\입체 의 옛 사본을 말없이 먼저 읽어 손소품 0/7.
# 표 모양이 바뀌면 이 수를 올린다. load_map 은 이보다 낮은 표를 거부(자동으로 찾은 사본은 건너뛰고 다음 자리, 직접 준 경로는 멈춤).
MAP_VERSION = 2
MAP_REJECTED = []   # 마지막 load_map 이 건너뛴 옛 표 [(경로, 까닭)] — 시험기록에 적음

# 부위 번호 — scene3d.PID 와 같은 순서(앞 9개는 검수의 표와 같음, 바꾸지 말 것)
PID = {nm: j for j, nm in enumerate(("몸통", "목", "오른팔", "왼팔", "다리", "발", "얼굴", "머리카락", "눈", "코", "가슴표", "발끝"))}

ALIAS = {"Neck": "Neck1", "UpperArm_R": "RightArm", "LowerArm_R": "RightForeArm", "Hand_R": "RightHand", "UpperArm_L": "LeftArm",
         "LowerArm_L": "LeftForeArm", "Hand_L": "LeftHand", "UpperLeg_R": "RightUpLeg", "LowerLeg_R": "RightLeg", "Foot_R": "RightFoot",
         "UpperLeg_L": "LeftUpLeg", "LowerLeg_L": "LeftLeg", "Foot_L": "LeftFoot",
         "RightHip": "RightUpLeg", "RightKnee": "RightLeg", "RightAnkle": "RightFoot", "LeftHip": "LeftUpLeg", "LeftKnee": "LeftLeg",
         "LeftAnkle": "LeftFoot", "RightShoulder": "RightArm", "RightElbow": "RightForeArm", "RightWrist": "RightHand",
         "LeftShoulder": "LeftArm", "LeftElbow": "LeftForeArm", "LeftWrist": "LeftHand"}   # doll3d.ALIAS 와 같음(없을 때만 채움)

# 몸 기준 자세표(왼쪽, 위, 앞) — scene3d.POSE3 와 같은 값. 키: rua 오른윗팔 rfa 오른아랫팔 lua·lfa 왼쪽 rth 오른허벅지 rsh 오른정강이 lth·lsh 왼쪽,
#   spine = 목에서 엉덩이로 가는 방향(윗몸이 기운 정도) · neck = 목에서 머리로
POSE_TABLE = {
    "서기": {},
    "한팔들기": {"rua": (-0.35, 1, 0.15), "rfa": (-0.1, 1, 0.25)},
    "두팔들기": {"rua": (-0.45, 1, 0.1), "rfa": (-0.25, 1, 0.1), "lua": (0.45, 1, 0.1), "lfa": (0.25, 1, 0.1)},
    "손내밀기": {"rua": (-0.05, -0.35, 1), "rfa": (0.05, -0.1, 1), "lua": (0.05, -0.35, 1), "lfa": (-0.05, -0.1, 1)},
    "두손모으기": {"rua": (0.15, -1, 0.35), "rfa": (0.7, 0.3, 0.6), "lua": (-0.15, -1, 0.35), "lfa": (-0.7, 0.3, 0.6)},
    "허리손": {"rua": (-0.7, -0.7, -0.1), "rfa": (0.6, -0.5, 0.2), "lua": (0.7, -0.7, -0.1), "lfa": (-0.6, -0.5, 0.2)},
    "걷기": {"rth": (0, -1, 0.35), "rsh": (0, -1, -0.05), "lth": (0, -1, -0.3), "lsh": (0, -1, -0.45), "rua": (-0.1, -1, -0.3), "lua": (0.1, -1, 0.3)},
    "고개숙이기": {"neck": (0, 1, 0.45), "spine": (0, -1, -0.08)},
    "엎드림": {"rth": (0, -0.08, 1), "rsh": (0, -1, 0.05), "lth": (0, -0.08, 1), "lsh": (0, -1, 0.05), "spine": (0, -1, -1.9), "neck": (0, 1, 0.9),
             "rua": (-0.25, -0.45, 1), "rfa": (0.35, -0.1, 1), "lua": (0.25, -0.45, 1), "lfa": (-0.35, -0.1, 1)},
    "앉기": {"rth": (0, -0.08, 1), "rsh": (0, -1, 0.05), "lth": (0, -0.08, 1), "lsh": (0, -1, 0.05),
           "rua": (-0.1, -1, 0.25), "rfa": (0.1, -0.3, 1), "lua": (0.1, -1, 0.25), "lfa": (-0.1, -0.3, 1)},
}
STAND_TABLE = {"rua": (-0.12, -1, 0.02), "rfa": (-0.05, -1, 0.15), "lua": (0.12, -1, 0.02), "lfa": (0.05, -1, 0.15),
               "rth": (-0.02, -1, 0), "rsh": (0, -1, 0), "lth": (0.02, -1, 0), "lsh": (0, -1, 0), "spine": (0, -1, 0), "neck": (0, 1, 0)}
SITTING = {"앉기", "엎드림"}
KEYS = {"sae": 1.58, "sin": 1.70, "엄마": 1.55, "통장": 0.30, "broker": 1.68, "guard": 1.68, "builder": 1.72, "banjang": 1.56, "teller": 1.62,
        "grandpa": 1.62, "kid": 1.10, "ajeossi": 1.72, "youngmom": 1.60, "delivery": 1.72, "seller": 1.50}   # scene3d.KEY 의 키(미터)


# ───────────────────────── 기본 맵핑표 ─────────────────────────
def _bone(name, parent, length, start, rest, direction, hint=None, rig=None, pose=None):
    d = {"이름": name, "부모": parent, "길이": length, "시작": start, "쉬는방향": rest, "방향": direction}
    if hint: d["힌트"] = hint
    if rig: d["리지파이"] = rig
    if pose: d["자세키"] = pose
    return d


def default_map():
    """맵핑표 기본값 — 사람이 열어 고치는 JSON 의 원본. 치수는 머리 높이 = 1 기준(scene3d 인형의 마디 길이를 227 로 나눈 값)."""
    pair = lambda a, b: {"종류": "관절쌍", "시작": a, "끝": b}
    B = []
    B.append(_bone("root", None, ["고정", 0.1], "원점", [0, 0, 1], {"종류": "고정", "벡터": [0, 0, 1]}, rig="(없음 — 엉덩이 자리표시)"))
    B.append(_bone("spine", "root", ["몸통", 1 / 3], "원점", [0, 0, 1], pair(["@엉덩이가운데"], ["Neck1", "Neck"]), "앞", "spine", "spine"))
    B.append(_bone("spine.001", "spine", ["몸통", 1 / 3], "부모끝", [0, 0, 1], pair(["@엉덩이가운데"], ["Neck1", "Neck"]), "앞", "spine.001", "spine"))
    B.append(_bone("spine.002", "spine.001", ["몸통", 1 / 3], "부모끝", [0, 0, 1], pair(["@엉덩이가운데"], ["Neck1", "Neck"]), "앞", "spine.002", "spine"))
    B.append(_bone("neck", "spine.002", ["목", 1], "부모끝", [0, 0, 1], pair(["Neck1", "Neck"], ["Head"]), "앞", "spine.004", "neck"))
    B.append(_bone("head", "neck", ["머리", 1], "부모끝", [0, 0, 1], pair(["Neck1", "Neck"], ["Head"]), "앞", "spine.006", "neck"))
    for sd, lr, rg in (("L", "Left", "lua"), ("R", "Right", "rua")):
        o = "r" if sd == "R" else "l"
        sgn = -1 if sd == "L" else 1   # x = 오른쪽 +
        B.append(_bone(f"shoulder.{sd}", "spine.002", ["어깨뼈", 1], "부모끝", f"어깨선{sd}", {"종류": "어깨선", "쪽": sd}, rig=f"shoulder.{sd}"))
        arm = [sgn * 0.12, 0.02, -1]; fa = [sgn * 0.05, 0.15, -1]
        B.append(_bone(f"upper_arm.{sd}", f"shoulder.{sd}", ["윗팔", 1], "부모끝", arm, pair([f"{lr}Arm"], [f"{lr}ForeArm"]), None, f"upper_arm.{sd}", o + "ua"))
        B.append(_bone(f"forearm.{sd}", f"upper_arm.{sd}", ["아랫팔", 1], "부모끝", fa, pair([f"{lr}ForeArm"], [f"{lr}Hand"]), None, f"forearm.{sd}", o + "fa"))
        B.append(_bone(f"hand.{sd}", f"forearm.{sd}", ["손", 1], "부모끝", fa, {"종류": "관절쌍", "시작": [f"{lr}Hand"], "끝": [f"{lr}FingerBase", f"{lr}HandIndex1"], "없으면": "이어가기"}, None, f"hand.{sd}"))
    for sd, lr in (("L", "Left"), ("R", "Right")):
        o = "r" if sd == "R" else "l"
        B.append(_bone(f"pelvis.{sd}", "root", ["엉덩이폭", 1], "원점", f"엉덩이선{sd}", {"종류": "엉덩이선", "쪽": sd}, rig=f"pelvis.{sd}"))
        B.append(_bone(f"thigh.{sd}", f"pelvis.{sd}", ["윗다리", 1], "부모끝", [0, 0, -1], pair([f"{lr}UpLeg"], [f"{lr}Leg"]), None, f"thigh.{sd}", o + "th"))
        B.append(_bone(f"shin.{sd}", f"thigh.{sd}", ["아랫다리", 1], "부모끝", [0, 0, -1], pair([f"{lr}Leg"], [f"{lr}Foot"]), None, f"shin.{sd}", o + "sh"))
        B.append(_bone(f"foot.{sd}", f"shin.{sd}", ["발길이", 1], "부모끝", [0, 1, 0], {"종류": "관절쌍", "시작": [f"{lr}Foot"], "끝": [f"{lr}ToeBase"], "없으면": "수평앞"}, "위", f"foot.{sd}"))
    P = lambda bone, e: {"뼈": bone, "점": e}
    S = []
    cap = lambda bone, part, r, a="머리", b="꼬리": {"뼈": bone, "부위": part, "모양": "캡슐", "시작": f"{bone}.{a}", "끝": f"{bone}.{b}", "반지름": r}
    for b in ("spine", "spine.001", "spine.002"): S.append(cap(b, "몸통", 0.3436))
    for sd, arm in (("L", "왼팔"), ("R", "오른팔")):
        S.append(cap(f"shoulder.{sd}", "몸통", 0.2026)); S.append(cap(f"pelvis.{sd}", "다리", 0.2555))
        S.append(cap(f"upper_arm.{sd}", arm, 0.1410)); S.append(cap(f"forearm.{sd}", arm, 0.1278)); S.append(cap(f"hand.{sd}", arm, 0.0969))
        S.append(cap(f"thigh.{sd}", "다리", 0.2026)); S.append(dict(cap(f"shin.{sd}", "다리", 0.1850), 끝줄임=0.0528))   # 끝줄임: 발목 쪽 끝을 이만큼(머리 높이 단위) 줄여 정강이 둥근 끝이 발바닥보다 아래로 안 내려가게
        S.append(cap(f"foot.{sd}", "발", 0.1322))
        S.append({"뼈": f"foot.{sd}", "부위": "발끝", "모양": "공", "시작": f"foot.{sd}.꼬리", "반지름": 0.0881})
    S.append({"뼈": "neck", "부위": "목", "모양": "캡슐", "시작": "neck.머리", "끝": {"점": "neck.머리", "옮김": [0, 0, 0.44]}, "반지름": 0.0969})
    fc = lambda dx=0.0, dy=0.0, dz=0.0: {"점": "얼굴중심", "옮김": [dx, dy, dz]}
    S.append({"뼈": "head", "부위": "얼굴", "모양": "공", "시작": fc(), "반지름": 0.4405})
    S.append({"뼈": "head", "부위": "머리카락", "모양": "공", "시작": fc(0, -0.1233, 0.0617), "반지름": 0.4978})
    S.append({"뼈": "head", "부위": "머리카락", "모양": "캡슐", "시작": fc(-0.2423, 0.2423, 0.2731), "끝": fc(0.2423, 0.2423, 0.2731), "반지름": 0.1498})
    for sg in (-1, 1): S.append({"뼈": "head", "부위": "눈", "모양": "공", "시작": fc(sg * 0.1674, 0.4053, 0.0176), "반지름": 0.0661})
    S.append({"뼈": "head", "부위": "코", "모양": "공", "시작": fc(0, 0.4317, -0.0969), "반지름": 0.0573})
    ch = {"점": "가슴", "옮김": [0, 0.2731, 0]}
    S.append({"뼈": "spine.002", "부위": "가슴표", "모양": "공", "시작": ch, "반지름": 0.1322})
    for sg in (-1, 1):
        S.append({"뼈": "spine.002", "부위": "가슴표", "모양": "캡슐", "시작": {"점": "가슴", "옮김": [sg * 0.1322, 0.2555, 0.1762]}, "끝": {"점": "가슴", "옮김": [0, 0.2819, 0]}, "반지름": 0.0441})
    return {
        "설명": "집지니 뼈대 인형 맵핑표 — 사람이 고치는 표. 뼈 이름 ↔ 동작 기록(BVH) 관절 이름 ↔ 리지파이 기본 인체 메타리그 이름, 4.5등신 치수, 자세표, 합격선. "
                "고치면 다음 촬영부터 바로 적용(블렌더를 다시 설치할 필요 없음).",
        "버전": MAP_VERSION,
        "치수": {"설명": "머리 높이(머리카락 꼭대기~턱)를 1 로 한 길이. 몸통 = 목 아래~엉덩이 가운데. 다리(윗다리+아랫다리)는 등신에 맞춰 풀림: 다리 = 등신 − (목+머리) − 몸통 − 발반지름.",
               "목": 0.0881, "머리": 1.0, "몸통": 1.3, "어깨폭": 0.4934, "어깨내림": 0.1189, "엉덩이폭": 0.2555, "윗팔": 0.6388, "아랫팔": 0.5859, "손": 0.30,
               "발길이": 0.2555, "발반지름": 0.1322, "윗다리몫": 0.4944, "얼굴중심": 0.5286, "가슴높이비": 0.70},
        "등신": {"설명": "머리 대 키 = 규격서 4.5 고정(총감독 결정 2026-12-01). 인물별 값은 쓰지 않음.", "기본": 4.5, "허용": [4.0, 5.2]},
        "키": {"설명": "미터. 배치 파일에 「키」가 없으면 인물별 → 성별 → 기본 순서.", "인물별": dict(KEYS), "성별": {"남": 1.70, "여": 1.58, "아이": 1.15}, "기본": 1.6},
        "관절별칭": dict(ALIAS),
        "몸기준": {"설명": "몸이 보는 쪽을 정하는 관절 쌍(오른 → 왼). 앞 = 오른어깨→왼어깨 방향 × 위. 없으면 엉덩이 쌍.",
                 "어깨": [["RightArm"], ["LeftArm"]], "엉덩이": [["RightUpLeg"], ["LeftUpLeg"]]},
        "뼈": B,
        "살": S,
        "부위번호": dict(PID, 소품=12),
        "손소품표": default_hand_props(),
        "경첩": {"설명": "세트 명세 「움직이는소품」 항목의 틀. 값은 열림 각도 하나(도). 아래는 이름 붙은 종류의 기본 범위.", "종류": {"노트북뚜껑": [0, 135], "문": [0, 120], "난간기울임": [-30, 30]}},
        "자세표": {"설명": "이름 → 몸 기준 방향(왼쪽, 위, 앞). 키 뜻은 파이썬 파일 머리말 참고. 새 이름을 더하면 배치 파일 「자세」에 그 이름을 쓸 수 있음.",
                 "기본": {k: list(v) for k, v in STAND_TABLE.items()}, "자세": {k: {a: list(b) for a, b in v.items()} for k, v in POSE_TABLE.items()}, "앉음": sorted(SITTING)},
        "동작이름표": _motion_names(),
        "합격": {"뼈수": 22, "소품위치오차_m": 0.005, "경첩끝오차_m": 0.005, "발바닥오차_m": 0.01, "뼈위치오차_m": 0.005, "등신허용오차": 0.1, "가림비율차": 0.15, "가림_작은부위_화소": 40, "가림_어긋남_허용_부위수": 1},
    }


def default_hand_props():
    """손에 드는 소품 — 손 틀(옆 s, 앞뒤 n, 길이 a)로 적은 조각. 미터. 원점 = 손 뼈 머리(손목).
    손 틀: 길이 a = 손 뼈가 쉬는 자세에서 가리키는 쪽(손끝), 앞뒤 n = 몸 앞(+y)을 손 뼈에 수직으로 편 쪽(손바닥이 마주 보는 쪽), 옆 s = n × a 의 반대(엄지 쪽).
    왼손은 옆 s 값의 부호만 뒤집어 거울처럼 놓음. 회전은 조각 자기 축 둘레(옆·앞뒤·길이 차례, 도). 값은 사람이 고침."""
    box = lambda size, c, col, rot=None: dict({"모양": "상자", "크기": size, "중심": c, "색": col}, **({"회전": rot} if rot else {}))
    cap = lambda axis, L, r, c, col: {"모양": "캡슐", "축": axis, "길이": L, "반지름": r, "중심": c, "색": col}
    return {"설명": "소품 이름 → 조각 목록. 손(오른·왼)은 배치 파일 인물의 「손소품」 항목에서 정함. 손 틀 정의는 파이썬 default_hand_props 머리말.",
            "물건": {
                "휴대폰": {"조각": [box([0.07, 0.009, 0.145], [0.0, 0.03, 0.075], [30, 32, 38]), box([0.062, 0.001, 0.132], [0.0, 0.0345, 0.075], [120, 170, 210])]},
                "견적서": {"조각": [box([0.21, 0.003, 0.297], [0.02, 0.04, 0.12], [248, 246, 238], [0, 0, 0])]},
                "서류": {"조각": [box([0.21, 0.006, 0.297], [0.02, 0.04, 0.12], [244, 240, 228])]},
                "안경": {"조각": [box([0.14, 0.004, 0.045], [0.0, 0.035, 0.07], [60, 50, 44])]},
                "형광펜": {"조각": [cap("길이", 0.12, 0.0085, [0.0, 0.025, 0.06], [250, 230, 60]), box([0.018, 0.018, 0.02], [0.0, 0.025, 0.125], [250, 250, 250])]},
                "줄자": {"조각": [box([0.07, 0.05, 0.07], [0.0, 0.035, 0.06], [230, 180, 40]), box([0.02, 0.006, 0.04], [0.0, 0.035, 0.115], [190, 190, 195])]},
                "열쇠": {"조각": [box([0.022, 0.003, 0.055], [0.0, 0.03, 0.06], [200, 190, 120]), cap("앞뒤", 0.01, 0.014, [0.0, 0.03, 0.095], [200, 190, 120])]},
            }}


def _motion_names():
    """mocap45.MOTIONS 의 이름 → 파일 번호(같은 목록을 JSON 으로 적어 둠). mocap45 를 읽을 수 없으면 자주 쓰는 것만."""
    base = {"달리기": "09_01", "걷기": "16_15", "제자리점프": "13_39", "앞으로뛰기": "13_11", "발차기": "10_01", "주먹지르기": "02_05", "손흔들기": "13_26",
            "앉았다일어나기": "13_01", "비질": "13_23", "창문닦기": "13_20", "악수": "79_06", "겉옷입기": "79_23", "물마시기": "79_38", "전화받기": "79_36",
            "밥먹기": "79_12", "허리숙여줍기": "26_09", "까치발로손뻗기": "13_10"}
    return {"설명": "동작 이름 → 동작 기록 파일 번호(D:\\art_train\\자세\\동작_원본\\<번호>.bvh). tools/art/mocap45.py 의 MOTIONS 와 같은 뜻.", "이름": base}


def load_map(path=None):
    """맵핑표 JSON 읽기 — 인자 경로 → 환경 JJ_RIG_MAP → D:\\art_train\\입체\\뼈대맵핑표.json → 저장소 tools/art/뼈대맵핑표.json → 기본값. (표, 읽은 곳).
    「버전」이 MAP_VERSION 보다 낮거나 새 칸이 빠진 표: 인자·환경으로 직접 준 것이면 ValueError, 자동으로 찾은 사본이면 경고를 찍고 다음 자리로."""
    art = os.environ.get("JJ_ART") or (r"D:\art_train" if os.name == "nt" else None)
    MAP_REJECTED.clear()
    for i, p in enumerate((path, os.environ.get("JJ_RIG_MAP"), os.path.join(art, "입체", "뼈대맵핑표.json") if art else None, DEF_MAP_PATH)):
        if p and os.path.exists(p):
            with open(p, encoding="utf-8") as f: mp = json.load(f)
            try: check_map(mp)
            except ValueError as e:
                if i < 2: raise ValueError(f"{p}: {e}")
                MAP_REJECTED.append((p, str(e)[:200])); print(f"경고: 옛 맵핑표 건너뜀 {p} — {str(e)[:160]}", file=sys.stderr); continue
            return mp, p
    return default_map(), "(기본값)"


def check_map(mp):
    """맵핑표 모양 검사 — 틀리면 어디가 틀렸는지 적어 ValueError."""
    errs = []
    v = mp.get("버전") if isinstance(mp.get("버전"), (int, float)) else 0
    if v < MAP_VERSION: errs.append(f"옛 표(버전 {mp.get('버전')} < {MAP_VERSION})")
    if not ((mp.get("손소품표") or {}).get("물건")): errs.append("손소품표.물건 없음")
    if "소품" not in (mp.get("부위번호") or {}): errs.append("부위번호 「소품」 없음")
    for k in ("소품위치오차_m", "경첩끝오차_m"):
        if k not in (mp.get("합격") or {}): errs.append(f"합격 「{k}」 없음")
    names = [b["이름"] for b in mp["뼈"]]
    if len(set(names)) != len(names): errs.append("뼈 이름 겹침")
    seen = set()
    for b in mp["뼈"]:
        if b["부모"] is not None and b["부모"] not in seen: errs.append(f"{b['이름']}: 부모 {b['부모']} 가 앞에 없음(부모가 먼저 나와야 함)")
        seen.add(b["이름"])
        if b["길이"][0] != "고정" and b["길이"][0] not in dims(mp, 4.5, 1.0): errs.append(f"{b['이름']}: 길이 키 「{b['길이'][0]}」 모름")
        if b["시작"] not in ("원점", "부모끝"): errs.append(f"{b['이름']}: 시작은 원점·부모끝")
    for s in mp["살"]:
        if s["뼈"] not in names: errs.append(f"살 {s['부위']}: 뼈 {s['뼈']} 없음")
        if s["부위"] not in mp.get("부위번호", PID): errs.append(f"살: 부위 「{s['부위']}」 번호 없음")
    if errs: raise ValueError("맵핑표 오류: " + " / ".join(errs))
    return True


def write_map(path=None):
    path = path or DEF_MAP_PATH
    with open(path, "w", encoding="utf-8") as f: json.dump(default_map(), f, ensure_ascii=False, indent=1)
    return path


# ───────────────────────── 비율 ─────────────────────────
def dims(mp, dungsin, h):
    """치수(머리 높이 h 미터) → 이름별 미터 길이. 다리는 등신에 맞춰 풀림(머리:키 = 1:등신)."""
    d = mp["치수"]; g = lambda k: float(d[k]) * h
    legs = (float(dungsin) - float(d["목"]) - float(d["머리"]) - float(d["몸통"]) - float(d["발반지름"])) * h
    if legs <= 0.2 * h: raise ValueError(f"등신 {dungsin} 이 너무 작음 — 다리 길이 {legs / h:.2f}머리")
    o = {k: g(k) for k in ("목", "머리", "몸통", "어깨폭", "어깨내림", "엉덩이폭", "윗팔", "아랫팔", "손", "발길이", "발반지름", "얼굴중심")}
    o["어깨뼈"] = math.hypot(o["어깨폭"], o["어깨내림"]); o["윗다리"] = legs * float(d["윗다리몫"]); o["아랫다리"] = legs * (1 - float(d["윗다리몫"])); o["머리높이"] = h
    return o


def dungsin_of(mp, who=None, 등신=None):
    """등신은 규격서 4.5 고정(총감독 결정 2026-12-01: 그림 쪽이 4.5 기준이라 지도가 다르면 그림이 뒤틀림). 인물별·배치 파일의 값은 읽지 않음."""
    return float(mp["등신"]["기본"])


def height_of(mp, who, spec=None):
    spec = spec or {}
    if spec.get("키"): return float(spec["키"])
    k = mp["키"]; v = (k.get("인물별") or {}).get(who) or (k.get("성별") or {}).get(spec.get("성별"))
    return float(v or k["기본"])


# ───────────────────────── 작은 셈 ─────────────────────────
def unit(v):
    v = np.asarray(v, float); n = np.linalg.norm(v); return v / n if n > 1e-12 else v


def arc(a, b):
    """a → b 로 돌리는 가장 짧은 회전 행렬."""
    a = unit(a); b = unit(b); c = float(np.clip(a @ b, -1, 1)); v = np.cross(a, b); s = np.linalg.norm(v)
    if s < 1e-9:
        if c > 0: return np.eye(3)
        ax = unit(np.cross(a, [1.0, 0, 0] if abs(a[0]) < 0.9 else [0, 1.0, 0])); return axis_rot(ax, math.pi)
    return axis_rot(v / s, math.atan2(s, c))


def axis_rot(ax, ang):
    ax = unit(ax); K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * (K @ K)


def mat_to_quat(R):
    """회전 행렬 → (w, x, y, z)."""
    t = np.trace(R)
    if t > 0:
        s = math.sqrt(t + 1) * 2; q = [0.25 * s, (R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s]
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = math.sqrt(1 + R[0, 0] - R[1, 1] - R[2, 2]) * 2; q = [(R[2, 1] - R[1, 2]) / s, 0.25 * s, (R[0, 1] + R[1, 0]) / s, (R[0, 2] + R[2, 0]) / s]
    elif R[1, 1] > R[2, 2]:
        s = math.sqrt(1 + R[1, 1] - R[0, 0] - R[2, 2]) * 2; q = [(R[0, 2] - R[2, 0]) / s, (R[0, 1] + R[1, 0]) / s, 0.25 * s, (R[1, 2] + R[2, 1]) / s]
    else:
        s = math.sqrt(1 + R[2, 2] - R[0, 0] - R[1, 1]) * 2; q = [(R[1, 0] - R[0, 1]) / s, (R[0, 2] + R[2, 0]) / s, (R[1, 2] + R[2, 1]) / s, 0.25 * s]
    q = np.array(q); return q / np.linalg.norm(q)


def quat_to_mat(q):
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def local_of(v):
    """몸 기준 (왼쪽, 위, 앞) → 뼈대 안 (x, y, z) = (−왼쪽, 앞, 위)."""
    return np.array([-v[0], v[2], v[1]], float)


# ───────────────────────── 쉬는 자세(뼈 틀) ─────────────────────────
def build_rest(mp, 키, 등신):
    """뼈마다 쉬는 자세의 머리·꼬리·길이·쉬는방향. 반환: {"뼈": [...순서대로], "표": {이름: 뼈}, "치수": dims, "점": 이름 붙은 점들}.
    뼈대 안 좌표(미터), 원점 = 엉덩이 가운데, 서 있는 모양에서 발바닥은 z = −(다리 길이 + 발반지름)."""
    h = float(키) / float(등신); D = dims(mp, 등신, h); out = []; tab = {}
    for b in mp["뼈"]:
        kind, f = b["길이"]; L = f * h if kind == "고정" else D[kind] * f
        head = np.zeros(3) if b["시작"] == "원점" else tab[b["부모"]]["꼬리"].copy()
        rd = b["쉬는방향"]
        if isinstance(rd, str):
            sg = -1 if rd.endswith("L") else 1
            rd = [sg * D["어깨폭"], 0, -D["어깨내림"]] if rd.startswith("어깨선") else [sg * 1.0, 0, 0]
        rd = unit(rd); tail = head + rd * L
        r = {"이름": b["이름"], "부모": b["부모"], "머리": head, "꼬리": tail, "길이": float(L), "쉬는방향": rd, "번호": len(out), "힌트": b.get("힌트"), "정의": b}
        out.append(r); tab[b["이름"]] = r
    pts = {"원점": np.zeros(3), "얼굴중심": tab["neck"]["머리"] + np.array([0, 0, D["얼굴중심"]]),
           "가슴": np.array([0, 0, D["몸통"] * float(mp["치수"].get("가슴높이비", 0.70))])}
    return {"뼈": out, "표": tab, "치수": D, "점": pts, "키": float(키), "등신": float(등신), "머리높이": h}


def rest_rotations(rest):
    """블렌더 뼈 쉬는 틀(롤 0)과 같은 규칙: +Y 를 뼈 방향으로 돌리는 가장 짧은 회전. 블렌더에서 쓸 때는 실제 값(bone.matrix_local)으로 덮어씀."""
    return {b["이름"]: arc([0, 1.0, 0], b["쉬는방향"]) for b in rest["뼈"]}


# ───────────────────────── 동작 기록(BVH) ─────────────────────────
_BVH = {}

def parse_bvh(path):
    """BVH → (관절 {이름: {부모, 이동, 채널}}, 채널 있는 관절 순서, 칸 × 값). End Site 는 「<부모>_end」."""
    if path in _BVH: return _BVH[path]
    lines = open(path, encoding="utf-8", errors="ignore").read().split("\n")
    joints, stack, order, i = {}, [], [], 0
    while i < len(lines) and not lines[i].strip().startswith("MOTION"):
        t = lines[i].split()
        if t and t[0] in ("ROOT", "JOINT", "End"):
            name = t[1] if t[0] != "End" else stack[-1] + "_end"
            joints[name] = {"부모": stack[-1] if stack else None, "이동": np.zeros(3), "채널": []}; stack.append(name)
        elif t and t[0] == "OFFSET": joints[stack[-1]]["이동"] = np.array(list(map(float, t[1:4])))
        elif t and t[0] == "CHANNELS": joints[stack[-1]]["채널"] = t[2:]; order.append(stack[-1])
        elif t and t[0] == "}": stack.pop()
        i += 1
    if i >= len(lines): raise ValueError("BVH 에 MOTION 줄이 없음: " + path)
    nf = int(lines[i + 1].split()[1]); data = np.array([list(map(float, l.split())) for l in lines[i + 3:i + 3 + nf] if l.strip()])
    if len(_BVH) > 6: _BVH.clear()
    _BVH[path] = (joints, order, data); return _BVH[path]


def _rot(axis, deg):
    r = math.radians(deg); c, s = math.cos(r), math.sin(r)
    return {"X": np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), "Y": np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]), "Z": np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])}[axis[0]]


def bvh_joints(path, frame):
    """한 칸의 관절 위치(세계, Y 위). 반환 {이름: 점}. 뼈 방향만 쓰므로 길이 단위는 상관없음."""
    joints, order, data = parse_bvh(path)
    row = data[min(len(data) - 1, max(0, int(frame)))]
    vals, k = {}, 0
    for j in order:
        n = len(joints[j]["채널"]); vals[j] = row[k:k + n]; k += n
    pos, R = {}, {}
    for name, J in joints.items():
        p = J["부모"]; M = np.eye(3); t = np.zeros(3)
        for c, v in zip(J["채널"], vals.get(name, [])):
            if c.endswith("rotation"): M = M @ _rot(c, v)
            else: t["XYZ".index(c[0])] = v
        if p is None: pos[name] = J["이동"] + t; R[name] = M
        else: pos[name] = pos[p] + R[p] @ J["이동"]; R[name] = R[p] @ M
    return pos


def yup_to_zup(pw):
    """(x, y, z) → (x, −z, y) — 오른손 좌표를 지키는 회전(몸의 앞뒤는 몸에서 다시 구하므로 어느 쪽이든 상관없음)."""
    return {n: np.array([p[0], -p[2], p[1]], float) for n, p in pw.items()}


def apply_alias(joints, mp):
    for a, b in (mp.get("관절별칭") or ALIAS).items():
        if a in joints and b not in joints: joints[b] = joints[a]
    if "Hips" not in joints and "RightUpLeg" in joints and "LeftUpLeg" in joints: joints["Hips"] = (joints["RightUpLeg"] + joints["LeftUpLeg"]) / 2
    return joints


def apply_lean(joints, deg):
    """윗몸을 엉덩이 기준 앞(+)·뒤(−)로 기울임(도) — scene3d.pose_pw 와 같은 식."""
    if not deg or "Hips" not in joints or "LeftUpLeg" not in joints or "RightUpLeg" not in joints: return joints
    ax = unit(joints["LeftUpLeg"] - joints["RightUpLeg"]); o = joints["Hips"]
    R = axis_rot(ax, math.radians(deg)); out = {}
    for n, p in joints.items():
        out[n] = p if any(x in n for x in ("Leg", "Foot", "Toe", "Hip", "Knee", "Ankle")) else o + R @ (p - o)
    return out


def _pick(joints, names):
    for n in names:
        if n == "@엉덩이가운데":
            if "RightUpLeg" in joints and "LeftUpLeg" in joints: return (joints["RightUpLeg"] + joints["LeftUpLeg"]) / 2
        elif n in joints: return joints[n]
    return None


def body_axes(joints, mp):
    """몸 기준 축(세계, 위 +z): 왼쪽·앞. 어깨 쌍 → 엉덩이 쌍."""
    up = np.array([0, 0, 1.0]); base = mp["몸기준"]
    for key in ("어깨", "엉덩이"):
        r = _pick(joints, base[key][0]); l = _pick(joints, base[key][1])
        if r is None or l is None: continue
        sv = unit(l - r)
        fwd = np.cross(sv, up); fwd[2] = 0
        if np.linalg.norm(fwd) < 1e-6: continue
        fwd = unit(fwd); return unit(np.cross(up, fwd)), fwd, up
    raise ValueError("몸 기준 관절(어깨·엉덩이)을 못 찾음 — 관절별칭·몸기준을 확인")


def to_local(v, left, fwd, up): return np.array([-(v @ left), v @ fwd, v @ up])


def dirs_from_joints(joints, mp, rest):
    """관절 위치(Z 위) → 뼈마다 방향(뼈대 안 좌표). 반환 (방향 {뼈: 단위벡터}, 기록 {뼈: 쓴 관절 쌍·못 찾아 이어감 등})."""
    joints = apply_alias(dict(joints), mp); left, fwd, up = body_axes(joints, mp)
    D = rest["치수"]; dirs = {}; note = {}
    sr, sl = _pick(joints, mp["몸기준"]["어깨"][0]), _pick(joints, mp["몸기준"]["어깨"][1])
    sv_l = to_local(unit(sl - sr), left, fwd, up) if sr is not None and sl is not None else np.array([-1.0, 0, 0])   # 오른→왼 어깨(뼈대 안 좌표)
    hr, hl = _pick(joints, mp["몸기준"]["엉덩이"][0]), _pick(joints, mp["몸기준"]["엉덩이"][1])
    hv = to_local(unit(hl - hr), left, fwd, up) if hr is not None and hl is not None else np.array([-1.0, 0, 0])
    for b in rest["뼈"]:
        nm, d = b["이름"], b["정의"]["방향"]; k = d["종류"]; v = None
        if k == "관절쌍":
            a = _pick(joints, d["시작"]); e = next((q for q in (_pick(joints, [n]) for n in d["끝"]) if q is not None and a is not None and np.linalg.norm(q - a) > 1e-6), None)
            if a is not None and e is not None: v = to_local(unit(e - a), left, fwd, up)
            else:
                fb = d.get("없으면"); note[nm] = "관절 못 찾음 → " + (fb or "부모 방향")
                v = np.array([0, 1.0, 0]) if fb == "수평앞" else (dirs[b["부모"]] if b["부모"] in dirs else b["쉬는방향"])
        elif k == "어깨선":
            s = -1 if d["쪽"] == "R" else 1   # 왼쪽 어깨 = +sv(오른→왼), 오른쪽 어깨 = −sv
            v = unit(s * sv_l * D["어깨폭"] + np.array([0, 0, -D["어깨내림"]]))
        elif k == "엉덩이선": v = hv if d["쪽"] == "L" else -hv
        elif k == "고정": v = np.array(d["벡터"], float)
        dirs[nm] = unit(v)
    return dirs, note


def dirs_from_table(table, mp, rest):
    """자세표(몸 기준 왼쪽·위·앞) → 뼈마다 방향. 빠진 키는 서기 값."""
    t = dict(mp["자세표"]["기본"]); t.update(table or {}); D = rest["치수"]; dirs = {}
    torso = unit(local_of(-np.array(t["spine"], float))); neck = unit(local_of(np.array(t["neck"], float)))
    for b in rest["뼈"]:
        nm, d = b["이름"], b["정의"]["방향"]; k = d["종류"]; key = b["정의"].get("자세키")
        if k == "어깨선":
            s = 1 if d["쪽"] == "R" else -1; dirs[nm] = unit(np.array([s * D["어깨폭"], 0, -D["어깨내림"]]))
        elif k == "엉덩이선": dirs[nm] = np.array([-1.0, 0, 0]) if d["쪽"] == "L" else np.array([1.0, 0, 0])
        elif k == "고정": dirs[nm] = unit(d["벡터"])
        elif key == "spine": dirs[nm] = torso
        elif key == "neck": dirs[nm] = neck
        elif key in t: dirs[nm] = unit(local_of(np.array(t[key], float)))
        elif nm.startswith("hand"): dirs[nm] = dirs[b["부모"]]
        else: dirs[nm] = np.array([0, 1.0, 0])   # 발: 수평 앞
    return dirs


# ───────────────────────── 뼈 앞뒤(FK) ─────────────────────────
HINT = {"앞": np.array([0, 1.0, 0]), "위": np.array([0, 0, 1.0])}

def target_rotation(rest_dir, rest_R, d, hint):
    """쉬는 틀 rest_R 을 d 방향으로 돌린 틀. hint(앞·위)가 있으면 그 축이 몸 기준 앞·위를 향하도록 d 둘레로 비틀림을 바로잡음(머리가 앞을 보게)."""
    A = arc(rest_dir, d)
    if hint:
        h0 = HINT[hint]; h1 = A @ h0; ht = HINT[hint]
        p1 = h1 - (h1 @ d) * d; pt = ht - (ht @ d) * d
        if np.linalg.norm(p1) > 1e-3 and np.linalg.norm(pt) > 1e-3:
            p1, pt = unit(p1), unit(pt); ang = math.atan2(float(np.cross(p1, pt) @ d), float(p1 @ pt)); A = axis_rot(d, ang) @ A
    return A @ rest_R


def fk(rest, dirs, restR=None):
    """풀이: 뼈마다 {머리, 꼬리, 틀(R_P)} — 틀은 쉬는 틀을 돌린 뼈대 안 회전."""
    restR = restR or rest_rotations(rest); out = {}
    for b in rest["뼈"]:
        nm = b["이름"]
        if b["부모"] is None: head = b["머리"].copy(); Rtot = None
        else:
            p = out[b["부모"]]; pb = rest["표"][b["부모"]]
            head = p["머리"] + p["전체"] @ (b["머리"] - pb["머리"])
        R = target_rotation(b["쉬는방향"], restR[nm], unit(dirs[nm]), b["힌트"] if nm != "root" else None)
        Rtot = R @ restR[nm].T                      # 쉬는 틀 → 현재 틀(세계 쪽 회전)
        out[nm] = {"머리": head, "꼬리": head + unit(dirs[nm]) * b["길이"], "틀": R, "전체": Rtot}
    return out


def local_quats(rest, restR, pose):
    """뼈 기본 움직임(회전 사원수 w,x,y,z) — 블렌더 pose_bone.rotation_quaternion 에 그대로. R_B = R_Mb^T · R_Mp · R_Pp^T · R_Pb."""
    q = {}
    for b in rest["뼈"]:
        nm = b["이름"]; RB = restR[nm].T @ pose[nm]["틀"] if b["부모"] is None else restR[nm].T @ restR[b["부모"]] @ pose[b["부모"]]["틀"].T @ pose[nm]["틀"]
        q[nm] = mat_to_quat(RB)
    return q


def compose_from_quats(rest, restR, q):
    """local_quats 의 반대: 사원수에서 다시 틀·머리 위치를 쌓음(시험용 — 블렌더가 하는 계산과 같은 식)."""
    P = {}
    for b in rest["뼈"]:
        nm = b["이름"]; RB = quat_to_mat(np.array(q[nm]))
        if b["부모"] is None: R = restR[nm] @ RB; head = b["머리"].copy()
        else:
            p = P[b["부모"]]; pb = rest["표"][b["부모"]]
            R = p["틀"] @ restR[b["부모"]].T @ restR[nm] @ RB; head = p["머리"] + p["틀"] @ restR[b["부모"]].T @ (b["머리"] - pb["머리"])
        P[nm] = {"머리": head, "틀": R, "꼬리": head + R @ (restR[nm].T @ (b["꼬리"] - b["머리"]))}
    return P


# ───────────────────────── 살(덩어리) ─────────────────────────
def _pt(rest, spec, name_hint=None):
    off = np.zeros(3)
    if isinstance(spec, dict): off = np.array(spec.get("옮김", [0, 0, 0]), float) * rest["머리높이"]; spec = spec["점"]
    if spec in rest["점"]: return rest["점"][spec] + off
    nm, _, w = spec.rpartition(".")
    if nm in rest["표"]: return rest["표"][nm]["머리" if w == "머리" else "꼬리"] + off
    raise ValueError(f"점 「{spec}」 모름")


def part_shapes(mp, rest):
    """살 목록 → [(뼈, 부위, 종류(0공·1캡슐), 가, 나, 반지름)] 쉬는 자세 좌표."""
    out = []; h = rest["머리높이"]
    for s in mp["살"]:
        a = _pt(rest, s["시작"]); b = _pt(rest, s["끝"]) if s.get("끝") is not None else a
        if s.get("끝줄임") and np.linalg.norm(b - a) > 1e-9: b = a + unit(b - a) * max(0.0, float(np.linalg.norm(b - a)) - float(s["끝줄임"]) * h)
        out.append((s["뼈"], s["부위"], 1 if s["모양"] == "캡슐" else 0, a, b, float(s["반지름"]) * h))
    return out


def capsule(a, b, r, seg=24, ring=6):
    """두 점 사이 캡슐(a==b 면 공)의 점·면. set_blender._capsule 과 같은 모양."""
    a = np.asarray(a, float); b = np.asarray(b, float); ax = b - a; L = float(np.linalg.norm(ax))
    ax = ax / L if L > 1e-9 else np.array([0.0, 0.0, 1.0])
    t0 = unit(np.cross(ax, [1.0, 0, 0] if abs(ax[0]) < 0.9 else [0, 1.0, 0])); t1 = np.cross(ax, t0)
    r = r * (1.0 + (math.pi / seg) ** 2 / 6.0)
    ph = np.linspace(0, 2 * np.pi, seg, endpoint=False); circ = np.cos(ph)[:, None] * t0[None, :] + np.sin(ph)[:, None] * t1[None, :]
    th = list(np.linspace(-np.pi / 2, 0, ring + 1)) + list(np.linspace(0, np.pi / 2, ring + 1)); V = []
    for i, t in enumerate(th): V.append((a if i <= ring else b)[None, :] + r * (np.cos(t) * circ + np.sin(t) * ax[None, :]))
    V = np.concatenate(V); F = []
    for i in range(len(th) - 1):
        for j in range(seg):
            j2 = (j + 1) % seg; F.append((i * seg + j, i * seg + j2, (i + 1) * seg + j2, (i + 1) * seg + j))
    return V, np.array(F, np.int64)


def mesh_arrays(mp, rest):
    """뼈대 인형 살 전체 → (점 n×3, 면 m×4, 점마다 부위 번호, 점마다 뼈 번호, 부분 목록)."""
    return mesh_arrays_ex(mp, rest, None)[:5]


def hand_frame(rest, hand_bone):
    """손 틀(옆 s, 앞뒤 n, 길이 a) — 열(列)로 쌓은 3×3. 쉬는 자세 기준(뼈대 안 좌표). 길이 a = 손 뼈 방향, 앞뒤 n = 몸 앞(+y)에서 a 성분을 뺀 쪽, 옆 s = n × a."""
    a = unit(rest["표"][hand_bone]["쉬는방향"]); y = np.array([0, 1.0, 0]); n = y - (y @ a) * a
    n = unit(n) if np.linalg.norm(n) > 1e-6 else unit(np.array([1.0, 0, 0]) - (a[0]) * a)
    return np.stack([unit(np.cross(n, a)), n, a], axis=1)


def box_mesh(c, R, half):
    """상자(중심 c, 틀 R 열=축, 반치수 half) → (점 8×3, 면 6×4)."""
    c = np.asarray(c, float); V = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1): V.append(c + R @ (np.array([sx, sy, sz]) * np.asarray(half, float)))
    F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return np.array(V), np.array(F, np.int64)


def prop_pieces(mp, rest, name, hand):
    """손소품 하나 → [(뼈, 점 V, 면 F)] 쉬는 자세 좌표. hand = 「오른」|「왼」(또는 R·L). 모르는 이름은 ValueError."""
    tab = (mp.get("손소품표") or {}).get("물건") or {}
    if name not in tab: raise ValueError(f"손소품 「{name}」 없음(손소품표: {sorted(tab)})")
    left = str(hand).startswith(("왼", "L")); bone = "hand.L" if left else "hand.R"; Fr = hand_frame(rest, bone); o = rest["표"][bone]["머리"]; sg = -1.0 if left else 1.0; out = []
    for pc in tab[name]["조각"]:
        c = np.array(pc["중심"], float) * np.array([sg, 1, 1]); cw = o + Fr @ c
        if pc["모양"] == "상자":
            rot = np.eye(3)
            for ax, deg in zip(range(3), pc.get("회전") or [0, 0, 0]):
                if deg: rot = rot @ axis_rot(np.eye(3)[ax], math.radians(float(deg)))
            V, F = box_mesh(cw, Fr @ rot, np.array(pc["크기"], float) / 2)
        else:
            axv = {"옆": Fr[:, 0], "앞뒤": Fr[:, 1], "길이": Fr[:, 2]}[pc["축"]]; h2 = float(pc["길이"]) / 2
            V, F = capsule(cw - axv * h2, cw + axv * h2, float(pc["반지름"]))
        out.append((bone, V, F, pc.get("색")))
    return out


def mesh_arrays_ex(mp, rest, props=None):
    """살 + 손소품 → (점, 면, 부위 번호, 뼈 번호, 부분 목록, 소품 구간 [{이름, 손, 점범위[a,b)}]). props = [{"이름","손"}]."""
    pid = mp.get("부위번호") or PID; Vs, Fs, Ps, Bs, parts, ranges = [], [], [], [], [], []; off = 0
    for bone, part, kd, a, b, r in part_shapes(mp, rest):
        V, F = capsule(a, b if kd == 1 else a, r); Vs.append(V); Fs.append(F + off); off += len(V)
        Ps.append(np.full(len(V), pid[part], np.int64)); Bs.append(np.full(len(V), rest["표"][bone]["번호"], np.int64)); parts.append((bone, part))
    for pr in props or []:
        o0 = off
        for bone, V, F, col in prop_pieces(mp, rest, pr["이름"], pr.get("손", "오른")):
            Vs.append(V); Fs.append(F + off); off += len(V); Ps.append(np.full(len(V), pid["소품"], np.int64)); Bs.append(np.full(len(V), rest["표"][bone]["번호"], np.int64)); parts.append((bone, "소품"))
        ranges.append({"이름": pr["이름"], "손": pr.get("손", "오른"), "점범위": [o0, off]})
    return np.concatenate(Vs), np.concatenate(Fs), np.concatenate(Ps), np.concatenate(Bs), parts, ranges


# ───────────────────────── 움직이는 세트 소품(경첩) ─────────────────────────
def hinge_geom(sp):
    """경첩 소품 사양 → (피벗, 축 단위, 뻗음 단위, 판 중심(닫힘), 판 틀 열=(축,법선,뻗음), 반치수). 사양(세트 명세 「움직이는소품」 한 항목):
    {"이름","경첩":[x,y,z] 피벗(세트 좌표), "축":[..] 회전축(오른손 법칙), "뻗음":[..] 닫힌 판이 피벗에서 뻗는 쪽, "판":{"폭": 축 방향, "두께", "길이": 뻗음 방향},
     "중심옮김":[축 쪽, 법선 쪽](기본 0), "열림": 도(기본 0), "범위": [최소, 최대], "색"}"""
    P = np.array(sp["경첩"], float); ax = unit(sp["축"]); e = np.array(sp["뻗음"], float); e = unit(e - (e @ ax) * ax)
    if np.linalg.norm(e) < 1e-6: raise ValueError(f"{sp.get('이름')}: 뻗음이 축과 같은 방향")
    n = np.cross(ax, e); w = sp["판"]; off = sp.get("중심옮김") or [0, 0]
    ctr = P + e * float(w["길이"]) / 2 + ax * float(off[0]) + n * float(off[1]); R = np.stack([ax, n, e], axis=1)
    return P, ax, e, ctr, R, np.array([float(w["폭"]), float(w["두께"]), float(w["길이"])]) / 2


def hinge_angle(sp, value=None):
    """열림 값(도)을 범위 안으로. 값이 없으면 사양의 「열림」."""
    v = float(sp.get("열림", 0.0) if value is None else value); lo, hi = (sp.get("범위") or [-360, 360]); return max(float(lo), min(float(hi), v))


def hinge_pose(sp, value=None):
    """열림 각도 → 판의 (중심, 틀, 모서리 8점) 세트 좌표. 피벗·축 둘레 오른손 회전."""
    P, ax, e, ctr, R, half = hinge_geom(sp); th = math.radians(hinge_angle(sp, value)); Rt = axis_rot(ax, th)
    c2 = P + Rt @ (ctr - P); R2 = Rt @ R; V, _ = box_mesh(c2, R2, half); return c2, R2, V


def apply_open(specs, values):
    """{이름: 각도} → {이름: 범위 안 각도}. 모르는 이름은 ValueError(오타가 조용히 무시되지 않게)."""
    names = {sp["이름"] for sp in specs}; bad = sorted(set(values or {}) - names)
    if bad: raise ValueError(f"움직이는소품에 없는 이름: {bad} (있는 것: {sorted(names)})")
    return {sp["이름"]: hinge_angle(sp, (values or {}).get(sp["이름"])) for sp in specs}


def pose_points(rest, pose, pts, bone_idx):
    """쉬는 자세의 점들을 뼈에 붙은 채로 풀이한 자세로 옮김(딱딱한 연결 — 블렌더의 뼈대 변형 한 뼈 100% 와 같음)."""
    out = np.empty_like(pts); names = [b["이름"] for b in rest["뼈"]]
    for i, nm in enumerate(names):
        m = bone_idx == i
        if m.any(): out[m] = pose[nm]["머리"] + (pose[nm]["전체"] @ (pts[m] - rest["표"][nm]["머리"]).T).T
    return out


def foot_sole(mp, rest, pose):
    """풀이한 자세에서 가장 낮은 발바닥(캡슐 아래 끝) 높이. 인형은 이 값이 받침면 높이가 되게 올린다."""
    z = []
    for bone, part, kd, a, b, r in part_shapes(mp, rest):
        if part not in ("발", "발끝"): continue
        nm = bone; hh = rest["표"][nm]["머리"]
        for p in (a, b):
            q = pose[nm]["머리"] + pose[nm]["전체"] @ (p - hh); z.append(q[2] - r * (1.0 + (math.pi / 24) ** 2 / 6.0))
    return float(min(z))


def measure(mp, rest, pose):
    """키·머리 높이·등신(풀이한 자세 점 기준). 서 있는 자세에서만 뜻이 있음."""
    V, F, P, Bi, parts = mesh_arrays(mp, rest); Q = pose_points(rest, pose, V, Bi); pid = mp.get("부위번호") or PID
    head = np.isin(P, [pid["얼굴"], pid["머리카락"]]); sole = Q[np.isin(P, [pid["발"], pid["발끝"]]), 2].min()
    return {"키": float(Q[:, 2].max() - sole), "머리높이": float(Q[head, 2].max() - Q[head, 2].min()), "발바닥": float(sole)}


# ───────────────────────── 자세 → 방향 ─────────────────────────
def solve_person(p, mp, bvh_dir=None):
    """계획 한 사람(배우_뼈대.json 의 사람 항목) → 풀이. 반환 dict(rest, restR, dirs, pose, sole, 기록)."""
    rest = build_rest(mp, p["키"], p["등신"]); note = {}
    sp = p.get("자세") or {"종류": "표", "이름": "서기", "방향": {}}
    if sp["종류"] == "동작":
        f = sp["파일"]
        if bvh_dir and not os.path.isabs(f): f = os.path.join(bvh_dir, f)
        J = yup_to_zup(bvh_joints(f, sp.get("칸", 30))); J = apply_lean(apply_alias(J, mp), float(sp.get("숙임") or 0))
        dirs, note = dirs_from_joints(J, mp, rest)
    else: dirs = dirs_from_table({k: tuple(v) for k, v in (sp.get("방향") or {}).items()}, mp, rest)
    restR = rest_rotations(rest); pose = fk(rest, dirs, restR)
    return {"rest": rest, "restR": restR, "dirs": dirs, "pose": pose, "sole": foot_sole(mp, rest, pose), "기록": note}


def place_zshift(sol, base):
    """뼈대 인형의 z 이동량 — 발바닥이 받침면(base, 미터)에 닿게."""
    return float(base) - sol["sole"]


def to_world(p, local):
    """뼈대 안 점 → 세트 좌표. 자리(x,y) 위에 엉덩이 가운데, 몸방향 d 이면 z 둘레 −d 도, 발바닥이 받침면에 닿게 올림."""
    a = math.radians(-float(p["몸방향"])); c, s = math.cos(a), math.sin(a)
    R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]); return R @ np.asarray(local, float) + np.array([p["자리"][0], p["자리"][1], p["_올림z"]])


# ───────────────────────── 계획 만들기(배치·세트 → 배우_뼈대.json) ─────────────────────────
def _act_people(act, cid):
    """배치_동작 json 의 장 하나(컷 id)의 인물 목록. 카메라 id 가 컷 id 이거나 「…컷<id>」로 끝나면 같은 컷."""
    for s in act.get("장") or []:
        if cid == s["id"] or cid.endswith("컷" + s["id"]) or cid.endswith("_" + s["id"]): return s
    return None


def _resolve_pose(sp, mp, bvh_dir, warn, who):
    """배치 파일 「자세」(글 또는 사전) → 계획의 자세. 못 읽으면 서기로 두고 경고."""
    tabs = mp["자세표"]["자세"]
    if isinstance(sp, dict):
        fid = sp.get("동작파일") or None
        if not fid:
            fid = sp.get("동작기록") or ((mp.get("동작이름표") or {}).get("이름") or {}).get(sp.get("동작"))
            if fid: fid = fid if fid.endswith(".bvh") else fid + ".bvh"
        if fid:
            full = fid if os.path.isabs(fid) else os.path.join(bvh_dir or "", fid)
            if os.path.exists(full): return {"종류": "동작", "파일": full, "칸": int(sp.get("칸", 30)), "숙임": float(sp.get("숙임") or 0), "이름": sp.get("동작") or os.path.basename(full), "앉음": False}
            warn.append(f"{who}: 동작 기록 없음({full}) → 서기")
        else: warn.append(f"{who}: 동작 기록을 못 정함({sp}) → 서기")
        return {"종류": "표", "이름": "서기", "방향": {}, "앉음": False}
    name = (sp or "서기").strip()
    if name in tabs: return {"종류": "표", "이름": name, "방향": tabs[name], "앉음": name in (mp["자세표"].get("앉음") or [])}
    warn.append(f"{who}: 자세 「{name}」 모름 → 서기"); return {"종류": "표", "이름": "서기", "방향": {}, "앉음": False}


def rig_pack(shots, mp, act=None, act_path=None, pose_pack=None, bvh_dir=None, lift=0.0):
    """shots = set_build.scene3d_list 의 결과(각도마다 인물 목록) → 배우_뼈대.json 내용.
    act(배치_동작 json 내용)가 있고 카메라 id 가 그 컷이면 그 컷의 인물(자리·몸방향·자세 — 동작 기록 칸 포함)을 씀.
    상자 인형(통장)은 「뼈대」: false 로 번호만 남김(덩어리 판이 그 번호를 그림)."""
    if pose_pack: mp = json.loads(json.dumps(mp)); mp["자세표"]["자세"].update(pose_pack.get("자세") or {})
    out = {"버전": 1, "부위번호": mp.get("부위번호") or PID, "맵핑": mp, "맵핑표": act_path, "각도": {}, "경고": []}
    for sh in shots:
        warn = []; lift = float(sh.get("_올림") or 0.0); src = sh.get("인물") or []; cut = _act_people(act, sh["id"]) if act else None
        if cut: src = cut.get("인물") or []
        ppl = []
        for i, sp in enumerate(src):
            who = sp.get("누구") or f"p{i}"
            if sp.get("종류") == "상자": ppl.append({"번호": i, "누구": who, "뼈대": False}); continue
            d = sp.get("몸방향")
            if d is None:   # 시선 쪽을 봄(없으면 북)
                tg = next((q for q in src if q.get("누구") == sp.get("시선")), None)
                d = math.degrees(math.atan2(tg["자리"][0] - sp["자리"][0], tg["자리"][1] - sp["자리"][1])) % 360 if tg else 0.0
            base = float(sp.get("바닥높이") or 0.0) - (lift if not cut else 0.0)
            pose = _resolve_pose(sp.get("자세"), mp, bvh_dir, warn, who)
            props = []
            for it in sp.get("손소품") or []:
                it = {"이름": it, "손": "오른"} if isinstance(it, str) else {"이름": it["이름"], "손": it.get("손", "오른")}
                if it["이름"] in ((mp.get("손소품표") or {}).get("물건") or {}): props.append(it)
                else: warn.append(f"{who}: 손소품 「{it['이름']}」 표에 없음 → 뺌")
            ppl.append({"번호": i, "누구": who, "뼈대": True, "자리": [float(sp["자리"][0]), float(sp["자리"][1])], "몸방향": float(d), "바닥높이": base,
                        "키": height_of(mp, who, sp), "등신": dungsin_of(mp), "자세": pose, "손소품": props})
        out["각도"][sh["id"]] = {"사람": ppl, "경고": warn}; out["경고"] += warn
        if cut:   # 고침 2026-12-02(03-6): 배치(콘티) 컷 표시 — 블렌더가 콘티 인물 밖의 덩어리 인형을 세우지 않게
            out["각도"][sh["id"]].update(배치컷=True, 콘티인물=[str(sp.get("누구")) for sp in src if sp.get("누구")])
    return out


# ───────────────────────── 자체검사 ─────────────────────────
def _fake_bvh(path, pose="stand", frames=3):
    """CMU 와 같은 관절 이름·계층의 가짜 BVH(팔은 아래, 다리는 곧게, 몸은 +Z 를 봄). pose=="sit" 이면 허벅지 앞으로 · 정강이 아래."""
    def j(name, off, kids="", ch="3 Zrotation Yrotation Xrotation"):
        return f"JOINT {name}\n{{\nOFFSET {off[0]} {off[1]} {off[2]}\nCHANNELS {ch}\n{kids}}}\n"
    def end(off): return f"End Site\n{{\nOFFSET {off[0]} {off[1]} {off[2]}\n}}\n"
    def leg(s):
        x = 1.7 * s
        return j(("Left" if s > 0 else "Right") + "UpLeg", (x, -1.8, 0.6), j(("Left" if s > 0 else "Right") + "Leg", (0, -7.1, 0), j(("Left" if s > 0 else "Right") + "Foot", (0, -6.8, 0), j(("Left" if s > 0 else "Right") + "ToeBase", (0, -0.5, 2.1), end((0, 0, 1.1))))))
    def arm(s):
        n = "Left" if s > 0 else "Right"
        return j(n + "Shoulder", (3.0 * s, 0, 0), j(n + "Arm", (2.0 * s, 0, 0), j(n + "ForeArm", (0.3 * s, -5.0, 0), j(n + "Hand", (0, -4.5, 0), j(n + "FingerBase", (0, 0, 0), j(n + "HandIndex1", (0, -1.5, 0), end((0, -0.5, 0))))))))
    neck = j("Neck", (0, 0, 0), j("Neck1", (0, 1.5, 0), j("Head", (0, 1.5, 0.2), end((0, 2.5, 0)))))
    spine = j("LowerBack", (0, 0, 0), j("Spine", (0, 2.0, 0), j("Spine1", (0, 2.0, 0), neck + arm(1) + arm(-1))))
    hier = "HIERARCHY\nROOT Hips\n{\nOFFSET 0 0 0\nCHANNELS 6 Xposition Yposition Zposition Zrotation Yrotation Xrotation\n" + j("LHipJoint", (0, 0, 0), leg(1)) + j("RHipJoint", (0, 0, 0), leg(-1)) + spine + "}\n"
    n_ch = hier.count("CHANNELS 3") * 3 + 6
    rows = []
    for f in range(frames):
        row = [0.0] * n_ch
        rows.append(" ".join(f"{v:.4f}" for v in row))
    open(path, "w", encoding="utf-8").write(hier + f"MOTION\nFrames: {frames}\nFrame Time: .0083333\n" + "\n".join(rows) + "\n")
    return path, n_ch


def self_test():
    import tempfile
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m, flush=True); ok = ok and bool(c)
    mp = default_map(); check_map(mp)
    must(len(mp["뼈"]) == mp["합격"]["뼈수"] == 22, f"뼈 {len(mp['뼈'])}개(합격 22)")
    # 맵핑표 파일이 기본값과 같은지(사람이 고쳤다면 형식만 맞으면 됨)
    if os.path.exists(DEF_MAP_PATH):
        fm = json.load(open(DEF_MAP_PATH, encoding="utf-8")); check_map(fm)
        must(json.dumps(fm, sort_keys=True, ensure_ascii=False) == json.dumps(json.loads(json.dumps(mp)), sort_keys=True, ensure_ascii=False), "저장소 뼈대맵핑표.json 이 기본값과 같음(고쳤으면 의도한 것인지 확인)")
    # 잘못된 표는 걸러짐
    bad = json.loads(json.dumps(mp)); bad["뼈"][3]["부모"] = "없는뼈"
    try: check_map(bad); must(False, "부모 없는 표 걸러내기")
    except ValueError as e: must("부모" in str(e), "부모 없는 표는 거부: " + str(e)[:40])
    bad2 = json.loads(json.dumps(mp)); bad2["살"][0]["부위"] = "없는부위"
    try: check_map(bad2); must(False, "없는 부위 거부")
    except ValueError: must(True, "없는 부위 번호는 거부")
    # 옛 표(547판: 버전 1·손소품표 없음) 거부 — 직접 준 경로는 멈추고, 자동으로 찾은 사본은 건너뛰어 저장소 표를 읽음
    old = json.loads(json.dumps(mp)); old["버전"] = 1; old.pop("손소품표", None); old["부위번호"] = {k: v for k, v in old["부위번호"].items() if k != "소품"}
    try: check_map(old); must(False, "옛 표 거부")
    except ValueError as e: must("옛 표" in str(e) and "손소품표" in str(e), "옛 표(버전 1·손소품표 없음) 거부: " + str(e)[:60])
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "입체")); op = os.path.join(td, "입체", "뼈대맵핑표.json")
        with open(op, "w", encoding="utf-8") as f: json.dump(old, f, ensure_ascii=False)
        keep = os.environ.get("JJ_ART"); os.environ["JJ_ART"] = td
        try:
            m2, src2 = load_map(); must(src2 != op and len(m2["손소품표"]["물건"]) == 7 and bool(MAP_REJECTED) and MAP_REJECTED[0][0] == op, f"D:\\art_train\\입체 의 옛 사본은 건너뛰고 {os.path.basename(str(src2))} 를 읽음(손소품 {len(m2['손소품표']['물건'])}종)")
            try: load_map(op); must(False, "직접 준 옛 표는 멈춤")
            except ValueError: must(True, "직접 준 옛 표는 분명한 오류로 멈춤")
        finally:
            if keep is None: os.environ.pop("JJ_ART", None)
            else: os.environ["JJ_ART"] = keep
    # 뼈 이름 대응: 리지파이 이름이 겹치지 않고, BVH 관절 이름이 별칭 포함해 풀림
    rg = [b["리지파이"] for b in mp["뼈"] if b.get("리지파이") and not b["리지파이"].startswith("(")]
    must(len(rg) == len(set(rg)) == 21, f"리지파이 이름 대응 {len(rg)}개 겹침 없음")
    j = apply_alias({"LeftShoulder": np.zeros(3), "LeftElbow": np.ones(3)}, mp)
    must("LeftArm" in j and "LeftForeArm" in j, "엑스센스식 이름(LeftShoulder·LeftElbow)이 카네기멜런 이름으로 풀림")
    # 비율: 등신 4.5·4.3·5.0, 키 1.58·1.70
    for n, H in ((4.5, 1.58), (4.5, 1.70), (4.3, 1.58), (5.0, 1.70)):
        rest = build_rest(mp, H, n); pose = fk(rest, dirs_from_table({}, mp, rest)); m = measure(mp, rest, pose)
        must(abs(m["키"] / m["머리높이"] - n) < 0.1 and abs(m["키"] - H) / H < 0.02, f"등신 {n}·키 {H}: 실측 키 {m['키']:.3f}m·머리 {m['머리높이']:.3f}m → {m['키'] / m['머리높이']:.2f}등신")
    rest = build_rest(mp, 1.58, 4.5); L = rest["치수"]
    must(abs((L["목"] + L["머리"]) / L["머리높이"] - 1.0881) < 0.01 and abs(L["윗다리"] + L["아랫다리"] - 1.98 * L["머리높이"]) < 0.05 * L["머리높이"], f"마디 길이: 윗다리 {L['윗다리']:.3f} 아랫다리 {L['아랫다리']:.3f} 몸통 {L['몸통']:.3f}")
    rm = build_rest(mp, 1.70, 4.5)["치수"]["머리높이"]; rf = build_rest(mp, 1.58, 4.5)["치수"]["머리높이"]
    must(rm > rf, f"남자(1.70m)의 머리 {rm * 100:.1f}cm 가 여자(1.58m)의 {rf * 100:.1f}cm 보다 큼")
    try: dims(mp, 2.0, 0.3); must(False, "너무 작은 등신 거부")
    except ValueError: must(True, "다리가 안 나오는 작은 등신은 거부")
    # 자세표: 서기·앉기 — 발바닥 닿음, 앉기는 허벅지가 앞으로
    for nm in ("서기", "앉기", "걷기", "엎드림", "두팔들기"):
        rest = build_rest(mp, 1.58, 4.5); sp = {"종류": "표", "이름": nm, "방향": mp["자세표"]["자세"][nm]}
        s = solve_person({"키": 1.58, "등신": 4.5, "자세": sp}, mp); z = place_zshift(s, 0.0)
        V_, F_, P_, B_, _ = mesh_arrays(mp, rest); low = pose_points(rest, s["pose"], V_, B_)[:, 2].min() + z
        must(abs(foot_sole(mp, rest, s["pose"]) + z) < 1e-9 and low <= 0.002 + 1e-9, f"{nm}: 발바닥을 받침면에 올림(올림 {z:.3f}m, 가장 낮은 점 {low * 100:.2f}cm)")
        L0 = {b["이름"]: b["길이"] for b in rest["뼈"]}
        must(all(abs(np.linalg.norm(s["pose"][k]["꼬리"] - s["pose"][k]["머리"]) - L0[k]) < 1e-9 for k in L0), f"{nm}: 마디 길이가 자세 따라 변하지 않음")
    s_sit = solve_person({"키": 1.58, "등신": 4.5, "자세": {"종류": "표", "이름": "앉기", "방향": mp["자세표"]["자세"]["앉기"]}}, mp)
    th = s_sit["pose"]["thigh.L"]; must(th["꼬리"][1] - th["머리"][1] > 0.8 * s_sit["rest"]["표"]["thigh.L"]["길이"], "앉기: 허벅지가 앞(+y)을 향함")
    s_st = solve_person({"키": 1.58, "등신": 4.5, "자세": {"종류": "표", "이름": "서기", "방향": {}}}, mp)
    zs_sit, zs_st = place_zshift(s_sit, 0), place_zshift(s_st, 0)
    must(s_sit["pose"]["head"]["꼬리"][2] + zs_sit < s_st["pose"]["head"]["꼬리"][2] + zs_st - 0.3, f"앉은 키(머리 꼭대기 {s_sit['pose']['head']['꼬리'][2] + zs_sit:.2f}m)가 선 키({s_st['pose']['head']['꼬리'][2] + zs_st:.2f}m)보다 30cm 넘게 낮음")
    # 사원수 왕복: 사원수로 다시 쌓은 틀·위치가 풀이와 같음
    restR = s_sit["restR"]; q = local_quats(s_sit["rest"], restR, s_sit["pose"]); P = compose_from_quats(s_sit["rest"], restR, q)
    err = max(float(np.linalg.norm(P[k]["꼬리"] - s_sit["pose"][k]["꼬리"])) for k in P)
    must(err < 1e-9, f"기본 움직임(사원수) 왕복 오차 {err:.2e} m — 블렌더도 같은 식으로 뼈를 세움")
    # 몸방향: 앞(+y)이 북 0·동 90 으로 놓이는지
    for d, want in ((0, (0, 1)), (90, (1, 0)), (180, (0, -1)), (270, (-1, 0))):
        w = to_world({"몸방향": d, "자리": [0, 0], "_올림z": 0}, [0, 1, 0]); must(abs(w[0] - want[0]) < 1e-9 and abs(w[1] - want[1]) < 1e-9, f"몸방향 {d}도 → 앞이 {tuple(int(round(x)) for x in w[:2])}")
    # 가짜 BVH: 서기 그대로 읽힘 · 몸이 보는 쪽(+Z)이 뼈대 앞(+y)으로 · 100스타일식 이름도 읽힘
    with tempfile.TemporaryDirectory() as td:
        f, nch = _fake_bvh(os.path.join(td, "가짜.bvh")); jn, order, data = parse_bvh(f)
        must(data.shape == (3, nch) and "LeftToeBase_end" in jn, f"가짜 BVH 읽기: 관절 {len(jn)}개·{data.shape[0]}칸·값 {nch}개")
        pj = yup_to_zup(bvh_joints(f, 1))
        for n, a in (("정상", 0),):
            pl = {"키": 1.58, "등신": 4.5, "자세": {"종류": "동작", "파일": f, "칸": 1, "숙임": a}}
            s = solve_person(pl, mp); d = s["dirs"]
            must(d["thigh.L"][2] < -0.99 and d["shin.R"][2] < -0.99 and d["upper_arm.L"][2] < -0.99, "서 있는 가짜 동작: 다리·팔이 아래")
            must(abs(d["head"][2] - 1) < 0.02 and abs(d["spine"][2] - 1) < 0.02, "머리·몸통이 위")
            must(d["foot.L"][1] > 0.9 and d["foot.R"][1] > 0.9, "발끝이 앞(+y) — 발 관절→발끝 관절 방향")
            must(d["shoulder.L"][0] < -0.9 and d["shoulder.R"][0] > 0.9 and d["pelvis.L"][0] < -0.99, "왼쪽 어깨·엉덩이는 −x(인물 왼쪽), 오른쪽은 +x")
            must(abs(s["sole"] + 0.0) < 1.0 and not s["기록"], "관절을 모두 찾음(기록 비어 있음)")
        # 몸을 돌려도(Y 둘레 120도) 몸 기준 방향은 같아야 한다
        txt = open(f, encoding="utf-8").read().replace("CHANNELS 6 Xposition Yposition Zposition Zrotation Yrotation Xrotation", "CHANNELS 6 Xposition Yposition Zposition Zrotation Yrotation Xrotation")
        lines = txt.split("\n"); k = lines.index("MOTION"); v = lines[k + 3].split(); v[4] = "120"; lines[k + 3] = " ".join(v)
        g = os.path.join(td, "돈.bvh"); open(g, "w", encoding="utf-8").write("\n".join(lines))
        s2 = solve_person({"키": 1.58, "등신": 4.5, "자세": {"종류": "동작", "파일": g, "칸": 0}}, mp)
        must(max(float(np.linalg.norm(s2["dirs"][k_] - solve_person({"키": 1.58, "등신": 4.5, "자세": {"종류": "동작", "파일": f, "칸": 0}}, mp)["dirs"][k_])) for k_ in s2["dirs"]) < 0.02, "동작 기록의 방향(Y 120도 돌림)과 상관없이 몸 기준 방향이 같음")
        # 관절 하나 빠진 기록: 손가락 관절이 없으면 아랫팔 방향을 이어감(기록에 남김)
        lines2 = open(f, encoding="utf-8").read().replace("FingerBase", "XX1").replace("HandIndex1", "XX2")
        h = os.path.join(td, "손가락없음.bvh"); open(h, "w", encoding="utf-8").write(lines2)
        s3 = solve_person({"키": 1.58, "등신": 4.5, "자세": {"종류": "동작", "파일": h, "칸": 0}}, mp)
        must("hand.L" in s3["기록"] and abs(float(s3["dirs"]["hand.L"] @ s3["dirs"]["forearm.L"]) - 1) < 0.01, "손가락 관절이 없으면 아랫팔 방향을 이어감: " + str(s3["기록"].get("hand.L")))
        # 숙임: 윗몸이 앞으로
        s4 = solve_person({"키": 1.58, "등신": 4.5, "자세": {"종류": "동작", "파일": f, "칸": 0, "숙임": 30}}, mp)
        must(s4["dirs"]["spine.002"][1] > 0.2 and s4["dirs"]["thigh.L"][2] < -0.99, f"숙임 30도: 윗몸 앞으로 {s4['dirs']['spine.002'][1]:.2f}, 다리는 그대로")
        # 계획 만들기: 배치 파일 모양의 가짜 자료
        act = {"장": [{"id": "k99", "인물": [{"누구": "sae", "자리": [2.5, 2.1], "몸방향": 0, "자세": "앉기"},
                                           {"누구": "sin", "자리": [3.9, 2.0], "자세": {"동작기록": os.path.basename(f)[:-4], "칸": 1}, "시선": "sae"},
                                           {"누구": "통장", "종류": "상자", "자리": [1, 1], "자세": "서기"}, {"누구": "sae2", "자리": [1, 1], "자세": "없는자세"}]}]}
        shots = [{"id": "식탁_컷k99", "인물": [], "_올림": 14.0}, {"id": "식탁_중간", "인물": [{"누구": "sae", "자리": [2.5, 2.1], "자세": "앉기", "몸방향": 0, "바닥높이": 14.0}], "_올림": 14.0}]
        pk = rig_pack(shots, mp, act, bvh_dir=td)
        c = pk["각도"]["식탁_컷k99"]["사람"]
        must(len(c) == 4 and c[0]["자세"]["앉음"] and c[0]["키"] == 1.58 and c[1]["키"] == 1.70 and c[1]["자세"]["종류"] == "동작", "배치 컷 읽기: 앉기·동작 기록 칸·키(성별 아닌 인물표)")
        must(abs(c[1]["몸방향"] - 274.09) < 0.1, f"몸방향 없으면 시선 쪽을 봄: {c[1]['몸방향']:.1f}도 (서쪽에 가깝게)")
        must(c[2]["뼈대"] is False and c[2]["번호"] == 2, "상자 인형(통장)은 뼈대 아님·번호 유지")
        must(any("자세 「없는자세」" in w for w in pk["각도"]["식탁_컷k99"]["경고"]), "모르는 자세는 서기로 두고 경고")
        m = pk["각도"]["식탁_중간"]["사람"][0]; must(abs(m["바닥높이"]) < 1e-9, "올림(14m) 뺀 바닥높이 0")
        json.dumps(pk, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    # 등신 고정(총감독 결정): 인물별·배치 값을 줘도 4.5
    m2 = json.loads(json.dumps(mp)); m2["등신"]["인물별"] = {"sae": 4.3}
    must(dungsin_of(m2, "sae", 5.0) == 4.5 and dungsin_of(mp) == 4.5, "등신은 인물별·배치 값을 줘도 4.5 고정")
    # 손 소품: 7종이 손 뼈에 붙고 자세를 따라 움직임(손과의 거리 불변)
    tabp = mp["손소품표"]["물건"]
    must({"휴대폰", "견적서", "서류", "안경", "형광펜", "줄자", "열쇠"} <= set(tabp), "손소품표에 휴대폰·견적서·서류·안경·형광펜·줄자·열쇠")
    sols = {nm: solve_person({"키": 1.58, "등신": 4.5, "자세": {"종류": "표", "이름": nm, "방향": mp["자세표"]["자세"][nm]}}, mp) for nm in ("서기", "두팔들기", "앉기")}
    for pn in ("휴대폰", "견적서", "서류", "안경", "형광펜", "줄자", "열쇠"):
        for hand, hb in (("오른", "hand.R"), ("왼", "hand.L")):
            dist = []
            for nm, sl in sols.items():
                rest = sl["rest"]; V, F, P_, B_, parts, rg = mesh_arrays_ex(mp, rest, [{"이름": pn, "손": hand}]); a, b = rg[0]["점범위"]
                Q = pose_points(rest, sl["pose"], V, B_); dist.append(float(np.linalg.norm(Q[a:b].mean(0) - sl["pose"][hb]["머리"])))
                assert (B_[a:b] == rest["표"][hb]["번호"]).all() and (P_[a:b] == 12).all() and F.max() < len(V)
            must(max(dist) - min(dist) < 1e-9 and 0.02 < dist[0] < 0.25, f"손소품 {pn}({hand}손): 자세가 바뀌어도 손목에서 {dist[0] * 100:.1f}cm 그대로(손 뼈에 붙음)") if pn in ("휴대폰", "열쇠") else None
            ok = ok and (max(dist) - min(dist) < 1e-9 and 0.02 < dist[0] < 0.25)
    sl = sols["두팔들기"]; rest = sl["rest"]; V, F, P_, B_, parts, rg = mesh_arrays_ex(mp, rest, [{"이름": "휴대폰", "손": "오른"}]); Q = pose_points(rest, sl["pose"], V, B_)
    must(Q[rg[0]["점범위"][0]:rg[0]["점범위"][1], 2].mean() > Q[:, 2].mean(), "두 팔을 들면 휴대폰이 몸 평균 높이보다 위로 올라감")
    try: prop_pieces(mp, sols["서기"]["rest"], "없는물건", "오른"); must(False, "없는 소품 거부")
    except ValueError: must(True, "손소품표에 없는 이름은 거부")
    # 움직이는 세트 소품(경첩): 노트북 뚜껑·문·기울어진 난간
    lid = {"이름": "노트북뚜껑", "경첩": [2.5, 2.83, 0.77], "축": [-1, 0, 0], "뻗음": [0, -1, 0], "판": {"폭": 0.32, "두께": 0.012, "길이": 0.22}, "열림": 100, "범위": [0, 135]}
    door = {"이름": "방문", "경첩": [0.0, 1.0, 0.0], "축": [0, 0, 1], "뻗음": [0, 1, 0], "판": {"폭": 2.0, "두께": 0.04, "길이": 0.9}, "중심옮김": [1.0, 0], "열림": 0, "범위": [0, 120]}
    rail = {"이름": "난간", "경첩": [4.0, 1.0, 1.0], "축": [0, 1, 0], "뻗음": [0, 0, 1], "판": {"폭": 0.05, "두께": 0.05, "길이": 1.0}, "열림": 0, "범위": [-30, 30]}
    c0, R0, V0 = hinge_pose(lid, 0); c1, R1, V1 = hinge_pose(lid, 100)
    must(abs(c0[2] - 0.77) < 0.01 and c0[1] < 2.83, f"뚜껑 닫힘(0도): 본체 위에 눕고 앞쪽(−y)으로 뻗음, 중심 {np.round(c0, 3).tolist()}")
    must(V1[:, 2].max() > 0.77 + 0.2 * math.sin(math.radians(100)) - 0.02 and c1[2] > 0.77 + 0.09, f"뚜껑 100도: 판이 위로 섬, 윗끝 높이 {V1[:, 2].max():.3f}m")
    dv = lambda V: sorted(float(np.linalg.norm(np.cross(v - np.array(lid['경첩']), np.array([1.0, 0, 0])))) for v in V)
    must(np.allclose(dv(V0), dv(V1), atol=1e-9), "열림을 바꿔도 모서리와 경첩 축 사이 거리가 그대로(판이 휘거나 늘지 않음)")
    must(abs(hinge_angle(lid, 200) - 135) < 1e-9 and abs(hinge_angle(lid, -5) - 0) < 1e-9 and abs(hinge_angle(lid) - 100) < 1e-9, "열림 각도는 범위 안으로 잘리고 값이 없으면 사양값")
    cd, Rd, Vd = hinge_pose(door, 90); c00, _, V00 = hinge_pose(door, 0)
    must(c00[1] > 1.4 and abs(c00[0]) < 0.1 and abs(cd[0] + 0.45) < 0.01 and abs(cd[1] - 1.0) < 0.01 and abs(c00[2] - 1.0) < 1e-9, f"문 0도는 +y 쪽 닫힘, 90도는 −x 쪽(경첩 둘레 오른손 회전), 높이 1m 가운데 — {np.round(cd, 2).tolist()}")
    cr, _, Vr = hinge_pose(rail, 20); cr0, _, _ = hinge_pose(rail, 0)
    must(abs(cr0[0] - 4.0) < 1e-9 and cr[0] != cr0[0] and abs(math.degrees(math.atan2(cr[0] - 4.0, cr[2] - 1.0)) - 20) < 1e-6 or abs(math.degrees(math.atan2(-(cr[0] - 4.0), cr[2] - 1.0)) - 20) < 1e-6, "난간 20도: 세로 판이 경첩에서 20도 기운 위치")
    must(apply_open([lid, door], {"노트북뚜껑": 50})["노트북뚜껑"] == 50 and apply_open([lid, door], None)["방문"] == 0, "열림 값 한 개로 조절·없으면 사양값")
    try: apply_open([lid], {"뚜겅": 10}); must(False, "오타 이름 거부")
    except ValueError: must(True, "열림 값의 이름 오타는 조용히 넘기지 않고 거부")
    # 진짜 동작 기록(있으면): 걷기·앉았다일어나기
    bd = os.environ.get("JJ_BVH_DIR") or next((d for d in ("/mnt/attach/outputs/bvh", r"D:\art_train\자세\동작_원본") if os.path.isdir(d)), None)
    if bd:
        for fn, fr in (("16_15.bvh", 204), ("13_01.bvh", 60), ("13_01.bvh", 400), ("13_20.bvh", 120)):
            if not os.path.exists(os.path.join(bd, fn)): continue
            s = solve_person({"키": 1.58, "등신": 4.5, "자세": {"종류": "동작", "파일": os.path.join(bd, fn), "칸": fr}}, mp); rest = s["rest"]
            Lc = {b["이름"]: b["길이"] for b in rest["뼈"]}
            must(not s["기록"] and all(abs(np.linalg.norm(s["pose"][k]["꼬리"] - s["pose"][k]["머리"]) - Lc[k]) < 1e-9 for k in Lc), f"진짜 기록 {fn} {fr}칸: 관절 모두 찾음·마디 길이 유지, 올림 {place_zshift(s, 0):.3f}m")
            must(abs(s["dirs"]["head"][2]) < 1.0 and np.isfinite(np.array(list(s["dirs"].values()))).all(), f"{fn} {fr}칸: 방향 값이 모두 유한")
    else: print("  (진짜 동작 기록 폴더 없음 — 가짜 자료만 시험함)")
    print("뼈대 계산 자체검사:", "통과" if ok else "실패"); return ok


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "맵핑표쓰기": print("씀", write_map(sys.argv[2] if len(sys.argv) > 2 else None)); sys.exit(0)
    sys.exit(0 if self_test() else 1)
