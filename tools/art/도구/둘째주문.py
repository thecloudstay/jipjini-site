# -*- coding: utf-8 -*-
r"""둘째 줄 요청 만들기(저장소에서, 그래픽 카드 없이) — 기술 감독.

  python 둘째주문.py 만들기 <날짜표> <요청 폴더> [<각도 배치 폴더=art/배치_각도>]
만드는 것
  ① 각도 시험 배치: art/배치_시점/s01L_<장소>.json 의 첫 장(인물·방·가구 그대로)에 카메라 묶음만 6개로 바꾼 6장 → <각도 배치 폴더>/s01L_<장소>.json
  ② 요청(이름 앞 Q<우선>_ 로 차례): 검사일괄 전체 · 1화 64컷 붙임(최신판·검수판) · 각도 시험 6장소 · 설정표 채점(그려진 것만 — 「있어야」 조건)
     · 상비 그림 채점(다 그려진 뒤) · 깊이·윤곽·얼굴·확대(1화 본편 3판) · 모델받기 · 하늘 견본 묶음(야외 2장소 × 시간대 4 × 날씨 2)
"""
import copy, glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
A = lambda *p: os.path.join(ROOT, "art", *p)

THING = ("통장",)   # 사람이 아닌 인물(qwen_edit.EP_THING 과 같음)
INDOOR = ["조감", "높은부감", "낮은앙각", "천장구석", "어깨너머", "기울인구도"]
OUTDOOR = ["조감", "높은부감", "낮은앙각", "대원경", "긴화각압축", "넓은화각과장"]
SIZE = {"조감": "전신", "높은부감": "전신", "낮은앙각": "무릎", "천장구석": "원경", "어깨너머": "가슴", "기울인구도": "무릎",
        "대원경": "원경", "긴화각압축": "전신", "넓은화각과장": "전신"}
PRI = {"3": "s01L본편3_화그림_평가용", "3시점": "s01L본편3_시점_화그림_평가용", "1시점": "s01L본편1_시점_화그림_평가용",
       "1": "s01L본편1_화그림_평가용", "0": "s01L본편_화그림_평가용"}
LATEST = ["s01L본편4_시점_화그림_평가용", "s01L본편4_화그림_평가용", PRI["3시점"], PRI["3"], PRI["1시점"], PRI["1"], PRI["0"]]


def front(shot):
    """인물들 몸방향의 원형 평균 — 카메라를 얼굴 쪽에 둠(방 각도 시험 1차에서 뒤통수만 보인 일)."""
    import math
    ds = [float(x.get("몸방향", 0)) for x in shot.get("인물") or [] if x.get("누구") not in THING]
    if not ds: return (shot.get("카메라") or {}).get("방위", 180)
    sx = sum(math.sin(math.radians(d)) for d in ds); cx = sum(math.cos(math.radians(d)) for d in ds)
    return round(math.degrees(math.atan2(sx, cx)) % 360) if abs(sx) + abs(cx) > 1e-6 else ds[0]


def angle_sets(dst):
    os.makedirs(dst, exist_ok=True); made = []
    for p in sorted(glob.glob(A("배치_시점", "s01L_*.json"))):
        B = json.load(open(p, encoding="utf-8")); place = os.path.basename(p)[5:-5]
        out_door = bool((B.get("공통", {}).get("방") or {}).get("야외"))
        base = B["장"][0]; shots = []
        for i, k in enumerate(OUTDOOR if out_door else INDOOR):
            s = copy.deepcopy(base); s["id"] = f"각{i + 1}_{k}"
            s["설명"] = f"[각도 시험 {k}] {place} — {base['id']} 의 인물·자리 그대로, 카메라만 바꿈"
            cam = {a: b for a, b in (s.get("카메라") or {}).items() if a not in ("묶음", "묶음값", "각도", "기울기", "폭")}
            # 보는 대상은 인물 전부로(원본 장이 물건을 보는 끼워 넣기 컷이어도 각도 시험은 사람 기준 — 식탁 k08e 에서 걸린 일)
            if k not in ("어깨너머", "조감"): cam["방위"] = front(s)
            cam.update({"묶음": k, "크기": SIZE[k], "보는대상": [x["누구"] for x in s.get("인물") or [] if x.get("누구") not in THING]}); s["카메라"] = cam; shots.append(s)
        J = {"설명": f"각도 시험(둘째 줄, 처리 장치) — {place} 6시점. 원본 art/배치_시점/s01L_{place}.json 첫 장", "공통": B["공통"], "장": shots}
        f = os.path.join(dst, f"s01L_{place}.json"); json.dump(J, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        made.append((place, f, out_door))
    return made


def requests(tag, out, angle_files):
    os.makedirs(out, exist_ok=True); R = []
    def add(pri, name, j): R.append((f"Q{pri}_{len(R) + 1:02d}_{name}.json", j))
    add(0, "모델받기", {"작업": "모델받기"})
    add(1, "검사일괄_전체", {"작업": "검사일괄", "폴더": "전체", "단계": "완성", "한도분": 55})
    rv = json.load(open(A("점검", "검수_s01L_컷별.json"), encoding="utf-8"))
    cuts = list(rv["컷"].keys())
    by = {c: f"결과/{PRI.get(str(v.get('판')), PRI['3'])}/완성" for c, v in rv["컷"].items()}
    add(1, "붙임_1화64컷", {"작업": "붙임그림", "출력": f"결과/붙임/둘째{tag}_s01L_64컷.png", "컷": cuts, "칸수": 8,
                          "판들": [{"이름": "최신판", "폴더": [f"결과/{f}/완성" for f in LATEST]},
                                 {"이름": "검수판", "컷별": by, "폴더": [f"결과/{f}/완성" for f in LATEST]}]})
    for place, f, od in angle_files:
        add(2, f"각도_{place}", {"작업": "입체배치", "배치": f"배치_각도/{os.path.basename(f)}", "출력": f"입체/각도{tag}/{place}", **({"야외": True} if od else {})})
    add(2, "붙임_각도", {"작업": "차례", "차례": [{"작업": "붙임그림", "출력": f"결과/붙임/둘째{tag}_각도_{p}.png", "폴더": f"입체/각도{tag}/{p}", "칸수": 6, "고름": "*_배치.png"}
                                             for p, _, _ in angle_files], "있어야": f"입체/각도{tag}/*/각6_*_배치.png", "최소장수": len(angle_files)})
    for f in sorted(glob.glob(A("주문", "설정_*.json"))):
        rn = os.path.basename(f)[:-5]
        add(3, f"채점_{rn}", {"작업": "채점", "회차": rn, "단계": "완성", "있어야": f"결과/{rn}/완성/*.png", "최소장수": 1})
    for f in sorted(glob.glob(A("주문", "상비1201_*.json"))):
        rn = os.path.basename(f)[:-5]; n = len(json.load(open(f, encoding="utf-8")))
        add(4, f"채점_{rn}", {"작업": "채점", "회차": rn, "단계": "완성", "있어야": f"결과/{rn}/완성/*.png", "최소장수": n})
    src = f"결과/{PRI['3']}/완성"
    add(5, "얼굴_1화3판", {"작업": "얼굴", "입력": src, "있어야": src + "/*.png"})
    add(5, "깊이_1화3판", {"작업": "깊이", "입력": src, "출력": f"결과/{PRI['3']}/깊이", "있어야": src + "/*.png"})
    add(5, "윤곽_1화3판", {"작업": "윤곽", "입력": src, "출력": f"결과/{PRI['3']}/윤곽", "있어야": src + "/*.png"})
    add(6, "확대_1화3판", {"작업": "확대", "입력": src, "출력": f"결과/{PRI['3']}/확대2", "배": 2, "있어야": src + "/*.png", "한도분": 360})
    sky = []
    for place, az in (("부동산앞", 200), ("아파트앞", 160)):
        for t in ("아침", "낮", "해질녘", "밤"):
            for w in ("맑음", "구름조금"):
                sky.append({"작업": "하늘", "시간대": t, "날씨": w, "방위": az, "화각": 60, "올려보기": 8, "크기": "1152x864", "씨앗": 7,
                            "출력": f"하늘/둘째{tag}/{place}_{t}_{w}.png"})
    add(6, "하늘_야외2곳", {"작업": "차례", "차례": sky})
    for i in (2, 3):   # 결과 폴더가 많아 한 요청(55분)에 다 못 보면 이어 봄 — 다 봤으면 수 초 만에 끝남
        add(7, f"검사일괄_이어{i}", {"작업": "검사일괄", "폴더": "전체", "단계": "완성", "한도분": 55})
    for n, j in R: json.dump(j, open(os.path.join(out, n), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return R


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 3 or a[0] != "만들기": print(__doc__); sys.exit(2)
    af = angle_sets(a[3] if len(a) > 3 else A("배치_각도"))
    R = requests(a[1], a[2], af)
    print(f"각도 배치 {len(af)}곳 · 요청 {len(R)}개 → {a[2]}"); [print("  ", n) for n, _ in R]
