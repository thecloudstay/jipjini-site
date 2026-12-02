# -*- coding: utf-8 -*-
r"""세트 방식 — 장소마다 3D 세트를 한 번 짓고, 카메라를 어디에 놓든 그 세트를 찍어 배경을 얻는다(2026-12-01 무대 감독).

대표 지적(2026-12-01): 「장소마다 스튜디오 모델을 만들고 거기서 배우가 연기」 · 「3D 스튜디오면 구도는 오히려 풍부해진다 — 원거리·근거리·확대·축소를
감독 마음대로」. 지금은 컷마다 그림 모델이 배경을 새로 「지어내」(색 밑그림 세기 0.9 = 거의 새로 그림) 같은 방이 컷마다 달라졌다.
이 도구는 ① 세트 명세(art/세트/<화>_<장소>.json) ② 아무 카메라 촬영 주문 ③ 찍기(블렌더 또는 scene3d) ④ 찍은 3D 그림에 칠만 얹는 그림 주문을 만든다.

  python set_build.py 명세 [--화 s01L]                              → art/세트/<화>_<장소>.json (장소 전부)
  python set_build.py 촬영 <세트.json> <촬영.json> [--각도 대원경,전경,…] [--배우 컷id] [--시간 밤]
  python set_build.py 찍기 <세트.json> <촬영.json> <출력> [--엔진 자동|블렌더|scene3d] [--자산대장 <json>]
                                       [--뼈대인형 [맵핑표.json] [--배치 <배치_동작 json>] [--자세모음 <json>]]   ← 덩어리 인형 대신 뼈대 인형(set_rig.py)
                                                                    → <출력>\<id>_색·깊이·윤곽·식별·셀.png + 모음.png + 찍기_기록.json
  python set_build.py 칠주문 <촬영.json> <찍은 폴더(그림 프로그램 기준 경로)> <회차> <출력.json> [--세기 0.35,0.5]
  python set_build.py 점검                                           → 블렌더·자산(CC0 가구) 있는지
  python set_build.py --자체검사
"""
import json, math, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 걸음표   # 세트·배경 걸음 수 한 자리(2026-12-02 정9)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
ART = os.environ.get("JJ_ART") or r"D:\art_train"
SET_DIR = os.path.join(ROOT, "art", "세트")
LAY_ACT = os.path.join(ROOT, "art", "배치_동작")
LAY_HOME = os.path.join(ROOT, "art", "배치_살림")
CODE_FONT = os.path.join(ART, "글꼴")
BG_ORDER = os.path.join(ROOT, "art", "주문")
NOWIN = 0x08000000 if os.name == "nt" else 0
W0, H0 = 1152, 864

PLACES = ["식탁", "거실", "방", "현관", "부동산앞", "아파트앞", "무대"]
NAMES = {"식탁": "신혼집 부엌 식탁(거실 겸 부엌)", "거실": "신혼집 거실(소파 앞)", "방": "지금 사는 방(책상 위 통장)", "현관": "새집 현관",
         "부동산앞": "부동산 사무소 앞 길", "아파트앞": "낡은 아파트 앞(단지 입구, 건물 정면)", "무대": "오프닝 단색 무대"}
SCENES = {"식탁": [8, 9, 11, 12, 13], "거실": [10], "방": [1, 6], "현관": [5], "부동산앞": [3], "아파트앞": [4, 13], "무대": [2]}

# ───────────────────────── 장소별 더하는 것(각본 기준, 2026-12-01) ─────────────────────────
# 배치 파일 「공통」·살림 뼈대에 없는 것만. 자리는 미터(방 남서 모서리 0,0 · 북 = +y · 위 = +z), 방향은 도(북 0·동 90).
# 「배우자리」는 각본 연기·지금 배치의 인물 자리에서 뽑아 따로 적음(아래 actor_spots).
EXTRA = {
    "식탁": {
        "붙박이": [{"종류": "식탁의자", "자리": [2.45, 2.1], "크기": [0.42, 0.42, 0.45], "색": [150, 104, 72], "_앉는자리": "sae(8·11장면)"},
                 {"종류": "식탁의자", "자리": [3.05, 2.1], "크기": [0.42, 0.42, 0.45], "색": [150, 104, 72], "_앉는자리": "sin(12장면 엎드림)"},
                 {"종류": "식탁의자", "자리": [1.55, 2.85], "크기": [0.42, 0.42, 0.45], "색": [150, 104, 72], "방향": 90},
                 {"종류": "형광등", "자리": [2.5, 2.0], "크기": [1.2, 0.18, 0.06], "바닥": 2.34, "색": [244, 244, 236]}],
        "살림": [{"종류": "전기밥솥", "자리": [3.25, 3.7], "크기": [0.3, 0.3, 0.28], "바닥": 0.85, "색": [236, 232, 222]},
               {"종류": "도마", "자리": [1.6, 3.65], "크기": [0.4, 0.26, 0.03], "바닥": 0.85, "색": [214, 186, 140]},
               {"종류": "달력", "자리": [4.98, 2.4], "크기": [0.02, 0.4, 0.55], "바닥": 1.35, "색": [242, 240, 232]},
               {"종류": "행주걸이", "자리": [2.9, 3.98], "크기": [0.3, 0.03, 0.04], "바닥": 1.05, "색": [200, 200, 196]}],
        "소품": [],
        "빛": {"밤": {"실내등": 140, "해세기": 0.3, "주변": 0.25, "하늘색": [40, 52, 96]}, "새벽3시": {"실내등": 0, "해세기": 0.1, "주변": 0.12, "하늘색": [24, 30, 66], "_메모": "노트북 화면 빛은 배우 층 이펙트"},
               "동트기전": {"실내등": 0, "해세기": 0.8, "해방위": 0, "해높이": 6, "주변": 0.35, "하늘색": [120, 140, 196]}, "일출": {"실내등": 0, "해세기": 2.0, "해방위": 80, "해높이": 8, "주변": 0.5, "하늘색": [250, 196, 150]}},
    },
    "거실": {
        "붙박이": [{"종류": "방석", "자리": [1.4, 2.4], "크기": [0.45, 0.45, 0.06], "색": [190, 120, 110]}],
        "살림": [], "소품": [],
        "빛": {"아침": {"실내등": 40, "해세기": 3.5, "해방위": 160, "해높이": 25, "주변": 0.7}},
    },
    "방": {
        "붙박이": [{"종류": "책상의자", "자리": [1.9, 2.65], "크기": [0.45, 0.45, 0.46], "색": [120, 120, 126]}],
        "살림": [], "소품": [{"종류": "통장(배우 자리 표시)", "자리": [2.0, 3.15], "크기": [0.1, 0.02, 0.14], "바닥": 0.75, "색": [170, 210, 160], "_배우": "통장"}],
        "빛": {"밤": {"실내등": 30, "해세기": 0.2, "주변": 0.2, "하늘색": [30, 36, 72], "_메모": "스탠드 빛 고임은 이펙트 층(빛 웅덩이)"}},
    },
    "현관": {
        "붙박이": [{"종류": "현관턱", "자리": [1.5, 1.2], "크기": [3.0, 0.08, 0.12], "색": [180, 176, 168]}],
        "살림": [], "소품": [{"종류": "운동화", "자리": [1.2, 0.6], "크기": [0.12, 0.28, 0.1], "색": [236, 236, 236]},
                         {"종류": "구두", "자리": [1.45, 0.62], "크기": [0.1, 0.26, 0.1], "색": [60, 46, 40]}],
        "빛": {"오후": {"실내등": 60, "해세기": 2.5, "해방위": 200, "해높이": 30, "주변": 0.6}},
    },
    "부동산앞": {
        "붙박이": [{"종류": "입간판", "자리": [7.6, 10.9], "크기": [0.55, 0.45, 0.95], "색": [236, 230, 210], "인쇄물": "입간판_매물"},
                 {"종류": "화분", "자리": [1.6, 11.9], "크기": [0.5, 0.5, 0.6], "색": [176, 104, 72]},
                 {"종류": "화분", "자리": [7.2, 11.9], "크기": [0.5, 0.5, 0.6], "색": [176, 104, 72]},
                 {"종류": "자판기", "자리": [11.9, 11.95], "크기": [0.9, 0.7, 1.8], "색": [196, 60, 54]},
                 {"종류": "우체통", "자리": [-0.6, 10.2], "크기": [0.45, 0.45, 1.1], "색": [200, 50, 44]},
                 {"종류": "가게앞상자", "자리": [11.0, 11.9], "크기": [0.6, 0.45, 0.5], "색": [196, 158, 108]}],
        "차량": [{"종류": "경차", "자리": [-1.8, 7.6], "크기": [1.5, 3.5, 1.45], "방향": 90, "색": [236, 236, 228], "_메모": "화면 왼쪽 길가 주차"},
                {"종류": "1톤트럭", "자리": [13.4, 7.6], "크기": [1.7, 4.8, 1.9], "방향": 90, "색": [70, 110, 170], "_메모": "화면 오른쪽 길가 주차(짐칸 비움)"},
                {"종류": "승용차", "자리": [9.5, 1.2], "크기": [1.75, 4.5, 1.4], "방향": 90, "색": [170, 172, 176], "_메모": "반대 방향 카메라(부동산 쪽에서 길 건너 볼 때) 뒤 배경"}],
        "나무": [],
        "행인자리": [{"누구": "delivery", "자리": [-0.5, 4.4], "자세": "걷기", "방향": 90, "길이m": 8.0, "_메모": "길 점경(오토바이 배달원 — 설정표 쓰는자리)"},
                  {"누구": "seller", "자리": [11.3, 11.3], "자세": "앉기", "방향": 180, "_메모": "평상에 앉은 할머니(매도인을 점경으로 깔 수 있음 — 설정표 쓰는자리)"},
                  {"누구": "broker", "자리": [2.4, 11.6], "자세": "서기", "방향": 180, "_메모": "문간에서 손 흔드는 조연 자리(3장면 끝)"}],
        "빛": {"낮": {"해세기": 4.0, "해방위": 200, "해높이": 50, "주변": 0.8}},
    },
    "아파트앞": {
        "붙박이": [{"종류": "경비실", "자리": [-1.6, 8.6], "크기": [2.0, 2.2, 2.4], "색": [214, 206, 186]},
                 {"종류": "경비실창", "자리": [-0.58, 8.6], "크기": [0.04, 1.2, 0.8], "바닥": 1.0, "색": [120, 150, 176]},
                 {"종류": "분리수거함", "자리": [11.0, 9.9], "크기": [1.6, 0.6, 1.0], "색": [90, 140, 110]}],
        "차량": [{"종류": "승용차", "자리": [1.6, 7.3], "크기": [1.75, 4.5, 1.4], "방향": 0, "색": [150, 40, 40], "_메모": "주차턱 칸"},
                {"종류": "경차", "자리": [10.4, 7.5], "크기": [1.5, 3.5, 1.45], "방향": 0, "색": [236, 232, 220]}],
        "나무": [{"종류": "단지나무", "자리": [-1.5, 11.0], "크기": [1, 1, 5.5]}, {"종류": "단지나무", "자리": [13.2, 11.0], "크기": [1, 1, 6.0]}],
        "행인자리": [{"누구": "guard", "자리": [0.4, 9.0], "자세": "서기", "방향": 120, "_메모": "4장면 배경 조연(눈인사)"},
                  {"누구": "kid", "자리": [8.0, 9.2], "자세": "걷기", "방향": 270, "길이m": 5.0, "_메모": "세발자전거 꼬마"},
                  {"누구": "grandpa", "자리": [11.2, 10.4], "자세": "앉기", "방향": 200, "_메모": "아파트 앞 벤치 할아버지(설정표 쓰는자리)"}],
        "빛": {"오후": {"해세기": 3.5, "해방위": 230, "해높이": 35, "주변": 0.7}, "새벽": {"해세기": 0.6, "해방위": 90, "해높이": 4, "주변": 0.35, "하늘색": [120, 140, 196]}},
    },
    "무대": {"붙박이": [], "살림": [], "소품": [], "빛": {"무대": {"해세기": 2.0, "해방위": 180, "해높이": 40, "주변": 0.9}},
             "_메모": "오프닝 양식(인물 색 단색 + 줄무늬) — 3D 세트 불필요. 받침대만 세트로 두고 판 색은 편집 쪽."},
}

SIGN_KINDS = ("간판", "돌출간판", "준공표지", "매물종이", "입간판")
TREE_KINDS = ("가로수",)

# 상자 종류 → 공개 자산(CC0 만) 찾는 말. 자산 파일 이름에 이 말이 들어 있으면 그 모형을 상자 크기에 맞춰 넣는다. 없으면 상자.
# 묶음: kenney_furniture_kit · kaykit_furniture_bits(가구) · kenney_nature_kit(나무) · polyhaven_all_models(가구 일부). 차·한국식 건물은 공개 묶음에 없어 직접 만든 모양.
ASSET_WORDS = {
    "식탁": ["kitchentable", "table"], "식탁의자": ["chair"], "책상의자": ["chairdesk", "chair"], "책상": ["desk"], "소파": ["loungesofa", "sofa"],
    "거실탁자": ["tablecoffee", "coffee_table", "table"], "냉장고": ["kitchenfridge", "fridge"], "싱크대": ["kitchensink", "kitchencabinet"],
    "가스레인지": ["kitchenstove", "stove"], "상부장": ["kitchencabinetupper", "cabinet"], "전자레인지": ["kitchenmicrowave", "microwave"],
    "쓰레기통": ["trashcan", "bin"], "이삿짐상자": ["cardboardbox", "box"], "브라운관TV": ["televisionvintage", "television"], "TV장식장": ["cabinettelevision", "cabinet"],
    "화분": ["pottedplant", "plant"], "신발장": ["bookcaseclosed", "cabinet"], "스탠드": ["lampsquaretable", "lamp"], "서랍장": ["drawer", "cabinet"],
    "옷장": ["wardrobe", "closet"], "노트북": ["laptop"], "관목": ["bush"], "머그": ["mug"], "방문": ["doorway"], "거울": ["mirror"], "전기밥솥": ["ricecooker", "toaster"], "자판기": ["vending"], "가로수": ["tree"], "단지나무": ["tree"],
    "공중전화": ["phone", "booth"], "볼라드": ["bollard", "post"], "평상": ["bench", "platform"], "우체통": ["mailbox", "postbox"], "전봇대": ["pole"], "가로등": ["streetlight", "lamp"], "입간판": ["sign"],
}
ASSET_PACKS = ["kenney_car_kit", "kenney_retro_urban_kit", "kenney_city_kit_commercial", "kenney_furniture_kit", "kaykit_furniture_bits", "kenney_furniture_pack_2018", "polyhaven_all_models", "kenney_nature_kit", "quaternius_stylized_nature_megakit"]


def _load(p, d=None):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return d

def _dump(p, d):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)

def _arg(a, k, d=None): return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d


# ───────────────────────── 명세 ─────────────────────────
def times_of(ep):
    """배경 주문 id 「<화>-배경-<장소>-<시간>-<컷>」 → {컷: 시간}."""
    out = {}
    for o in (_load(os.path.join(BG_ORDER, f"{ep}_배경.json"), {}) or {}).get("주문") or []:
        p = o.get("id", "").split("-")
        if len(p) >= 5:
            for k in o.get("컷") or []: out[k] = p[3]
    return out


def pose_kind(p):
    s = json.dumps(p.get("자세"), ensure_ascii=False)
    return "앉기" if ("앉기" in s or "엎드림" in s) else "서기"


def actor_spots(shots):
    """컷들의 인물 → 배우 자리(누구·자리·서기/앉기·몸방향·쓰는 컷). 같은 사람이 0.15m 안이면 한 자리."""
    spots = []
    for s in shots:
        for p in s.get("인물") or []:
            if not p.get("자리"): continue
            k = pose_kind(p); xy = [round(float(p["자리"][0]), 2), round(float(p["자리"][1]), 2)]
            hit = next((x for x in spots if x["누구"] == p.get("누구") and x["자세"] == k and math.dist(x["자리"], xy) <= 0.15), None)
            if hit: hit["컷"].append(s["id"]); continue
            spots.append({"누구": p.get("누구"), "자리": xy, "자세": k, "몸방향": p.get("몸방향"), "바닥높이": p.get("바닥높이", 0.0), "컷": [s["id"]]})
    return spots


def split_common(com):
    """배치 「공통.가구」 → 붙박이·소품·간판·나무."""
    out = {"붙박이": [], "소품": [], "간판": [], "나무": []}
    leaves = {tuple(f["자리"]): f for f in com.get("가구") or [] if str(f.get("종류", "")).endswith("잎")}
    for f in com.get("가구") or []:
        k = str(f.get("종류", ""))
        if k.endswith("잎"): continue
        if k in TREE_KINDS:
            lf = leaves.get(tuple(f["자리"])); h = (float(lf.get("바닥", 3.0)) + lf["크기"][2]) if lf else f["크기"][2] * 1.6
            out["나무"].append({"종류": k, "자리": f["자리"], "크기": [1, 1, round(h, 2)]}); continue
        if f.get("소품"): out["소품"].append(dict(f)); continue
        if k in SIGN_KINDS or f.get("인쇄물"): out["간판"].append(dict(f)); continue
        out["붙박이"].append(dict(f))
    return out


def with_assets(items):
    for it in items:
        k = str(it.get("종류", ""))
        w = ASSET_WORDS.get(k) or next((v for kk, v in ASSET_WORDS.items() if kk in k), None)
        if w: it["자산찾는말"] = w
    return items


def solve_cams(com, shots):
    """컷 카메라를 scene3d 로 풀어 {컷: 카메라}. 그림 프로그램 없이 돎."""
    import contextlib, io
    sys.path.insert(0, HERE); import scene3d as S
    out = {}
    for s in shots:
        sh = S._merge(com, s); prev = (S.W, S.H)
        try:
            S.set_screen(S.screen_of(sh))
            with contextlib.redirect_stdout(io.StringIO()): _sc, cam, size, angle, *_ = S.build(sh)
            out[s["id"]] = {"자리": [round(float(x), 3) for x in cam.C], "보는점": [round(float(x), 3) for x in cam.L], "세로화각": round(float(cam.vfov), 2),
                            "기울기": round(float(cam.roll or 0.0), 1), "크기": size, "각도": angle}
        except Exception as e: out[s["id"]] = {"오류": repr(e)[:160]}
        finally: S.set_screen(prev)
    return out


SIZE_ORDER = ["대원경", "원경", "전신", "무릎", "허리", "가슴", "얼굴", "아주 가까이", "끼워 넣기"]
ROLE = {"대원경": "전경", "원경": "전경", "전신": "전경", "무릎": "중간", "허리": "중간", "가슴": "중간", "얼굴": "가까이", "아주 가까이": "가까이", "끼워 넣기": "끼워 넣기"}

def base_spots(cams, outdoor):
    """「기본 자리 추천」 — 지금 컷 카메라를 가까운 것끼리 묶은 출발점(강제 아님. 컷은 세트 안 어디에든 카메라를 둘 수 있음)."""
    R = 2.5 if outdoor else 0.8; groups = []
    def az(c): f = [c["보는점"][i] - c["자리"][i] for i in range(3)]; return math.degrees(math.atan2(f[0], f[1])) % 360
    order = sorted((k for k in cams if "자리" in cams[k]), key=lambda k: (SIZE_ORDER.index(cams[k]["크기"]) if cams[k].get("크기") in SIZE_ORDER else 9, k))
    for k in order:
        c = cams[k]
        g = next((g for g in groups if math.dist(g["카메라"]["자리"], c["자리"]) <= R and abs((az(g["카메라"]) - az(c) + 180) % 360 - 180) <= 35), None)
        if g: g["쓰던컷"].append(k); continue
        groups.append({"이름": f"{ROLE.get(c.get('크기'), '중간')}·{k}", "카메라": {x: c[x] for x in ("자리", "보는점", "세로화각", "기울기")}, "쓰던컷": [k]})
    return groups


HOME_CLEAR = 0.35   # 인물 발자리에서 바닥 상자 가장자리까지 최소 거리(scene3d_bg 와 같은 규칙)
CAR_PARTS = ("차량바퀴", "차체", "차캐빈")
# 받아 둔 자산 목록(tools/art/자산묶음_목록.json)에 차·한국식 거리 묶음이 없음 — 받을 후보(이용조건 원문 확인 전에는 쓰지 않음)
WANT_ASSETS = [{"이름": "Kenney Car Kit", "쓰임": "승용차·경차·트럭·승합차 모형(차량 조각 상자 대신)", "이용조건": "CC0 로 알려짐 — 받기 전 공식 쪽 원문 확인 필요"},
               {"이름": "Kenney City Kit (Suburban·Commercial·Roads)", "쓰임": "길·인도 경계석·가로등·건물 조각", "이용조건": "CC0 로 알려짐 — 받기 전 확인 필요"},
               {"이름": "Poly Haven 모형 중 차·자전거·오토바이", "쓰임": "오토바이·자전거(부동산앞·아파트앞)", "이용조건": "CC0(이미 받기 목록에 있는 창구) — 실제 파일 있는지 대표 컴퓨터 점검으로 확인"}]


def _gap(it, xy):
    a = math.radians(float(it.get("방향", 0))); dx, dy = xy[0] - it["자리"][0], xy[1] - it["자리"][1]
    lx, ly = dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
    sx, sy = (list(it.get("크기", [1, 1])) + [1])[:2]
    return math.hypot(max(0.0, abs(lx) - sx / 2), max(0.0, abs(ly) - sy / 2))


def _overlap(a, b, pad=0.01):
    def fr(f):
        sz = (list(f.get("크기") or [1, 1, 1]) + [1])[:3]; z0 = float(f.get("바닥", 0.0)); return [f["자리"][0], f["자리"][1], z0 + sz[2] / 2], sz
    (ca, sa), (cb, sb) = fr(a), fr(b)
    return all(abs(ca[i] - cb[i]) < (sa[i] + sb[i]) / 2 - pad for i in range(3))


def merge_extra_home(ep, place, spots, have):
    """소품 담당 추가안(art/배치_살림/<화>_추가안.json) → (넣을 것, 차량 조각, 뺀 것). 바닥 상자는 배우 발자리 0.35m 안이면 뺌, 기존 가구와 겹치면 뺌(얹음은 허용)."""
    d = ((_load(os.path.join(LAY_HOME, f"{ep}_추가안.json"), {}) or {}).get("장소") or {}).get(place) or {}
    keep, cars, drop = [], [], []
    for it in d.get("가구") or []:
        it = {k: v for k, v in it.items()}
        floor = it.get("벽", "바닥") == "바닥" or float(it.get("바닥", 0.0)) < 0.05
        why = None
        if floor and not it.get("얹음"):
            for sp in spots:
                if float(sp.get("바닥높이") or 0) > 0.2: continue
                if _gap(it, sp["자리"]) < HOME_CLEAR: why = f"배우 발자리({sp['누구']} {sp['자리']}) {HOME_CLEAR}m 안"; break
        surf = [h for h in have if (list(h.get("크기") or [0, 0, 1]) + [1])[2] <= 0.2 and h["크기"][0] * h["크기"][1] >= 2.0 and float(h.get("바닥", 0)) < 0.05]
        for h in surf:   # 인도·보도·복도 바닥 위에 놓이는 것은 겹침이 아니라 그 윗면에 올림
            if _gap(it, h["자리"]) == 0.0 or _overlap(dict(it, 바닥=0.0), h):
                top = float(h.get("바닥", 0)) + h["크기"][2]
                if float(it.get("바닥", 0.0)) < top: it["바닥"] = round(top, 3); it["_올림"] = h.get("종류")
        if why is None and not it.get("얹음") and min((list(it.get("크기", [1, 1, 1])) + [1])[:3]) > 0.05 and it.get("종류") not in CAR_PARTS:
            hit = next((h.get("종류") for h in have if h not in surf and _overlap(it, h)), None)
            if hit: why = f"이미 있는 가구와 겹침({hit})"
        if why: drop.append([it.get("종류"), it.get("_소품"), why]); continue
        (cars if it.get("종류") in CAR_PARTS else keep).append(it)
    return keep, cars, drop


def spec(ep, place, solve=True):
    L = _load(os.path.join(LAY_ACT, f"{ep}_{place}.json"), {}) or {}
    com = L.get("공통") or {}; shots = L.get("장") or []
    home = ((_load(os.path.join(LAY_HOME, f"{ep}.json"), {}) or {}).get("장소") or {}).get(place) or {}
    ex = EXTRA.get(place, {}); parts = split_common(com); tm = times_of(ep)
    outdoor = bool((com.get("방") or {}).get("야외"))
    cams = solve_cams(com, shots) if solve else {}
    times = sorted(set(tm.get(s["id"], "무대" if place == "무대" else "?") for s in shots))
    spots = actor_spots(shots)
    add, car_parts, dropped = merge_extra_home(ep, place, spots + [dict(x, 바닥높이=0) for x in ex.get("행인자리", [])], parts["붙박이"] + list(home.get("가구") or []))
    if car_parts: ex = dict(ex, 차량=[])   # 소품 담당의 조각 차량(바퀴·차체·캐빈)이 있으면 그것을 씀(같은 자리 중복 방지)
    S = {
        "화": ep, "장소": place, "이름": NAMES.get(place, place), "판": "초안 1(2026-12-01 무대 감독)",
        "설명": "장소 3D 세트 명세 — 한 번 짓고 모든 컷이 이 세트를 찍는다(카메라는 세트 안 어디든). set_build.py 찍기 → 블렌더(또는 scene3d) 가 이 파일로 세트를 짓는다.",
        "각본장면": SCENES.get(place, []), "시간대": times,
        "방": com.get("방"), "문": com.get("문") or [], "창": com.get("창") or [], "재질": {k: v for k, v in (com.get("재질") or {}).items() if not k.startswith("_")},
        "붙박이": with_assets(parts["붙박이"] + [dict(x) for x in ex.get("붙박이", [])]),
        "살림": with_assets([{k: v for k, v in it.items() if k != "얹음"} for it in home.get("가구") or []] + [dict(x) for x in ex.get("살림", [])] + add),
        "추가안뺌": dropped, "차량조각": car_parts,
        "살림지시어": home.get("지시어"),
        "소품": with_assets(parts["소품"] + [dict(x) for x in ex.get("소품", [])]),
        "간판": parts["간판"], "차량": [dict(x) for x in ex.get("차량", [])], "나무": with_assets(parts["나무"] + [dict(x) for x in ex.get("나무", [])]),
        "행인자리": [dict(x) for x in ex.get("행인자리", [])],
        "배우자리": spots,
        "빛": ex.get("빛", {}),
        "기본자리추천": base_spots(cams, outdoor) if cams else [],
        "컷카메라": cams,
        "받을자산": WANT_ASSETS if (outdoor or car_parts) else [],
        "자산": {"쓰는묶음(CC0)": ASSET_PACKS, "없을때": "같은 크기 상자(차·나무는 직접 만든 모양). 한국 90년대 건물·간판·차는 공개 묶음에 없어 상자·직접 모양 + 인쇄물 붙이기"},
    }
    if ex.get("_메모"): S["_메모"] = ex["_메모"]
    # 세트 규칙 가·나·다(art/장면제작_표준.md) — 그림 담당 · 형태 · 창밖 판
    import set_shapes as SH
    S["그림담당"] = SH.owner(S, _load(os.path.join(ROOT, "art", "소품", f"{ep}_소품대장.json"), {}), place)
    tb = SH.tables_of(S); shaped = [it.get("종류") for g in ("붙박이", "살림", "소품") for it in S[g] if SH.shape_of(it.get("종류"))[0]]
    S["형태"] = {"조각가구": shaped, "설명": "set_shapes.py 모양(다리·문짝·손잡이·상판·수전). 공개 자산이 맞으면 블렌더는 자산을 우선, 없으면 이 조각."}
    if not outdoor and S.get("창"):
        S["창밖"] = {"방식": "세트 창 바깥에 실제로 세운 건물 줄(맞은편 동 16~28m · 먼 동 38~50m)·땅(방 바닥 14m 아래)·하늘(시간대 색) — 사후 붙이기 금지",
                    "시간대별상자수": {t: len(SH.outside(S, t)) for t in times if t in SH.OUT_PAL}}
    S["요약"] = {"붙박이": len(S["붙박이"]), "살림": len(S["살림"]), "소품": len(S["소품"]), "간판": len(S["간판"]), "차량": len(S["차량"]), "차량조각": len(S["차량조각"]), "추가안넣음": len(add), "추가안뺌": len(dropped), "나무": len(S["나무"]),
               "행인자리": len(S["행인자리"]), "배우자리": len(S["배우자리"]), "컷": len(shots), "기본자리추천": len(S["기본자리추천"]),
               "자산찾는말붙은상자": sum(1 for g in ("붙박이", "살림", "소품", "나무") for it in S[g] if it.get("자산찾는말"))}
    return S


# ───────────────────────── 촬영(아무 카메라) ─────────────────────────
ANGLES = ["대원경", "전경", "중간", "가까이", "부감", "낮은앙각"]

LEADS = ("sae", "sin")   # 주인공 — art/점검/합격선.json 「세트.주인공」과 같게(가까이 기준 배우 고를 때만 씀)
STAND_GAP, STAND_NUDGE, STAND_EDGE = 0.5, 0.6, 0.3   # 겹침 판정 거리 · 비키는 걸음 · 벽에서 띄울 거리(m)
KEY_H, FULL_RATIO = 1.6, 0.40   # 야외 전경: 서 있는 키 1.6m 가 화면 높이의 0.40 이 되게(합격선 높이_최소 0.35 + 여유)


def stood(S, who=None):
    """세트 찍기에서 실제로 세우는 배우 = 사람마다 첫 자리(scene3d_list·_anchor 가 같은 목록을 씀).
    고침 2026-12-01(카메라 원인 덤1·⑦): 예전엔 _anchor 가 모든 자리 평균, 인형은 첫 자리만 세워 중심이 0.93m 어긋났고,
    서로 다른 컷에만 나오는 두 사람(무대 sae·sin 둘 다 1.5,1.5)이 한 자리에 겹쳐 섰다 → 같은 컷을 안 쓰는 두 사람이 0.5m 안이면 한쪽을 옆으로 비킴.
    비키는 차례: 받침 위에 선 사람(바닥높이 > 0 — 옮기면 공중에 뜸)은 그대로, 그다음 주인공, 그다음 나머지. 비킨 자리는 방 안·가구 바닥 자리 밖만.
    걸음은 1.0m 먼저(가까이 화면 폭 0.70m 밖으로 — 0.6m 로는 옆 사람이 변에 걸려 잘림 0.64), 안 되면 0.6m."""
    R = S["방"]; RW, RD = float(R["가로"]), float(R["세로"]); first = []; seen = set()
    for sp in S.get("배우자리") or []:
        if (who and sp["누구"] not in who) or sp["누구"] in seen: continue
        seen.add(sp["누구"]); first.append(dict(sp))
    foot = []
    for g in ("붙박이", "살림"):
        for it in S.get(g) or []:
            if not it.get("자리") or not it.get("크기"): continue
            sx, sy = float(it["크기"][0]), float(it["크기"][1])
            if 45 < float(it.get("방향", 0) or 0) % 180 < 135: sx, sy = sy, sx
            foot.append((float(it["자리"][0]), float(it["자리"][1]), sx / 2 + 0.15, sy / 2 + 0.15))
    free = lambda q: all(not (abs(q[0] - x) < hx and abs(q[1] - y) < hy) for x, y, hx, hy in foot)
    order = sorted(range(len(first)), key=lambda i: (0 if float(first[i].get("바닥높이") or 0) > 0 else 1 if first[i]["누구"] in LEADS else 2, i))
    placed = []
    for i in order:
        p = first[i]; xy = [float(p["자리"][0]), float(p["자리"][1])]; cuts = set(p.get("컷") or [])
        if float(p.get("바닥높이") or 0) <= 0 and any(math.dist(o["자리"], xy) < STAND_GAP and not (set(o.get("컷") or []) & cuts) for o in placed):
            for n in (1.0, STAND_NUDGE):
                hit = None
                for dx, dy in ((n, 0), (-n, 0), (0, n), (0, -n), (n, n), (-n, n), (n, -n), (-n, -n)):
                    q = [round(xy[0] + dx, 3), round(xy[1] + dy, 3)]
                    inside = R.get("야외") or (STAND_EDGE <= q[0] <= RW - STAND_EDGE and STAND_EDGE <= q[1] <= RD - STAND_EDGE)
                    if inside and free(q) and all(math.dist(o["자리"], q) >= STAND_GAP for o in placed): hit = q; break
                if hit: p["자리"] = hit; p["비킴"] = xy; break
        placed.append(p)
    return first   # 원래 차례(인형 번호·색이 덩어리판·뼈대판과 같게)


def _anchor(S, who=None):
    sp = stood(S, who)   # 고침 2026-12-01(카메라 원인 ⑦): 중심 = 실제 세우는 인형 평균(식탁 대원경 신랑 잘림 0.0179 → 0)
    if not sp: R = S["방"]; return [R["가로"] / 2, R["세로"] / 2, 0.0], 1.5
    x = sum(p["자리"][0] for p in sp) / len(sp); y = sum(p["자리"][1] for p in sp) / len(sp)
    eye = 1.15 if all(p["자세"] == "앉기" for p in sp) else 1.5
    return [x, y, 0.0], eye


def camera_for(S, kind, az=180.0, who=None):
    """세트와 배우 자리에서 각도 종류별 카메라 하나. az = 카메라가 배우를 보는 방위(도, 180 = 남쪽에서 북쪽을 봄)."""
    R = S["방"]; out = bool(R.get("야외")); (ax, ay, _), eye = _anchor(S, who)
    if kind in ("중간", "가까이", "낮은앙각"):   # 사람 쪽 각도는 배우 얼굴이 보이게 — 기준 배우의 몸방향 쪽에 카메라
        sp = [x for x in S.get("배우자리") or [] if (who is None or x["누구"] in who) and x.get("몸방향") is not None]
        if sp and who and len(who) == 1: az = float(sp[0]["몸방향"])   # 두 사람 이상(마주 봄)은 옆에서 — 주어진 방위 그대로
    a = math.radians(az); bx, by = math.sin(a), math.cos(a)   # 배우 → 카메라 방향(수평). 방위 = 배우에서 본 카메라 쪽(배치 파일 「방위」와 같음: 180 = 남쪽에서 찍음)
    ov = ((S.get("각도값") or {}).get(kind)) or {}   # 세트 명세의 각도별 덮어쓰기(거리·높이·보는높이·화각·중심) — 배우 수·간격이 규칙 값과 안 맞을 때 그 세트만 고침
    if kind == "가까이" and not ov.get("중심"):
        # 고침 2026-12-01(카메라 원인 ③): 가까이(화면 폭 0.70m)는 두 사람 사이 빈 곳을 겨눠 둘 다 변에 걸렸다 → 기준 배우 한 명 자리를 겨눔(방위는 그대로)
        sp = stood(S, who); ref = next((p for p in sp if who and p["누구"] == who[0]), None) or next((p for p in sp if p["누구"] in LEADS), None) or (sp[0] if sp else None)
        if ref: ax, ay = float(ref["자리"][0]), float(ref["자리"][1]); eye = 1.15 if ref["자세"] == "앉기" else 1.5
    if ov.get("중심"): ax, ay = float(ov["중심"][0]), float(ov["중심"][1])
    def at(dist, h, look_h, vfov, roll=0.0):
        dist, h, look_h, vfov = (float(ov.get(k, v)) for k, v in (("거리", dist), ("높이", h), ("보는높이", look_h), ("화각", vfov)))
        return {"자리": [round(ax + bx * dist, 3), round(ay + by * dist, 3), round(h, 3)], "보는점": [round(ax, 3), round(ay, 3), round(look_h, 3)],
                "세로화각": vfov, "기울기": roll, "화면": [W0, H0]}
    if kind == "대원경":
        return at(26.0, 2.2, 4.0, 34.0) if out else at(max(R["세로"], R["가로"]) * 0.9, R["높이"] - 0.25, 1.0, 72.0)
    # 고침 2026-12-01(카메라 원인 ⑤): 야외 전경 고정 9.0m 는 키 1.6m 가 화면 0.22 → 합격선 0.35 를 못 넘음. 거리 = 키 ÷ (2·tan(화각/2)·0.40) ≈ 4.95m
    if kind == "전경": return at(KEY_H / (2 * math.tan(math.radians(44.0) / 2) * FULL_RATIO), 1.5, 1.6, 44.0) if out else at(min(ay, 3.0) + (0.05 if ay < 3 else 0), 1.45, eye * 0.8, 58.0)
    if kind == "중간": return at(2.4 if out else 1.45, eye, eye - 0.25, 36.0 if out else 44.0)
    if kind == "가까이": return at(1.05, eye, eye - 0.02, 28.0)
    if kind == "부감": return at(6.0, 7.5, 0.6, 46.0) if out else at(1.6, R["높이"] - 0.12, 0.5, 64.0)
    if kind == "낮은앙각": return at(2.2 if out else 1.3, 0.32, eye + 0.2, 52.0 if out else 60.0)
    raise ValueError(kind)


def _clear_furniture(S, c, margin=0.05, step=0.05):
    """고침 2026-12-01(덤2 「주인공 안 보임」을 걸림으로 바꾼 뒤 드러난 원인): 방 전경 카메라(1.93, 0.12, 1.45)가 벽 당김 뒤 천 옷장(높이 1.6) 속에 들어가
    세 사람 모두 「안 보임」이었다. 카메라가 가구 상자(바닥 자리 ± margin, 바닥~윗면) 속이면 보는 쪽 수평으로 step 씩 앞으로 뺌(최대 3m)."""
    boxes = []
    for g in ("붙박이", "살림"):
        for it in S.get(g) or []:
            if not it.get("자리") or not it.get("크기") or len(it["크기"]) < 3: continue
            sx, sy, sz = (float(v) for v in it["크기"][:3])
            if 45 < float(it.get("방향", 0) or 0) % 180 < 135: sx, sy = sy, sx
            if min(sx, sy) < 0.06: continue   # 걸레받이·문틀·달력 같은 얇은 것은 뺌
            z0 = float(it.get("바닥", 0) or 0); boxes.append((float(it["자리"][0]), float(it["자리"][1]), sx / 2 + margin, sy / 2 + margin, z0, z0 + sz, it.get("종류")))
    C = c["자리"]; L = c["보는점"]; d = [L[0] - C[0], L[1] - C[1]]; n = math.hypot(*d) or 1.0; d = [d[0] / n, d[1] / n]
    inside = lambda P: next((b[6] for b in boxes if abs(P[0] - b[0]) < b[2] and abs(P[1] - b[1]) < b[3] and b[4] - margin <= P[2] <= b[5] + margin), None)
    hit = inside(C); moved = 0.0
    while hit and moved < 3.0:
        C = [round(C[0] + d[0] * step, 3), round(C[1] + d[1] * step, 3), C[2]]; moved += step; last = hit; hit = inside(C)
    if moved: c["자리"] = C; c["가구비킴"] = {"가구": last, "앞으로_m": round(moved, 2)}
    return c


def _screen_y(C, L, vfov, P):
    """핀홀 카메라(자리 C·보는점 L·세로화각)에서 세계 점 P 의 화면 세로 비(0 = 위, 1 = 아래). 카메라 뒤면 None."""
    import numpy as np
    C, L, P = (np.asarray(v, float) for v in (C, L, P)); f = L - C; f /= np.linalg.norm(f)
    r = np.cross(f, [0.0, 0.0, 1.0]); r /= (np.linalg.norm(r) or 1.0); u = np.cross(r, f); v = P - C; zc = float(v @ f)
    if zc <= 1e-6: return None
    return 0.5 - float(v @ u) / (zc * math.tan(math.radians(vfov) / 2)) / 2


def _refit_full(S, c, who=None, foot=0.90, head=0.06, fov_max=80.0):
    """고침 2026-12-01(카메라 원인 ⑥): 실내 전경은 벽 안쪽으로 당긴 뒤 화각·보는 높이를 그대로 둬 발이 아래 변에 걸렸다(현관 -0.043, 거실·무대 「발 화면 밖」).
    가장 가까운 배우 발(발끝 0.1m 앞 포함)이 화면 0.90 에 오게 보는 높이를 다시 풀고, 머리가 0.06 위로 나가면 화각을 4도씩 넓힘(최대 80)."""
    import numpy as np
    sp = stood(S, who)
    if not sp: return c
    C = list(c["자리"]); L0 = list(c["보는점"]); dirv = np.array([L0[0] - C[0], L0[1] - C[1]]); dirv /= (np.linalg.norm(dirv) or 1.0)
    feet = [[p["자리"][0] - dirv[0] * 0.1, p["자리"][1] - dirv[1] * 0.1, float(p.get("바닥높이") or 0)] for p in sp]
    tops = [[p["자리"][0], p["자리"][1], float(p.get("바닥높이") or 0) + (1.25 if p["자세"] == "앉기" else KEY_H)] for p in sp]
    vf = float(c["세로화각"])
    while True:
        lo, hi = -1.0, 3.0   # 보는 높이를 내리면(lo 쪽) 발이 화면 위로 올라감 → 두 갈래 찾기
        for _ in range(40):
            mid = (lo + hi) / 2; ys = [_screen_y(C, [L0[0], L0[1], mid], vf, q) for q in feet]
            low = max((y for y in ys if y is not None), default=0.0)
            if low > foot: hi = mid
            else: lo = mid
        L = [L0[0], L0[1], round(lo, 3)]
        top = min((y for y in (_screen_y(C, L, vf, q) for q in tops) if y is not None), default=1.0)
        if top >= head or vf >= fov_max: break
        vf = min(vf + 4.0, fov_max)
    c["보는점"] = L; c["세로화각"] = vf; c["틀맞춤"] = {"발": foot, "머리최소": head, "까닭": "실내 전경 벽 당김 뒤 다시 풂"}
    return c


def shoot_order(S, kinds=ANGLES, who=None, t=None, az=180.0):
    t = t or (S.get("시간대") or ["낮"])[0]
    cams = []
    for k in kinds:
        c = camera_for(S, k, az, who); c["id"] = f"{S['장소']}_{k}"; c["각도"] = k
        if not S["방"].get("야외"):   # 실내 카메라는 벽 안쪽 0.12m 로 당김(대원경·전경은 벽 밖이면 scene3d·블렌더 모두 그 벽을 잘라 냄 — 안쪽이 기본)
            RW, RD = S["방"]["가로"], S["방"]["세로"]
            c["자리"][0] = min(max(c["자리"][0], 0.12), RW - 0.12); c["자리"][1] = min(max(c["자리"][1], 0.12), RD - 0.12)
            _clear_furniture(S, c)
            ov = (S.get("각도값") or {}).get(k) or {}
            if k == "전경" and not ({"보는높이", "화각"} & set(ov)): _refit_full(S, c, who)
        cams.append(c)
    light = dict((S.get("빛") or {}).get(t) or {}); light.setdefault("시간대", t)
    return {"세트": f"{S['화']}_{S['장소']}", "시간대": t, "빛": light, "배우": who, "카메라": cams,
            "설명": "한 세트에서 각도 6개 — 같은 가구·벽이 모든 각도에서 같은지(배경 일관성)와 각도 폭을 보는 시험."}


# ───────────────────────── scene3d 엔진(블렌더 없을 때·저장소 미리 보기) ─────────────────────────
LIFT = 14.0   # scene3d 로 실내 세트를 찍을 때 방을 이만큼 들어 올림 — scene3d 바깥 모드의 땅(z=0)이 창밖 아래층 땅이 되게(위층 집)


def _boxes(S, t=None, shapes=True):
    """세트 → scene3d 가구 상자 목록. 형태 있는 가구는 조각(set_shapes), 실내는 구멍 뚫린 벽·문짝·창틀 + 창밖 배경판까지(2026-12-01 세트 규칙 나·다)."""
    import set_shapes as SH
    out = []; tables = SH.tables_of(S)
    def add(it):
        it = {k: v for k, v in it.items() if k not in ("자산찾는말", "벽", "얹음") and not (k.startswith("_") and k not in ("_벽", "_창밖"))}
        ps = SH.parts_of(it, S, tables) if shapes else None
        out.extend(ps if ps else [it])
    for g in ("붙박이", "살림", "간판", "차량조각"):
        for it in S.get(g) or []: add(it)
    for it in S.get("소품") or []:
        if it.get("_배우") or it.get("_빼기"): continue
        add(it)
    for it in S.get("차량") or []:
        w, l, h = it["크기"]; a = float(it.get("방향", 0)); sz = [l, w] if a % 180 == 90 else [w, l]
        out.append({"종류": "세트차량", "자리": it["자리"], "크기": [sz[0], sz[1], 0.72], "바닥": 0.22, "색": it.get("색")})
        out.append({"종류": "세트차량지붕", "자리": it["자리"], "크기": [sz[0] * (0.52 if a % 180 == 90 else 0.9), sz[1] * (0.9 if a % 180 == 90 else 0.52), max(0.3, h - 0.95)], "바닥": 0.94, "색": it.get("색")})
    for it in S.get("나무") or []:
        h = float(it["크기"][2])
        out.append({"종류": "나무줄기", "자리": it["자리"], "크기": [0.3, 0.3, h * 0.6], "색": [110, 86, 62]})
        out.append({"종류": "나무잎", "자리": it["자리"], "크기": [h * 0.6, h * 0.6, h * 0.55], "바닥": h * 0.45, "색": [112, 150, 92]})
    if shapes and not S["방"].get("야외"):
        out += SH.shell(S) + SH.outside(S, t or (S.get("시간대") or ["낮"])[0])
    return out


def _cut_side(S, C):
    """카메라가 방 밖이면 그쪽 벽(과 천장) 조각을 뺄 벽 이름들 — scene3d·블렌더의 「벽 하나 잘라 냄」과 같음."""
    R = S["방"]
    if R.get("야외"): return set()
    RW, RD, RH = R["가로"], R["세로"], R["높이"]
    return {w for w, on in (("서", C[0] < 0.0), ("동", C[0] > RW), ("남", C[1] < 0.0), ("북", C[1] > RD), ("천장", C[2] > RH - 0.02)) if on}


def _stuck(b, R, tol=0.06):
    """물건이 붙어 있는 벽 이름들(벽 면에서 tol 안). 바닥판·창밖은 없음."""
    if b.get("_창밖") or b.get("종류") == "바닥판" or b.get("_벽"): return set()
    RW, RD = R["가로"], R["세로"]; x, y = b["자리"][:2]; sx, sy = (list(b.get("크기") or [0, 0]) + [0])[:2]
    if sx > RW * 0.8 or sy > RD * 0.8: return set()
    a = float(b.get("방향", 0) or 0) % 180
    if 45 < a < 135: sx, sy = sy, sx
    return {w for w, on in (("서", x - sx / 2 <= tol), ("동", x + sx / 2 >= RW - tol), ("남", y - sy / 2 <= tol), ("북", y + sy / 2 >= RD - tol)) if on and (sx < 0.08 or sy < 0.08 or w in ("동", "서", "남", "북"))}


def cut_of(c):
    """카메라 → 컷 id(「컷」 칸, 없으면 id 끝의 「_컷<id>」). 컷 카메라가 아니면(세트 6각도 등) None."""
    if c.get("컷"): return str(c["컷"])
    m = re.search(r"_컷([A-Za-z0-9]+)$", str(c.get("id") or ""))
    return m.group(1) if m else None


def cut_people(c, ppl, walkers, lift=0.0):
    """고침 2026-12-02(03-6 세 번째 인형 원인): 카메라 하나에 세울 인형 목록.
    예전엔 행인자리(조연·단역)를 컷과 상관없이 모든 카메라에 세워, k03f(부동산앞 전신) 화면 가운데 8.7m 뒤에 broker 덩어리 인형이 찍혔다.
    또 뼈대 인형은 배치 목록 번호로, 덩어리 인형은 이 목록 번호로 세어 번호가 어긋났다(뼈대 sin 1번이 덩어리 delivery 1번을 지우고 broker 3번은 남음).
    ① 카메라에 「배치인물」(배치_동작 그 컷의 인물)이 있으면 그 목록만, 그 차례대로(뼈대 번호 = 덩어리 번호).
    ② 컷 카메라인데 배치가 없으면 주연 + 그 컷이 「컷」 목록에 적힌 행인만. 「컷」 목록 없는 행인은 컷 카메라에 세우지 않음.
    ③ 컷 카메라가 아니면(세트 6각도 자리 표시) 예전대로 모두."""
    cast = c.get("배치인물")
    if cast:
        out = []
        for sp in cast:
            if not sp.get("자리"): continue
            p = {"누구": sp.get("누구"), "자리": [float(sp["자리"][0]), float(sp["자리"][1])], "자세": pose_kind(sp),
                 "몸방향": sp.get("몸방향") if sp.get("몸방향") is not None else 0}
            if sp.get("바닥높이") or lift: p["바닥높이"] = float(sp.get("바닥높이") or 0) + lift
            if sp.get("누구") == "통장": p.update({"종류": "상자", "키": 0.3, "색": [150, 205, 150]})
            out.append(p)
        return out
    cut = cut_of(c)
    if cut is None: return list(ppl) + [w for w, _ in walkers]
    return list(ppl) + [w for w, cuts in walkers if cut in cuts]


def scene3d_list(S, J, actors=True):
    """촬영 주문 → scene3d_bg 배치 목록(고정 카메라 · 살림·거리꾸밈 끔 — 세트가 이미 다 가짐).
    실내 세트는 scene3d 의 「방 평면」을 쓰지 않고 바깥 모드 + 벽 상자(창 = 진짜 구멍)로 찍는다. 방을 LIFT 만큼 들어 올려 z=0 땅이 창밖 아래층 땅이 됨."""
    who = J.get("배우표시")   # 없으면 배우 자리마다 사람별 첫 자리(카메라 기준점은 「배우」)
    indoor = not S["방"].get("야외"); lift = LIFT if indoor else 0.0
    ppl = []; walkers = []
    if actors:
        seen = set()
        for sp in stood(S, who):   # 고침 2026-12-01(덤1): _anchor 와 같은 목록 — 사람별 첫 자리 + 다른 컷끼리 겹친 두 사람 비킴
            seen.add(sp["누구"])
            p = {"누구": sp["누구"], "자리": sp["자리"], "자세": sp["자세"], "몸방향": sp.get("몸방향") if sp.get("몸방향") is not None else 0}
            if sp.get("바닥높이") or lift: p["바닥높이"] = float(sp.get("바닥높이") or 0) + lift
            if sp["누구"] == "통장": p.update({"종류": "상자", "키": 0.3, "색": [150, 205, 150]})
            ppl.append(p)
        for sp in S.get("행인자리") or []:   # 조연·단역 인형(scene3d KEY 색) — 자리 표시용, 걷는 사람은 출발점에 섬
            nm = sp.get("누구")
            if not nm or not re.match(r"^[a-z]+$", nm) or nm in seen: continue
            seen.add(nm); w = {"누구": nm, "자리": sp["자리"], "자세": "앉기" if sp.get("자세") == "앉기" else "서기", "몸방향": sp.get("방향", 0)}
            if sp.get("바닥높이") or lift: w["바닥높이"] = float(sp.get("바닥높이") or 0) + lift   # 인도 위에 선 조연은 인도 윗면에 발이 닿게(명세 「바닥높이」)
            walkers.append((w, set(sp.get("컷") or [])))
    base = _boxes(S, J.get("시간대"))
    if indoor:
        mat = S.get("재질") or {}; fcol = (mat.get("바닥") or {}).get("색값") or [200, 164, 108]
        R = S["방"]; base = [{"종류": "바닥판", "자리": [R["가로"] / 2, R["세로"] / 2], "크기": [R["가로"] + 0.2, R["세로"] + 0.2, 0.1], "바닥": -0.1, "색": list(fcol)}] + base
    shots = []
    for c in J["카메라"]:
        C = list(c["자리"]); L = list(c["보는점"]); off = _cut_side(S, C)
        shot_ppl = cut_people(c, ppl, walkers, lift) if actors else []
        furn = []
        for b in base:
            if b.get("_벽") in off or (off and _stuck(b, S["방"]) & off): continue   # 잘라 낸 벽에 붙은 달력·스위치·걸레받이도 같이 뺌
            b = {k: v for k, v in b.items() if not k.startswith("_")}
            if lift: b["바닥"] = round(float(b.get("바닥", 0.0)) + lift, 4)
            furn.append(b)
        room = dict(S["방"], 야외=True, 높이=S["방"]["높이"] + lift) if indoor else S["방"]
        shots.append({"id": c["id"], "화면": c.get("화면") or [W0, H0], "방": room, "문": [] if indoor else (S.get("문") or []), "창": [] if indoor else (S.get("창") or []),
                      "재질": S.get("재질"), "가구": furn, "인물": shot_ppl, "살림": False, "거리꾸밈": False, "_올림": lift,
                      "카메라": {"묶음": "고정", "크기": "전신", "각도": "눈높이", "보는대상": [p["누구"] for p in shot_ppl][:2] or None,
                               "고정": {"자리": [C[0], C[1], C[2] + lift], "보는점": [L[0], L[1], L[2] + lift], "세로화각": c["세로화각"], "기울기": c.get("기울기") or 0.0}}})
        if not shots[-1]["카메라"]["보는대상"]: shots[-1]["카메라"].pop("보는대상")
    return shots


def rig_from_env():
    v = os.environ.get("JJ_RIG")
    if not v or v in ("0", "끔"): return None
    return {"맵핑표": None if v == "1" else v, "배치": os.environ.get("JJ_RIG_ACT") or None, "자세모음": os.environ.get("JJ_RIG_POSES") or None}


def rig_plan(S, J, rig):
    """배우 자리 → 배우_뼈대.json 내용. 사람 목록은 scene3d_list 와 같은 규칙(덩어리 인형과 번호가 같음), 「배치」가 있으면 그 컷의 인물·자세(동작 기록 칸)를 씀."""
    sys.path.insert(0, HERE); import set_rig_core as RC
    mp, src = RC.load_map(rig.get("맵핑표"))
    act = _load(rig["배치"]) if rig.get("배치") else None
    pp = _load(rig["자세모음"]) if rig.get("자세모음") else None
    bd = os.environ.get("JJ_BVH_DIR") or os.path.join(ART, "자세", "동작_원본")
    pack = RC.rig_pack(scene3d_list(S, J), mp, act, rig.get("배치"), pp, bd); pack["맵핑표"] = src; pack["bvh폴더"] = bd
    for who, its in (rig.get("손소품덮기") or {}).items():   # 시험용: {"sae": [{"이름":"휴대폰","손":"오른"}]} — 배치 파일에 「손소품」이 없어도 그 사람에게 들려 봄
        for ang in pack["각도"].values():
            for p in ang["사람"]:
                if p.get("누구") == who and p.get("뼈대"): p["손소품"] = [dict(x) for x in its]
    for who, sp in (rig.get("자세덮기") or {}).items():   # 시험용: {"sae": {"동작":"앉았다일어나기","칸":60}} 처럼 사람 하나의 자세만 바꿈
        for ang in pack["각도"].values():
            for p in ang["사람"]:
                if p.get("누구") == who and p.get("뼈대"): p["자세"] = RC._resolve_pose(sp, mp, bd, ang["경고"], who)
    return pack


def shoot_scene3d(S, J, out_dir):
    import contextlib, io, shutil
    sys.path.insert(0, HERE); import scene3d_bg as B
    lst = os.path.join(out_dir, "_scene3d_배치.json"); _dump(lst, scene3d_list(S, J))
    with contextlib.redirect_stdout(io.StringIO()): B.run(lst, out_dir, home=False)
    for c in J["카메라"]:
        pre = os.path.join(out_dir, c["id"])
        for a, b in (("_배경색.png", "_색.png"), ("_배경깊이.png", "_깊이8.png")):
            if os.path.exists(pre + a): shutil.copyfile(pre + a, pre + b)
        sky_recolor(S, J, pre)
        _dump(pre + "_카메라.json", dict(c, 엔진="scene3d", 좌표="세트(올림 전)", 올림=LIFT if not S["방"].get("야외") else 0.0))
    return "scene3d"


def sky_recolor(S, J, pre):
    """맞은 것 없는 곳(깊이 0 = 하늘)을 시간대 하늘색으로 — 하늘은 붙이지 않고 세트의 「하늘」로 칠함."""
    import numpy as np
    from PIL import Image
    import set_shapes as SH
    if not (os.path.exists(pre + "_색.png") and os.path.exists(pre + "_깊이8.png")): return
    col = np.asarray(Image.open(pre + "_색.png").convert("RGB")).copy(); dep = np.asarray(Image.open(pre + "_깊이8.png").convert("L"))
    sky = dep == 0
    if sky.any():
        top = np.array(SH.sky_of(S, J.get("시간대")), float); bot = np.minimum(255, top * 1.25 + 18)
        ys = np.linspace(0, 1, col.shape[0])[:, None, None]; grad = (top * (1 - ys) + bot * ys).astype(np.uint8)
        col[sky] = np.broadcast_to(grad, col.shape)[sky]
        Image.fromarray(col).save(pre + "_색.png")


# ───────────────────────── 배우 부위 지도(2026-12-01 대표 결정: 배우 = 그림 한 장을 층으로 나눠 움직임) ─────────────────────────
# 세트는 각도마다 배경과 함께 「이 각도에서 배우 인형이 어디에 어떻게 서는지」를 낸다 — 인물 그림의 자세 안내와 층 나누기(layer_motion) 근거.
# 인형은 scene3d 단순 인형 그대로(블렌더 배우 없음). 카메라 식이 같아 블렌더 배경과 화소 단위로 겹친다.
PART_COL = {"머리카락": (40, 36, 60), "얼굴": (255, 214, 170), "눈": (20, 20, 20), "코": (230, 150, 120), "목": (240, 190, 150),
            "몸통": (60, 120, 220), "가슴표": (90, 150, 240), "오른팔": (230, 80, 70), "왼팔": (250, 160, 40), "손": (255, 240, 60),
            "다리": (60, 170, 90), "발": (120, 70, 40), "발끝": (150, 90, 50)}
HAND_R = 0.075   # 손 영역 = 팔 화소 중 손목 점에서 키 × 이 비율(화면 길이) 안


def _near_clip(cam, a, b):
    """scene3d.render 와 같은 덩어리 거름 — 캡슐이 카메라 뒤면 버리고, 앞면 가까이 걸치면 가까운 면에서 자름. 못 쓰면 None."""
    da, db = (a - cam.C) @ cam.f, (b - cam.C) @ cam.f
    if da < S3_NEAR and db < S3_NEAR: return None
    nr = S3_NEAR * 1.05
    if da < nr: a = a + (b - a) * (nr - da) / (db - da)
    if db < nr: b = b + (a - b) * (nr - db) / (da - db)
    return a, b


S3_NEAR = 0.04


def doll_pack(S, J):
    """각도마다 배우 인형 덩어리(구·캡슐·상자)를 세트 좌표(올림 전)로 뽑아 블렌더에 넘길 표를 만든다.
    scene3d 로 인형만 세우는 계산(수 밀리초)이고, 화면을 그리는 무거운 일은 블렌더가 한다. 카메라 앞에서 걸러지는 덩어리는 scene3d 와 같은 규칙으로 뺀다."""
    import contextlib, io
    import numpy as np
    sys.path.insert(0, HERE); import scene3d as S3
    out = {"부위번호": dict(S3.PID), "각도": {}}
    for sh in scene3d_list(S, J):
        prev = (S3.W, S3.H); S3.set_screen(S3.screen_of(sh))
        try:
            with contextlib.redirect_stdout(io.StringIO()): scene, cam, *_ = S3.build(sh)
            lift = float(sh.get("_올림") or 0.0); lz = [0.0, 0.0, lift]; ppl = []
            for pi, pr in enumerate(scene["인물"]):
                shapes = []
                for kd, a, b, r, part in pr.all_shapes():
                    if kd == "sph":
                        u, v, z = cam.proj(a)
                        if not np.isfinite(u) or z < r * 0.6: continue
                        a2 = a - lz; shapes.append([0] + [round(float(x), 5) for x in a2] + [0.0, 0.0, 0.0, round(float(r), 5), S3.PID[part]])
                    else:
                        ab = _near_clip(cam, np.asarray(a, float), np.asarray(b, float))
                        if ab is None: continue
                        a2, b2 = ab[0] - lz, ab[1] - lz
                        shapes.append([1] + [round(float(x), 5) for x in a2] + [round(float(x), 5) for x in b2] + [round(float(r), 5), S3.PID[part]])
                boxes = []
                for (bc, bex, bey, bez, hs) in getattr(pr, "boxes", []):
                    boxes.append([round(float(x), 5) for x in list(np.asarray(bc) - lz) + list(bex) + list(bey) + list(bez) + list(hs)])
                ppl.append({"번호": pi, "누구": pr.id, "모양": shapes, "상자": boxes})
            out["각도"][sh["id"]] = {"사람": ppl, "올림": lift}
        finally: S3.set_screen(prev)
    return out


def _blender_ids(out_dir, cid, n_people):
    """블렌더가 찍은 부위 번호 그림 두 장(A 세트와 함께 · B 인형만) → scene3d.render 의 ID 배열과 같은 꼴(1000 + 사람×20 + 부위, 없으면 -1).
    색 코드(R=사람+1, G=부위+1) 밖의 화소는 세어 둠. 파일이 없으면 None."""
    import numpy as np
    from PIL import Image
    pa, pb = os.path.join(out_dir, cid + "_배우A.png"), os.path.join(out_dir, cid + "_배우B.png")
    if not (os.path.exists(pa) and os.path.exists(pb)): return None
    def dec(p):
        im = np.asarray(Image.open(p).convert("RGB")); R = im[..., 0].astype(np.int32); G = im[..., 1].astype(np.int32)
        ok = (R >= 1) & (R <= n_people) & (G >= 1) & (G <= 20) & (im[..., 2] == 0)
        return np.where(ok, 1000 + (R - 1) * 20 + (G - 1), -1).astype(np.int32), int(((R > 0) | (G > 0)).sum() - ok.sum())
    A, bad_a = dec(pa); B, bad_b = dec(pb)
    return A, B, bad_a + bad_b


def part_maps(S, J, out_dir, engine="자동"):
    """각도마다 <id>_부위.png(부위 구분색, 가려진 곳은 비움) · <id>_가림.png(가구·벽에 가려진 인형 자리) · <id>_부위.json.
    블렌더가 찍은 배우 부위 그림(<id>_배우A/B.png)이 있으면 그것으로(빠름), 없거나 engine=="scene3d" 면 scene3d 로 직접 계산."""
    import contextlib, io
    import numpy as np
    from PIL import Image
    sys.path.insert(0, HERE); import scene3d as S3, scene3d_bg as B
    names = {j: nm for nm, j in S3.PID.items()}; rec = {}; PART_LOG.clear()
    for sh in scene3d_list(S, J):
        prev = (S3.W, S3.H); S3.set_screen(S3.screen_of(sh))
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                scene, cam, *_ = S3.build(sh)
                got = _blender_ids(out_dir, sh["id"], len(scene["인물"])) if engine != "scene3d" else None
                if got:
                    ID, ID0, bad = got; PART_LOG[sh["id"]] = {"엔진": "블렌더", "색밖화소": bad}
                else:
                    ID = S3.render(scene, cam, scene["인물"])[4]                       # 세트 가구·벽 포함(보이는 부위)
                    ID0 = S3.render(dict(scene, 가구=[]), cam, scene["인물"])[4]       # 가구 없이(가림 판정)
                    PART_LOG[sh["id"]] = {"엔진": "scene3d"}
            H, W = ID.shape; img = np.full((H, W, 3), 0, np.uint8); hid = np.zeros((H, W), bool)
            joints = S3.screen_joints(cam, scene["인물"]); feet = B.feet_points(scene, cam, edges=True); people = {}   # 발끝·뒤꿈치·상자 귀까지(중간점검 바닥차 — 카메라 원인 ②)
            for pi, pr in enumerate(scene["인물"]):
                lo = 1000 + pi * 20; mine = (ID >= lo) & (ID < lo + 20); mine0 = (ID0 >= lo) & (ID0 < lo + 20)
                hid |= mine0 & ~mine
                pts = (joints.get(pr.id) or {}).get("점") or {}
                hscale = None
                if "1" in pts and ("10" in pts or "13" in pts):
                    a = pts["1"]; b = pts.get("10") or pts.get("13"); hscale = math.dist(a, b) * 1.25
                parts = {}
                for j, nm in names.items():
                    m = ID == lo + j; m0 = ID0 == lo + j
                    if not m0.any(): continue
                    col = np.array(PART_COL.get(nm, (128, 128, 128)), np.uint8)
                    if nm in ("오른팔", "왼팔") and hscale:
                        wk = "4" if nm == "오른팔" else "7"
                        if wk in pts:
                            yy, xx = np.mgrid[0:H, 0:W]; near = (xx - pts[wk][0]) ** 2 + (yy - pts[wk][1]) ** 2 <= (HAND_R * hscale) ** 2
                            hm, hm0 = m & near, m0 & near; img[hm] = PART_COL["손"]; m = m & ~near; m0 = m0 & ~near
                            if hm0.any():
                                ys, xs = np.nonzero(hm0)
                                parts["오른손" if nm == "오른팔" else "왼손"] = {"보임": int(hm.sum()), "전체": int(hm0.sum()), "가림비율": round(1 - hm.sum() / hm0.sum(), 3),
                                                                           "상자": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]}
                    img[m] = col
                    if not m0.any(): continue
                    ys, xs = np.nonzero(m0)
                    parts[nm] = {"보임": int(m.sum()), "전체": int(m0.sum()), "가림비율": round(1 - m.sum() / max(1, m0.sum()), 3),
                                 "상자": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]}
                f = feet.get(pr.id) or {}
                people[pr.id] = {"부위": parts, "관절": pts, "앉음": bool(getattr(pr, "sitting", False)),
                                 "발닿는점": {k: [round(v[0], 1), round(v[1], 1)] for k, v in f.items() if not k.startswith("_") and np.isfinite(v[0])},
                                 "전체가림비율": round(1 - mine.sum() / max(1, mine0.sum()), 3),
                                 "화면밖": not bool(mine0.any())}   # 1.0 이 「가구에 가림」인지 「화면 밖(가려질 화소조차 없음)」인지 가름
            pre = os.path.join(out_dir, sh["id"])
            Image.fromarray(img).save(pre + "_부위.png"); Image.fromarray(np.where(hid, 255, 0).astype(np.uint8)).save(pre + "_가림.png")
            d = {"id": sh["id"], "화면": [W, H], "부위색": {k: list(v) for k, v in PART_COL.items()}, "배우": people,
                 "설명": "부위.png 는 보이는 부위만(가구·벽·다른 사람에 가린 곳은 검정), 가림.png 는 가구·벽에 가려진 인형 자리(흰색). 손 = 팔 중 손목 둘레."}
            _dump(pre + "_부위.json", d); rec[sh["id"]] = {k: float(v["전체가림비율"]) for k, v in people.items()}
        finally: S3.set_screen(prev)
    return rec


PART_LOG = {}


# ───────────────────────── 인형 수 ↔ 콘티 인물 수(2026-12-02, 03-6 세 번째 인형) ─────────────────────────
FAR_RATIO = 1 / 6   # 먼 인물: 화면 키가 화면 높이의 1/6 미만(art/인물/점경_명단.json 「쓰는법」 — 합격선 결함.먼인물.키비 가 있으면 그것)
SAME = {"rang": "sin", "새신랑": "sin", "새댁": "sae", "tongjang": "통장", "eomma": "엄마"}   # 배치(sin)·주문(rang) 이름을 한 이름으로


def same_who(x): return SAME.get(str(x), str(x))


def doll_names(pre):
    """뼈대 컷 원지도 접두(<폴더>/<컷id>) → {사람 번호 + 1(배우A·B 의 R 값): 누구}.
    배우_모양.json(덩어리 번호) 위에 <컷id>_배우뼈대.json(뼈대 번호)를 덮음 — 블렌더가 실제로 세운 것과 같은 규칙(번호가 같으면 뼈대가 덩어리를 대신함).
    부위.json 이름은 옛 판에서 번호가 어긋나 있어(뼈대·덩어리 목록이 달랐음) 쓰지 않음."""
    d, cid = os.path.dirname(pre), os.path.basename(pre); out = {}
    ang = (((_load(os.path.join(d, "배우_모양.json"), {}) or {}).get("각도") or {}).get(cid) or {})
    for p in ang.get("사람") or []: out[int(p["번호"]) + 1] = p.get("누구")
    for i, m in enumerate((_load(pre + "_배우뼈대.json", {}) or {}).get("사람") or []):   # 번호가 없는 옛 잰값은 차례가 번호(rig_pack 과 같음)
        out[int(m.get("번호", i)) + 1] = m.get("누구")
    return out


def cast_census(pre, cast, must_see=(), far=None, min_px=30):
    """찍힌 뼈대 인형 ↔ 콘티 인물. cast = 그 컷 콘티(배치) 인물 이름 목록 · must_see = 카메라 「보는대상」(꼭 보여야 할 사람).
    배우B(인형만, 안 가린 모습)로 사람마다 화면 키를 재고, 배우A(세트와 함께 — 보이는 부위)로 보이는 화소를 잼.
    돌려줌 {콘티, 인형:[{번호, 누구, 콘티, 보임화소, 키비, 상자}], 더(콘티 밖 보이는 인형), 빠짐(보는대상인데 안 보임), 먼(콘티 인물 중 키비 < far), 일치}."""
    import numpy as np
    from PIL import Image
    far = FAR_RATIO if far is None else float(far)
    pa, pb = pre + "_배우A.png", pre + "_배우B.png"
    if not os.path.exists(pa): return {"못잼": "배우A 없음", "일치": None}
    A = np.asarray(Image.open(pa).convert("RGB"))[..., 0].astype(int)
    Bm = np.asarray(Image.open(pb).convert("RGB"))[..., 0].astype(int) if os.path.exists(pb) else A
    H = A.shape[0]; names = doll_names(pre); cs = [same_who(x) for x in cast or []]; rows = []
    for v in sorted(set(np.unique(Bm[Bm >= 1]).tolist()) | set(np.unique(A[A >= 1]).tolist())):
        seen = int((A == v).sum()); ys, xs = np.nonzero(Bm == v)
        if not len(ys): ys, xs = np.nonzero(A == v)
        known = bool(names.get(v)); who = same_who(names.get(v) or f"p{v - 1}")
        rows.append({"번호": v - 1, "누구": who, "콘티": (who in cs) if known else None, "보임화소": seen, "키비": round(float(ys.max() - ys.min() + 1) / H, 4),
                     "상자": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]})
    vis = [r for r in rows if r["보임화소"] >= min_px]
    more = [r["누구"] for r in vis if r["콘티"] is False]   # 이름을 모르는 인형(콘티 None)은 더 나온 것으로 세지 않음 — 「모름」에 적음
    miss = [same_who(x) for x in must_see or [] if same_who(x) not in {r["누구"] for r in vis}]
    farr = [r["누구"] for r in vis if r["콘티"] and r["키비"] < far]
    return {"콘티": cs, "콘티수": len(cs), "인형": rows, "보인인형수": len(vis), "더": more, "빠짐": miss, "먼": farr, "먼문턱": round(far, 4),
            "모름": [r["누구"] for r in vis if r["콘티"] is None],
            "일치": not more and not miss and len([r for r in vis if r["콘티"]]) <= len(cs)}


# ───────────────────────── 블렌더 엔진 ─────────────────────────
def blender_exe():
    for c in (os.environ.get("JJ_BLENDER"), os.path.join(ART, "blender", "blender.exe"), r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe"):
        if c and os.path.exists(c): return c
    return None


def shoot_blender(set_path, job_path, out_dir, ledger=None):
    bl = blender_exe()
    if not bl: return None
    cmd = [bl, "-b", "--factory-startup", "--disable-autoexec", "-P", os.path.join(HERE, "set_blender.py"), "--", set_path, job_path, out_dir] + ([ledger] if ledger else [])
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, errors="ignore", timeout=3600, creationflags=NOWIN)
    with open(os.path.join(out_dir, "블렌더_출력.txt"), "w", encoding="utf-8") as f: f.write((r.stdout or "")[-20000:] + "\n" + (r.stderr or "")[-8000:])
    BL_LAST.clear(); BL_LAST["끝코드"] = r.returncode
    if r.returncode == 0: return "블렌더"
    # 고침 2026-12-01(뼈대 원인 ①, 시험 3): 끝 코드 ≠ 0 이면 None → 이미 찍힌 8컷도 후처리·조종 세트가 안 돌아 0/21. 기록에 찍은 컷이 있으면 그 컷은 블렌더 결과로 씀
    lg = _load(os.path.join(out_dir, "블렌더_기록.json"), {}) or {}
    if lg.get("찍은것"): BL_LAST["일부"] = True; return "블렌더"
    return None


BL_LAST = {}   # 마지막 블렌더 실행의 끝 코드 · 일부만 찍힘 여부(shoot 기록용)


# ───────────────────────── 후처리(윤곽·깊이·셀 선) ─────────────────────────
LINE_COL = (74, 52, 40)   # 진한 밤색 윤곽(셀 배경 선)

def edges_from(idimg, depth=None, jump=0.10, thick=2):
    """식별 그림(색이 다르면 다른 물체) + 깊이 급변 → 검은 바탕 흰 선(scene3d 배경윤곽과 같은 꼴)."""
    import numpy as np
    a = np.asarray(idimg).astype(np.int32); key = (a[..., 0] << 16) | (a[..., 1] << 8) | a[..., 2]
    e = np.zeros(key.shape, bool); e[:, 1:] |= key[:, 1:] != key[:, :-1]; e[1:, :] |= key[1:, :] != key[:-1, :]
    if depth is not None:
        d = np.asarray(depth).astype(np.float64); d = d / (d.max() or 1.0)
        rel = lambda x, y: np.abs(x - y) / np.maximum(np.maximum(x, y), 0.02)   # 바닥 0.02: 아주 먼 곳·하늘 근처의 한두 단계 차이가 선이 되지 않게
        e[:, 1:] |= rel(d[:, 1:], d[:, :-1]) > jump; e[1:, :] |= rel(d[1:, :], d[:-1, :]) > jump
    for _ in range(max(0, thick - 1)):
        e2 = e.copy(); e2[:, 1:] |= e[:, :-1]; e2[1:, :] |= e[:-1, :]; e = e2
    return np.where(e, 255, 0).astype(np.uint8)


def depth8(raw16, outdoor=False):
    """블렌더 깊이(0.5/거리, 16비트) → scene3d 와 같은 8비트(가까울수록 밝게, 하늘 0, 바깥은 제곱근)."""
    import numpy as np
    v = np.asarray(raw16).astype(np.float64); v = v / 65535.0 if v.max() > 255 else v / 255.0
    ok = v > 1e-4
    if not ok.any(): return np.zeros(v.shape, np.uint8)
    lo, hi = np.percentile(v[ok], 1), v.max()
    d = 20 + 235 * np.clip((v - lo) / (hi - lo + 1e-9), 0, 1) ** (0.5 if outdoor else 1.0)
    return np.where(ok, d, 0).astype(np.uint8)


def cel_lines(color, edge):
    import numpy as np
    c = np.asarray(color.convert("RGB")).astype(np.float32); m = (np.asarray(edge) > 0)[..., None]
    return (c * (1 - m) + np.array(LINE_COL, np.float32) * m).astype(np.uint8)


def rig_controls(cid, out_dir, jump=0.10, thick=2):
    """뼈대 인형을 찍은 컷의 그림 조종 세트(2026-12-01 3D 감독): 같은 카메라에서 한 번에 나온 뼈 색 모음(<id>_배우뼈.png) · 인형 깊이(<id>_배우깊이.png → 8비트 _배우깊이8.png) ·
    윤곽(<id>_배우윤곽.png = 부위 색 경계 + 깊이 급변, 검은 바탕 흰 선)을 묶어 <id>_배우제어.json 에 적음. 이름은 A(_배우A)·B(_배우B)·C(_배우뼈) 규칙 그대로 뒤에 붙임. 없으면 None."""
    import numpy as np
    from PIL import Image
    pre = os.path.join(out_dir, cid); need = [pre + sfx for sfx in ("_배우B.png", "_배우뼈.png", "_배우깊이.png")]
    if not all(os.path.exists(f) for f in need): return None
    raw = np.asarray(Image.open(pre + "_배우깊이.png")); dep = depth8(raw)
    Image.fromarray(np.stack([dep] * 3, -1)).save(pre + "_배우깊이8.png")
    edge = edges_from(Image.open(pre + "_배우B.png").convert("RGB"), raw, jump, thick); Image.fromarray(edge).save(pre + "_배우윤곽.png")
    man = {"컷": cid, "카메라": cid + "_카메라.json", "그림": {"부위(B)": cid + "_배우B.png", "세트와함께(A)": cid + "_배우A.png", "뼈색(C)": cid + "_배우뼈.png", "깊이": cid + "_배우깊이8.png", "깊이원본16": cid + "_배우깊이.png", "윤곽": cid + "_배우윤곽.png"},
           "세트그림": {"깊이": cid + "_깊이8.png", "윤곽": cid + "_윤곽.png", "셀": cid + "_셀.png"}, "잰값": cid + "_배우뼈대.json", "선화소비율": round(float((edge > 0).mean()), 4), "인형화소비율": round(float((dep > 0).mean()), 4)}
    _dump(pre + "_배우제어.json", man); return man


def post(J, out_dir, engine, outdoor):
    import numpy as np
    from PIL import Image
    rec = []
    for c in J["카메라"]:
        pre = os.path.join(out_dir, c["id"])
        if not os.path.exists(pre + "_색.png"): rec.append({"id": c["id"], "없음": True}); continue
        col = Image.open(pre + "_색.png").convert("RGB")
        if engine == "블렌더":
            raw = Image.open(pre + "_깊이.png"); dep = depth8(np.asarray(raw), outdoor)
            Image.fromarray(np.stack([dep] * 3, -1)).save(pre + "_깊이8.png")
            edge = edges_from(Image.open(pre + "_식별.png").convert("RGB"), np.asarray(raw))
        else:
            edge = np.asarray(Image.open(pre + "_배경윤곽.png").convert("L"))
        Image.fromarray(edge).save(pre + "_윤곽.png")
        Image.fromarray(cel_lines(col, edge)).save(pre + "_셀.png")
        ratio = round(float((edge > 0).mean()), 4)
        r = {"id": c["id"], "각도": c.get("각도"), "엔진": engine, "선비율": ratio}
        if ratio > 0.35: r["경고"] = "선 화소 35% 넘음 — 식별·깊이 패스 이상(소음) 의심, 셀 그림 쓰지 말 것"
        if engine == "블렌더" and os.path.getsize(pre + "_식별.png") == os.path.getsize(pre + "_색.png") and open(pre + "_식별.png", "rb").read() == open(pre + "_색.png", "rb").read(): r["경고"] = "식별 그림이 색 그림과 같음 — 식별 패스 미적용"
        try:
            rc = rig_controls(c["id"], out_dir)
            if rc: r["배우제어"] = {"선화소비율": rc["선화소비율"], "인형화소비율": rc["인형화소비율"]}
        except Exception as e: r["배우제어오류"] = str(e)[:120]
        rec.append(r)
    return rec


def contact(J, out_dir, name="모음.png", key="_셀.png"):
    from PIL import Image, ImageDraw
    ims = [(c, os.path.join(out_dir, c["id"] + key)) for c in J["카메라"]]
    ims = [(c, p) for c, p in ims if os.path.exists(p)]
    if not ims: return None
    tw, th = 576, 432; cols = 3; rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 30)), (250, 250, 248)); d = ImageDraw.Draw(sheet)
    for i, (c, p) in enumerate(ims):
        x, y = (i % cols) * tw, (i // cols) * (th + 30)
        sheet.paste(Image.open(p).convert("RGB").resize((tw, th)), (x, y + 30))
        try:
            from PIL import ImageFont
            f = ImageFont.truetype(next(p for p in (os.path.join(ROOT, "art", "글꼴", "IBMPlexSansKR-Regular.ttf"), os.path.join(CODE_FONT, "IBMPlexSansKR-Regular.ttf"), r"C:\Windows\Fonts\malgun.ttf") if os.path.exists(p)), 20)
        except Exception: f = None
        d.text((x + 8, y + 4), f"{c.get('각도')}  화각 {c['세로화각']}°  높이 {c['자리'][2]}m", fill=(28, 31, 27), font=f)
    p = os.path.join(out_dir, name); sheet.save(p); return p


def shoot(set_path, job_path, out_dir, engine="자동", ledger=None, rig=None):
    """rig(2026-12-01 3D 감독): None 이면 환경 JJ_RIG(1 또는 맵핑표 경로)를 봄. 켜면 덩어리 인형 대신 뼈대 인형(set_rig.py)을 블렌더가 세움.
    사전 {"맵핑표": 경로|None, "배치": 배치_동작 json 경로|None, "자세모음": 경로|None}."""
    S = _load(set_path); J = _load(job_path); os.makedirs(out_dir, exist_ok=True)
    used = None; t0 = time.time()
    for f in os.listdir(out_dir):   # 지난번 배우 패스 그림이 남아 이번 것으로 잘못 읽히지 않게
        if f.endswith(("_배우A.png", "_배우B.png", "_배우뼈.png", "_배우뼈대.json", "_배우깊이.png", "_배우깊이8.png", "_배우윤곽.png", "_배우제어.json", "_합격판정.json")) or f in ("배우_모양.json", "배우_뼈대.json", "블렌더_기록.json", "합격판정.json"):
            try: os.remove(os.path.join(out_dir, f))
            except OSError: pass
    if engine in ("자동", "블렌더") and blender_exe():
        try: _dump(os.path.join(out_dir, "배우_모양.json"), doll_pack(S, J))
        except Exception as e: print("배우 모양 못 만듦(부위 지도는 scene3d 로):", e)
        rig = rig if rig is not None else rig_from_env()
        if rig:
            try: _dump(os.path.join(out_dir, "배우_뼈대.json"), rig_plan(S, J, rig))
            except Exception as e: print("뼈대 계획 못 만듦(덩어리 인형으로):", e)
        used = shoot_blender(set_path, job_path, out_dir, ledger)
    if used is None and engine == "scene3d": used = shoot_scene3d(S, J, out_dir)   # 대표 지시(2026-12-01): 모든 작업은 블렌더. 자동은 블렌더만 — 파이썬 엔진은 명시할 때만
    rec = {"엔진": used or "없음", "블렌더": blender_exe() or "설치 필요(D:\\art_train\\blender\\blender.exe 없음)", "초": round(time.time() - t0, 1)}
    skip = set()
    if used == "블렌더":
        lg = _load(os.path.join(out_dir, "블렌더_기록.json"), {}) or {}; rec["블렌더끝코드"] = BL_LAST.get("끝코드")
        skip = {x["컷"] for x in lg.get("건너뛴것") or []}
        if skip or BL_LAST.get("일부"): rec["건너뛴컷"] = lg.get("건너뛴것") or []; rec["찍은컷수"] = len(lg.get("찍은것") or [])
    if used:
        Jd = dict(J, 카메라=[c for c in J["카메라"] if c["id"] not in skip])   # 건너뛴 컷은 지난 실행 그림이 남아 있어도 후처리하지 않음
        rec["장"] = post(Jd, out_dir, used, bool(S["방"].get("야외"))); rec["모음"] = contact(Jd, out_dir)
        t1 = time.time(); rec["배우가림"] = part_maps(S, Jd, out_dir); rec["배우가림초"] = round(time.time() - t1, 1); rec["부위엔진"] = dict(PART_LOG)
        if any(v.get("엔진") != "블렌더" for v in PART_LOG.values()): rec["경고"] = "배우 부위 지도가 블렌더 아닌 엔진으로 계산됨 — 블렌더 배우 패스 점검 필요"
        rec["부위모음"] = contact(J, out_dir, "부위모음.png", "_부위.png")
    _dump(os.path.join(out_dir, "찍기_기록.json"), rec); return rec


# ───────────────────────── 칠만 얹기 주문(나 ②) ─────────────────────────
STYLE = ("scenery, no humans, retro artstyle, 1990s (style), cel animation, hand-painted poster color background art, thick dark brown outlines, "
         "flat color, one tone shadow with hard edge, pastel colors, pale color, muted color, low saturation")
NEG = ("lowres, text, letters, watermark, signature, people, person, human, character, photo, photorealistic, 3d render, realistic, lens flare, bloom, "
       "gradient, soft shading, sketch, blurry, worst quality, low quality, extra furniture, changed layout")

def place_words(ep, place):
    """저장소 배경 주문에서 이 장소 지시어 하나(재질·살림 문장) — 장소 문장을 새로 짓지 않고 이어받음."""
    for o in (_load(os.path.join(BG_ORDER, f"{ep}_배경.json"), {}) or {}).get("주문") or []:
        if f"-{place}-" in o.get("id", ""): return o.get("지시어_추가") or ""
    return ""


def paint_order(J, shot_dir_rel, rn, strengths=(0.35, 0.5), seed=52001, words=""):
    """찍은 3D 셀 그림을 밑그림으로, 형태는 3D 가 정하고 그림 모델은 붓 자국·물감 결만 얹게(세기 낮음).
    같은 세트 각도들은 같은 씨앗 — 각도가 바뀌어도 칠 결이 같은 쪽으로."""
    out = []
    for c in J["카메라"]:
        base = f"{shot_dir_rel}/{c['id']}"
        for s in strengths:
            out.append({"id": f"{rn}-{c['id']}-칠{int(round(s * 100)):02d}", "종류": "배경", "단계": "완성", "씨앗": seed, "배경": "꽉 채움", "인물": [],
                        "장면": f"{c['id']} 세트 촬영 칠 얹기(세기 {s})", "공통": STYLE, "빼는말_통째": NEG, "학습파일": [], "크기": c.get("화면") or [W0, H0],
                        "지시어_추가": (words + " Keep every object exactly where it is in the base image; only repaint it as hand-painted poster color with brush texture.").strip(),
                        "색밑그림": {"그림": base + "_셀.png", "세기": s}, "깊이": {"그림": base + "_깊이8.png", "세기": 0.7, "끝": 0.8},
                        "윤곽": {"그림": base + "_윤곽.png", "세기": 0.5, "끝": 0.6}, "먼저": False, "쓰는곳": "세트 방식 시험(나 ②)", "걸음": 걸음표.세트배경,
                        "_판정": "같은 세트 다른 각도끼리 가구·벽·창 자리가 바뀌지 않는지 — 세기 0.35 와 0.5 비교, 0.9(지금 본편)는 비교용으로 따로"})
    return {"회차": rn, "설명": "세트 방식 시험 — 3D 세트에서 찍은 셀 그림에 칠만 얹기(형태는 3D). 각도 6 × 세기 2.", "주문": out}


# ───────────────────────── 점검 ─────────────────────────
def check():
    led = os.path.join(ART, "자산창고", "자산창고_대장.json"); L = _load(led, {}) or {}
    got = {r.get("id") for r in L.get("자산") or []}
    rec = {"블렌더": blender_exe() or "설치 필요", "자산대장": led if os.path.exists(led) else "없음",
           "세트용 CC0 묶음 받음": sorted(got & set(ASSET_PACKS)), "세트용 CC0 묶음 안 받음": sorted(set(ASSET_PACKS) - got)}
    print(json.dumps(rec, ensure_ascii=False, indent=1)); return rec


# ───────────────────────── 자체 검사 ─────────────────────────
def self_test():
    import tempfile
    import numpy as np
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m, flush=True); ok = ok and bool(c)
    S = spec("s01L", "식탁", solve=False)
    must(S["방"]["가로"] == 5.0 and S["요약"]["배우자리"] >= 3 and any(x["종류"] == "식탁의자" for x in S["붙박이"]), "식탁 명세: 방·배우 자리·의자")
    must(all(it.get("소품") for it in S["소품"]) and not any(it.get("소품") for it in S["붙박이"]), "소품(움직이는 것)은 붙박이와 갈림")
    o = spec("s01L", "부동산앞", solve=False)
    must((len(o["차량"]) == 3 or len(o["차량조각"]) >= 8) and len(o["간판"]) >= 3 and o["나무"] and o["행인자리"], "부동산앞 명세: 차 3·간판·가로수·행인 자리")
    J = shoot_order(S)
    must([c["각도"] for c in J["카메라"]] == ANGLES and all(0.1 <= c["자리"][0] <= 4.9 for c in J["카메라"]), "실내 각도 6개, 카메라는 방 안")
    lo = next(c for c in J["카메라"] if c["각도"] == "낮은앙각"); hi = next(c for c in J["카메라"] if c["각도"] == "부감")
    must(lo["자리"][2] < lo["보는점"][2] and hi["자리"][2] > hi["보는점"][2] + 1.0, "낮은 앙각은 올려보고 부감은 내려봄")
    Jo = shoot_order(o)
    far = next(c for c in Jo["카메라"] if c["각도"] == "대원경")
    must(math.dist(far["자리"][:2], far["보는점"][:2]) > 20, "바깥 대원경은 20m 넘게 물러남")
    # 윤곽: 식별색 경계 + 깊이 급변
    idm = np.zeros((40, 60, 3), np.uint8); idm[:, 30:] = (10, 200, 30)
    dep = np.full((40, 60), 1000.0); dep[20:, :] = 3000.0
    e = edges_from(idm, dep, thick=1)
    must(e[5, 30] == 255 and e[5, 10] == 0 and e[20, 10] == 255, "윤곽: 물체 경계·깊이 급변에 선, 같은 면은 선 없음")
    d8 = depth8(np.where(np.arange(60)[None, :] < 50, 20000, 0).repeat(40, 0).astype(np.uint16))
    must(d8[0, 0] > 0 and d8[0, 55] == 0, "깊이: 맞은 것 있음 > 0, 하늘 0")
    po = paint_order(J, "세트/시험/식탁", "시험칠")
    must(len(po["주문"]) == 12 and len({x["씨앗"] for x in po["주문"]}) == 1 and po["주문"][0]["색밑그림"]["세기"] == 0.35, "칠 주문: 6각도×세기2, 같은 씨앗")
    # scene3d 엔진으로 실제 찍기(두 각도, 작게) — 고정 카메라가 그대로 쓰였는지
    d = tempfile.mkdtemp(prefix="세트_")
    Js = dict(J, 카메라=[dict(c, 화면=[384, 288]) for c in J["카메라"][:2]])
    sp = os.path.join(d, "세트.json"); jp = os.path.join(d, "촬영.json"); _dump(sp, S); _dump(jp, Js)
    r = shoot(sp, jp, os.path.join(d, "찍음"), engine="scene3d")
    cj = _load(os.path.join(d, "찍음", Js["카메라"][0]["id"] + "_배경카메라.json"), {})
    must(r["엔진"] == "scene3d" and len(r.get("장") or []) == 2 and all(not x.get("없음") for x in r["장"]), "scene3d 로 두 각도 찍힘")
    must(cj and math.dist(cj["자리"], [a + b for a, b in zip(Js["카메라"][0]["자리"], [0, 0, LIFT])]) < 1e-3 and abs(cj["세로화각"] - Js["카메라"][0]["세로화각"]) < 1e-3, "고정 카메라 그대로(다시 풀지 않음)")
    pj = _load(os.path.join(d, "찍음", Js["카메라"][0]["id"] + "_부위.json"), {})
    must(pj and pj.get("배우") and all(v["부위"] for v in pj["배우"].values()) and os.path.exists(os.path.join(d, "찍음", Js["카메라"][0]["id"] + "_가림.png")),
         "배우 부위 지도·가림 그림이 각도마다 나옴")
    # 2026-12-01 카메라 원인 고침(③⑤⑥⑦·덤1·가구 속 카메라) — 가짜 세트로
    T = {"화": "시험", "장소": "무대", "방": {"가로": 3.0, "세로": 3.0, "높이": 2.6}, "붙박이": [{"종류": "받침대", "자리": [2.0, 1.6], "크기": [0.5, 0.4, 0.5]}], "살림": [],
         "배우자리": [{"누구": "sae", "자리": [1.5, 1.5], "자세": "서기", "몸방향": 180, "컷": ["a"]}, {"누구": "sin", "자리": [1.5, 1.5], "자세": "서기", "몸방향": 180, "컷": ["b"]},
                    {"누구": "통장", "자리": [1.85, 1.55], "자세": "서기", "몸방향": 270, "바닥높이": 0.5, "컷": ["c"]}, {"누구": "sae", "자리": [0.5, 0.5], "자세": "서기", "컷": ["d"]}]}
    st = stood(T); pos = {p["누구"]: p["자리"] for p in st}
    must(len(st) == 3 and pos["통장"] == [1.85, 1.55] and all(math.dist(pos[a_], pos[b_]) >= STAND_GAP for a_, b_ in (("sae", "sin"), ("sae", "통장"), ("sin", "통장"))),
         f"다른 컷끼리 겹친 배우는 비킴(받침 위 통장은 그대로): {pos}")
    ax_ = _anchor(T)[0]; must(abs(ax_[0] - sum(p[0] for p in pos.values()) / 3) < 1e-9, "중심 = 실제 세우는 인형 평균(사람마다 첫 자리)")
    ca = camera_for(T, "가까이"); must(ca["보는점"][:2] == [float(pos["sae"][0]), float(pos["sae"][1])], "가까이는 기준 배우(sae) 한 명을 겨눔")
    Ot = dict(T, 방={"가로": 30.0, "세로": 30.0, "높이": 10.0, "야외": True}, 붙박이=[], 배우자리=[{"누구": "sae", "자리": [10, 10], "자세": "서기", "몸방향": 180, "컷": ["a"]}])
    fo = camera_for(Ot, "전경"); dd = math.dist(fo["자리"][:2], fo["보는점"][:2]); must(4.8 < dd < 5.1, f"야외 전경 거리 {dd:.2f}m(키 1.6m 가 화면 0.40)")
    It = dict(T, 붙박이=[], 살림=[{"종류": "천 옷장", "자리": [1.5, 0.28], "크기": [0.9, 0.45, 1.6]}], 배우자리=[{"누구": "sae", "자리": [1.5, 2.0], "자세": "서기", "몸방향": 180, "컷": ["a"]}])
    fj = shoot_order(It, kinds=["전경"])["카메라"][0]
    fy = _screen_y(fj["자리"], fj["보는점"], fj["세로화각"], [1.5, 1.9, 0.0])
    must(fj.get("가구비킴") and fj["자리"][1] > 0.505 and abs(fy - 0.90) < 0.01, f"실내 전경: 옷장 속 카메라는 앞으로 뺌({fj.get('가구비킴')}), 발끝이 화면 {fy:.3f}(0.90 목표)")
    print("세트 자체 검사:", "통과" if ok else "실패"); return ok


def main(a):
    if not a or a[0] in ("--자체검사", "자체검사"): return 0 if self_test() else 1
    cmd = a[0]
    if cmd == "명세":
        ep = _arg(a, "--화", "s01L"); rows = []
        for pl in PLACES:
            S = spec(ep, pl); p = os.path.join(SET_DIR, f"{ep}_{pl}.json"); _dump(p, S); rows.append((pl, S["요약"])); print("씀", p, json.dumps(S["요약"], ensure_ascii=False))
        return 0
    if cmd == "촬영":
        S = _load(a[1]); who = _arg(a, "--배우"); kinds = (_arg(a, "--각도") or ",".join(ANGLES)).split(",")
        J = shoot_order(S, kinds, who.split(",") if who else None, _arg(a, "--시간"), float(_arg(a, "--방위", 180)))
        if _arg(a, "--표시"): J["배우표시"] = _arg(a, "--표시").split(",")
        _dump(a[2], J); print("씀", a[2]); return 0
    if cmd == "찍기":
        rig = None
        if "--뼈대인형" in a:   # 뼈대 인형(set_rig.py): 「--뼈대인형 [맵핑표.json]」 「--배치 배치_동작\\s01L_식탁.json」 「--자세모음 자세.json」
            nx = a[a.index("--뼈대인형") + 1] if a.index("--뼈대인형") + 1 < len(a) else ""
            rig = {"맵핑표": nx if nx and not nx.startswith("--") else None, "배치": _arg(a, "--배치"), "자세모음": _arg(a, "--자세모음")}
        r = shoot(a[1], a[2], a[3], _arg(a, "--엔진", "자동"), _arg(a, "--자산대장"), rig); print(json.dumps(r, ensure_ascii=False)); return 0 if r["엔진"] != "없음" else 1
    if cmd == "칠주문":
        st = tuple(float(x) for x in (_arg(a, "--세기") or "0.35,0.5").split(","))
        J = _load(a[1]); S = _load(_arg(a, "--세트")) if _arg(a, "--세트") else None
        words = place_words(S["화"], S["장소"]) if S else ""
        _dump(a[4], paint_order(J, a[2], a[3], st, words=words)); print("씀", a[4]); return 0
    if cmd == "점검": check(); return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
