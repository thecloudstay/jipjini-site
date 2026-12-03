# -*- coding: utf-8 -*-
r"""자산대장 — 재사용 뱅크 목록(대장)과 검색 도구 (재사용구조설계 2026-12-03, 감독 지시 20:36·20:38·20:44·20:45).

콘티 일꾼은 컷을 짜기 전에 이 대장을 먼저 검색해, 컷마다 「재사용 / 자세만 재사용 / 새로」를 적는다.
그림은 열지 않는다(숫자·경로만). 3060 을 쓰지 않는다.

  python 자산대장.py 채우기1화            ← 1화 3D 지도(배치_동작·세트 컷카메라·인형 뼈대·규격 측정)로 뱅크 후보를 채움
  python 자산대장.py 검색 인물=sae 자세=서기 방향=정면 카메라=C1 머리=200 보임=2.5 [표정=놀람_약] [옷=기본]
  python 자산대장.py 목록 [종류=완성그림]
  python 자산대장.py 규격적합                ← 1화 컷의 크기·카메라 규격 적합률(가안·나안)
  python 자산대장.py 자체검사

규격(규격서 「인물 크기·카메라 규격」 절과 같은 값 — 여기 상수가 원본):
  크기 단계(화면 1152x864, 머리 화소=정수리~턱): F1 먼전신 100 · F2 무릎위 200 · F3 허리위 320 · F4 얼굴 460
  나안(대표 20:45 확정): 「비율 지킨 통째 줄이기」만 허용, 한계 배율 0.5(줄이기한계.json 실측). 늘이기·잘라 맞추기·가로세로 따로 금지.
    원판(뱅크 그림을 그려 두는 크기) 셋 — 원판 하나가 머리 화소 [0.5×원판, 원판] 을 맡음:
      L 온몸 원판 머리 200(키 900 → 세로 캔버스 1152 높이에 그림), 맡는 머리 100~200 = F1·F2
      M 허리 원판 머리 330, 맡는 165~330 = F2(앞 가림 층이 허리 아래를 가릴 때)·F3
      S 얼굴 원판 머리 520, 맡는 260~520 = F3·F4
  카메라 규격(인형 키 1.58~1.70m 기준): C1 눈높이 1.45±0.12m 숙임 -3~10° · C2 앉은 눈높이 1.05±0.12m -8~10°
    · C3 부감 2.1±0.2m 30~42° · C4 앙각 0.5±0.2m -22~-8°. 완성 그림은 같은 카메라 규격 안에서만 다시 쓴다(원근이 다름).
  방향 8: 정면 · 오른앞 · 오른옆 · 오른뒤 · 뒤 · 왼뒤 · 왼옆 · 왼앞 (인물이 화면의 어느 쪽을 보는지 — 카메라에서 본 몸 방향)
    좌우 뒤집기: 뒤집기 가능 인물이면 오른↔왼 짝도 같은 그림으로 침(뒤집기금지 목록은 아래 상수).

대장 형식(자산대장.json): {"판": 1, "갱신": "...", "항목": [항목...]}
  항목 = {"id": "sae_서기_정면_C1_L_1화k03b", "종류": "완성그림|인형자세|배경|소품|입눈|이펙트|소리|동작",
         "인물": "sae", "자세": "서기", "자세원본": {"동작": "걷기", "동작기록": "16_15", "칸": 204} 또는 "서기",
         "방향": "정면", "크기": "F3", "원판": "M", "머리화소": 320, "보임": 2.4, "카메라": "C1", "표정": "보통",
         "옷": "기본", "장소": "식탁", "카메라자리": "식탁_1", "시간대": "밤", "만든화": 1, "만든컷": "k08b",
         "파일": {"완성": "", "흰바탕": "", "인형자세": "...배우뼈대.json", "깊이": "...배우깊이.png"},
         "상태": "후보|그릴것|통과", "뒤집기": true, "쓴곳": ["s02L:k03b"], "비고": ""}
"""
import json, math, os, sys, time, glob

ROOT = os.environ.get("JJ_ART", r"D:\art_train")
DEF_PATH = os.path.join(ROOT, "기록", "SDK작업", "재사용구조설계", "자산대장.json")
MEASURE = os.path.join(ROOT, "기록", "SDK작업", "재사용구조설계", "규격_1화측정.json")

# ── 규격 ─────────────────────────────────────────────
SIZES = [("F1", "먼전신", 120, (4.2, 99)), ("F2", "무릎위", 200, (2.9, 4.2)),
         ("F3", "허리위", 320, (1.9, 2.9)), ("F4", "얼굴", 460, (0.0, 1.9))]
SIZE_TOL_GA = 0.12           # 가안: 크기 바꾸지 않음 → 규격 ±12% 안만 같은 그림
SHRINK_MIN = 0.5             # 나안: 통째 줄이기 한계(줄이기한계.json, 선 굵기 같은 크기 그림의 0.85배 이상)
FRAME_H = 864
# 원판: 온몸(L)은 몸 전체가 그려져 있어 0.5~1.0 어디로 줄여도 화면 아래 끝을 자유롭게 둠(무릎·허리에서 화면 밖으로).
# 허리(M)·얼굴(S)은 아래가 캔버스 끝에서 잘려 있음 → 줄인 뒤에도 잘린 끝이 화면 아래 끝 밖에 있어야 함:
#   줄인 배율 ≥ 화면높이/캔버스높이(1296 이면 0.667). 그보다 더 줄이려면 앞 가림 층(식탁·소파 등받이·문틀)이 잘린 끝을 가려야 함(최저 0.5).
MASTERS = {"L": {"이름": "온몸 원판", "머리": 240, "보임최대": 99, "캔버스": [864, 1152], "자유최저": 0.5},
           "M": {"이름": "허리 원판", "머리": 400, "보임최대": 3.24, "캔버스": [1152, 1296], "자유최저": round(FRAME_H / 1296, 3)},
           "S": {"이름": "얼굴 원판", "머리": 540, "보임최대": 2.4, "캔버스": [1152, 1296], "자유최저": round(FRAME_H / 1296, 3)}}
CAMS = [("C1", "눈높이", 1.45, 0.12, (-3, 10)), ("C2", "앉은눈높이", 1.05, 0.12, (-8, 10)),
        ("C3", "부감", 2.1, 0.2, (30, 42)), ("C4", "앙각", 0.5, 0.2, (-22, -8))]
# C5 주머니 높이(통장 꼭지 전용): 새신랑 후드 주머니 높이 0.95m·숙임 -10~0° — 통장 컷은 늘 이 자리(러닝 개그 「주머니 통장」)
CAM_C5 = ("C5", "주머니높이", 0.95, 0.1, (-10, 0))
DIRS = ["정면", "오른앞", "오른옆", "오른뒤", "뒤", "왼뒤", "왼옆", "왼앞"]
FLIP = {"오른앞": "왼앞", "오른옆": "왼옆", "오른뒤": "왼뒤", "왼앞": "오른앞", "왼옆": "오른옆", "왼뒤": "오른뒤"}
# 뒤집으면 안 되는 것: 글자·숫자·한쪽 손에 쥔 물건이 보이는 그림, 글자 있는 소품
NO_FLIP_PEOPLE = set()       # 주연 셋(새댁 일자 앞머리·새신랑 둥근 안경·엄마 가운데 올림머리)은 좌우 대칭 — 비대칭 표지가 생기면 여기에 넣는다
NO_FLIP_PROPS = {"통장", "계약서", "견적서", "간판", "부동산 간판", "노트북 화면", "휴대전화 화면", "공책 글씨", "달력", "시계",
                 "줄자", "도장", "명함", "게시판", "노선 표지판", "카페 글 틀", "인쇄물", "봉투 글씨", "형광펜 글씨"}
NO_FLIP_POSES = {"필기하기", "마우스", "악수", "줄자들기"}   # 오른손잡이가 드러나는 자세(가까운 컷에서만 금지)
# 얼굴 원판(S)에서는 손·팔이 안 보이는 자세끼리 같은 그림을 씀(90년대 얼굴 뱅크: 몸 자세와 상관없이 정면·3/4 얼굴 한 장 + 입눈)
FACE_FAMILY = {"서기", "서기_놀람", "서기_피곤", "서기_행복", "앉기", "끄덕이기", "걷기", "필기하기", "고개숙이기", "허리손", "두손모으기"}
EXPR_STRONG = {"놀람_강", "울음", "울음_강", "화남_강", "웃음_강", "당황_강", "충격"}   # 입눈 뱅크로 못 바꾸는 표정 → 완성 그림 새로


def size_of(vis):
    for code, nm, px, (lo, hi) in SIZES:
        if lo <= vis < hi:
            return code
    return "F4"


def size_px(code):
    return {c: px for c, _, px, _ in SIZES}[code]


def masters_for(head, vis, occl=False):
    """나안: 이 머리 화소·보이는 길이를 줄이기만으로 맡을 수 있는 원판들(배율이 큰 순 = 덜 줄인 것 먼저).
    occl = 앞 가림 층이 아래를 가리는 컷(식탁 뒤·소파 뒤·문틀)."""
    out = []
    for k, m in MASTERS.items():
        r = head / m["머리"]
        lo = SHRINK_MIN if occl else m["자유최저"]
        if lo <= r <= 1.0 and vis <= m["보임최대"] + 1e-9:
            out.append((k, round(r, 3)))
    return sorted(out, key=lambda x: -x[1])


def cam_of(h, tilt):
    if h is None:
        return "규격밖"
    for code, nm, z, tol, (lo, hi) in CAMS:
        if abs(h - z) <= tol and lo <= tilt <= hi:
            return code
    return "규격밖"


def dir8(person_xy, yaw_deg, cam_xy):
    """몸방향(북 0·동 90, 앞 = (sin d, cos d)) 과 카메라 자리로 8방향."""
    fx, fy = math.sin(math.radians(yaw_deg)), math.cos(math.radians(yaw_deg))
    vx, vy = cam_xy[0] - person_xy[0], cam_xy[1] - person_xy[1]
    n = math.hypot(vx, vy) or 1.0; vx, vy = vx / n, vy / n
    ang = math.degrees(math.atan2(vx * fy - vy * fx, vx * fx + vy * fy))   # +: 화면 오른쪽을 봄
    a = abs(ang)
    if a < 22.5: return "정면"
    side = "오른" if ang > 0 else "왼"
    if a < 67.5: return side + "앞"
    if a < 112.5: return side + "옆"
    if a < 157.5: return side + "뒤"
    return "뒤"


def dir_close(a, b, flip_ok=True):
    if a == b: return True
    return flip_ok and FLIP.get(a) == b


# ── 대장 읽고 쓰기 ─────────────────────────────────────
def load(path=DEF_PATH):
    if not os.path.exists(path):
        return {"판": 1, "갱신": "", "항목": []}
    return json.load(open(path, encoding="utf-8"))


def save(book, path=DEF_PATH):
    book["갱신"] = time.strftime("%Y-%m-%d %H:%M:%S")
    tmp = path + ".tmp"
    json.dump(book, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def pose_key(p):
    """자세원본 → 비교 열쇠. 동작 기록이면 「동작:기록:칸」(칸은 6칸 단위로 묶음), 아니면 이름."""
    if isinstance(p, dict):
        return f"{p.get('동작')}:{p.get('동작기록')}:{int(p.get('칸', 0)) // 6}"
    return str(p)


# ── 검색·판정 ──────────────────────────────────────────
def search(book, q, plan="나안", used=None, prev_ids=()):
    """q = {인물, 자세, 방향, 카메라, 머리, 보임, 표정?, 옷?, 장소?, 카메라자리?, 새로필수?}
    돌려줌: {"판정": "재사용|자세만 재사용|새로", "항목": id 또는 None, "배율": r, "까닭": [...], "후보": [...]}
    used = {항목id: 이 화에서 쓴 횟수} — 한 화 3번 한도·연달아 금지(prev_ids = 바로 앞 컷이 쓴 항목들)."""
    used = used or {}
    why = []
    if q.get("새로필수"):
        why.append(f"새로 그림 필수({q['새로필수']})")
    pose_hits = [e for e in book["항목"] if e["종류"] in ("완성그림", "인형자세") and e.get("자세") == q.get("자세")]
    full = []
    face_q = float(q.get("보임", 9)) <= 2.0 and q.get("자세") in FACE_FAMILY
    for e in book["항목"]:
        if e["종류"] != "완성그림" or e.get("인물") != q.get("인물"):
            continue
        if e.get("자세") != q.get("자세") and not (face_q and e.get("원판") == "S" and e.get("자세") in FACE_FAMILY):
            continue
        if e.get("옷", "기본") != q.get("옷", "기본"):
            continue
        flip_ok = e.get("뒤집기", True) and e.get("인물") not in NO_FLIP_PEOPLE and not (
            q.get("자세") in NO_FLIP_POSES and q.get("크기", "F1") in ("F3", "F4"))
        if not dir_close(e.get("방향"), q.get("방향"), flip_ok):
            continue
        if e.get("카메라") != q.get("카메라") or q.get("카메라") == "규격밖":
            continue
        if q.get("표정") in EXPR_STRONG and e.get("표정") != q.get("표정"):
            continue
        head, vis = float(q.get("머리", 0)), float(q.get("보임", 0))
        if plan == "나안":
            r = head / float(e["머리화소"])
            lo = SHRINK_MIN if q.get("가림") else MASTERS.get(e.get("원판") or "", {}).get("자유최저", 1.0)
            if not (lo <= r <= 1.0 and vis <= float(e.get("보임", 99)) + 0.3):
                continue
        else:
            r = head / float(e["머리화소"])
            if abs(r - 1.0) > SIZE_TOL_GA:
                continue
        if used.get(e["id"], 0) >= 3:
            why.append(f"{e['id']} 한 화 3번 다 씀"); continue
        if e["id"] in prev_ids:
            why.append(f"{e['id']} 바로 앞 컷이 씀(연달아 금지)"); continue
        full.append((e, round(r, 3), e.get("방향") != q.get("방향")))
    full.sort(key=lambda x: (x[2], -x[1]))
    if full and not q.get("새로필수"):
        e, r, flipped = full[0]
        return {"판정": "재사용", "항목": e["id"], "배율": r, "뒤집기": flipped, "까닭": why,
                "후보": [x[0]["id"] for x in full[:5]]}
    if pose_hits:
        return {"판정": "자세만 재사용", "항목": pose_hits[0]["id"], "배율": None, "까닭": why or ["같은 자세 인형 있음, 완성 그림 조건 안 맞음"],
                "후보": [x["id"] for x in pose_hits[:5]]}
    return {"판정": "새로", "항목": None, "배율": None, "까닭": why or ["같은 자세 없음"], "후보": []}


def search_bg(book, place, campos, plan="나안"):
    hits = [e for e in book["항목"] if e["종류"] == "배경" and e.get("장소") == place and e.get("카메라자리") == campos]
    return hits[0]["id"] if hits else None


# ── 1화로 채우기 ───────────────────────────────────────
PLACE_DIR = {"거실": ["거실_아침"], "방": ["방_밤"], "부동산앞": ["부동산앞_낮"], "식탁": ["식탁_밤"],
             "아파트앞": ["아파트앞_오후", "아파트앞_새벽"], "현관": ["현관_오후"], "무대": []}


def _campos_groups(cams):
    """같은 카메라 자리 묶기: 자리 0.35m 안 · 보는 방향 12° 안 · 화각 6° 안이면 같은 자리."""
    groups = []
    for cid, c in cams.items():
        p, t = c["자리"], c["보는점"]
        yaw = math.degrees(math.atan2(t[0] - p[0], t[1] - p[1]))
        hit = None
        for g in groups:
            q = g["대표"]
            if math.dist(p, q["자리"]) <= 0.35 and abs((yaw - g["yaw"] + 180) % 360 - 180) <= 12 and abs(c.get("세로화각", 40) - q.get("세로화각", 40)) <= 6:
                hit = g; break
        if hit: hit["컷"].append(cid)
        else: groups.append({"대표": c, "yaw": yaw, "컷": [cid]})
    return groups


def fill_ep1(path=DEF_PATH):
    meas = json.load(open(MEASURE, encoding="utf-8"))["컷"]
    items, seen_pose = [], {}
    bg_stat = {"컷": 0, "자리": 0}
    for sp in sorted(glob.glob(os.path.join(ROOT, "세트", "s01L_*.json"))):
        st = json.load(open(sp, encoding="utf-8")); place = st.get("장소")
        cams = st.get("컷카메라", {})
        acts = {}
        ap = os.path.join(ROOT, "배치_동작", os.path.basename(sp))
        if os.path.exists(ap):
            for a in json.load(open(ap, encoding="utf-8")).get("장", []):
                acts[a["id"]] = a
        # 배경: 장소 × 카메라 자리
        for gi, g in enumerate(_campos_groups(cams), 1):
            bg_stat["컷"] += len(g["컷"]); bg_stat["자리"] += 1
            items.append({"id": f"배경_{place}_{gi}", "종류": "배경", "장소": place, "카메라자리": f"{place}_{gi}",
                          "컷": g["컷"], "시간대": st.get("시간대"), "만든화": 1, "상태": "후보", "비고": "시간대는 색 보정으로 바꿔 씀",
                          "카메라": {"자리": g["대표"]["자리"], "보는점": g["대표"]["보는점"], "세로화각": g["대표"].get("세로화각")}})
        for cid, cam in cams.items():
            mc = meas.get(cid) or {}
            mpeople = {p["누구"]: p for p in mc.get("인물", [])}
            a = acts.get(cid) or {}
            for pp in a.get("인물", []):
                who = pp["누구"]
                if who not in mpeople:
                    continue           # 화면 밖·통장 등은 규격 측정 밖
                m = mpeople[who]
                d = dir8(pp["자리"], float(pp.get("몸방향", 0)), cam["자리"])
                pose = pp.get("자세", "서기"); pname = pose.get("동작") if isinstance(pose, dict) else pose
                camc = cam_of(m.get("카메라높이_m"), m.get("카메라숙임", 0))
                vis = float(m.get("보이는머리수", 4.5)); head = float(m["머리화소"])
                ms = masters_for(head, vis)
                pk = (who, pose_key(pose))
                place_dir = (PLACE_DIR.get(place) or [place])[0]
                base = os.path.join(ROOT, "입체", "뼈대시험", place_dir, "전체", f"{place}_컷{cid}")
                e = {"id": f"{who}_{pname}_{d}_{camc}_{cid}", "종류": "완성그림", "인물": who, "자세": pname, "자세원본": pose,
                     "방향": d, "크기": size_of(vis), "원판": (ms[0][0] if ms else None), "원판배율": (ms[0][1] if ms else None),
                     "머리화소": (MASTERS[ms[0][0]]["머리"] if ms else head), "컷머리화소": head,
                     "보임": (MASTERS[ms[0][0]]["보임최대"] if ms else vis), "컷보임": vis, "카메라": camc, "표정": "보통", "옷": "기본", "장소": place,
                     "시간대": st.get("시간대"), "만든화": 1, "만든컷": cid,
                     "파일": {"완성": "", "흰바탕": "", "인형자세": base + "_배우뼈대.json", "깊이": base + "_배우깊이.png"},
                     "상태": "그릴것(1화 본 제작)", "뒤집기": True, "쓴곳": [], "비고": ""}
                items.append(e)
                if pk not in seen_pose:
                    seen_pose[pk] = True
                    items.append({"id": f"자세_{who}_{pose_key(pose)}", "종류": "인형자세", "인물": who, "자세": pname,
                                  "자세원본": pose, "만든화": 1, "만든컷": cid, "파일": {"인형자세": base + "_배우뼈대.json"},
                                  "상태": "있음(3D 지도)", "쓴곳": []})
    book = {"판": 1, "형식": "자산대장.py 머리말", "항목": items,
            "요약": {"완성그림후보": sum(1 for e in items if e["종류"] == "완성그림"),
                   "인형자세": sum(1 for e in items if e["종류"] == "인형자세"),
                   "배경자리": bg_stat["자리"], "배경컷": bg_stat["컷"]}}
    save(book, path)
    return book


def fit_report(meas_path=MEASURE):
    """1화 컷의 규격 적합률: 가안(크기 그대로 ±12%) · 나안(원판 L·M·S 줄이기 0.5~1.0)."""
    m = json.load(open(meas_path, encoding="utf-8"))
    n = ga = na = nao = 0; cuts_ga = cuts_na = cuts = 0; out_na = []
    for cid, c in m["컷"].items():
        ppl = c.get("인물", [])
        if not ppl: continue
        cuts += 1; okg = okn = True
        for p in ppl:
            n += 1; head = float(p["머리화소"]); vis = float(p.get("보이는머리수", 4.5))
            code = size_of(vis); g = abs(head / size_px(code) - 1) <= SIZE_TOL_GA
            nn = bool(masters_for(head, vis))
            nno = bool(masters_for(head, vis, occl=True)); nao += nno
            ga += g; na += nn; okg &= g; okn &= nn
            if not nn: out_na.append({"컷": cid, "누구": p["누구"], "머리": head, "보임": vis, "머리잘림": p.get("머리잘림")})
        cuts_ga += okg; cuts_na += okn
    return {"인물수": n, "인물적합_가안": ga, "인물적합_나안": na, "컷수": cuts, "컷적합_가안": cuts_ga, "컷적합_나안": cuts_na,
            "인물적합률_가안": round(ga / n, 3), "인물적합률_나안": round(na / n, 3), "인물적합률_나안_가림있으면": round(nao / n, 3),
            "컷적합률_가안": round(cuts_ga / cuts, 3), "컷적합률_나안": round(cuts_na / cuts, 3),
            "카메라적합률": m.get("카메라적합률"), "나안_못맡는인물": out_na}


def _kv(args):
    q = {}
    for a in args:
        if "=" in a:
            k, v = a.split("=", 1)
            q[k] = float(v) if k in ("머리", "보임") else v
    return q


def selftest():
    ok = True
    def must(c, msg):
        nonlocal ok; print(("통과 " if c else "실패 ") + msg); ok &= bool(c)
    must(dir8((0, 5), 180, (0, 0)) == "정면", "카메라를 보면 정면")
    must(dir8((0, 5), 90, (0, 0)) == "오른옆", "동쪽을 보면 화면 오른쪽 옆")
    must(dir8((0, 5), 0, (0, 0)) == "뒤", "카메라 반대면 뒤")
    must(masters_for(120, 4.5) == [("L", 0.5)], "머리 120 온몸 → L 0.5배")
    must(masters_for(300, 2.0) == [("M", 0.75)], "머리 300 허리 → M 0.75배(S 0.56배는 앞 가림 없으면 안 됨)")
    must(("S", 0.556) in masters_for(300, 2.0, occl=True), "앞 가림 있으면 S 0.56배도 됨")
    must(not masters_for(60, 4.5), "머리 60 은 맡는 원판 없음(0.5 아래)")
    book = {"항목": [{"id": "a", "종류": "완성그림", "인물": "sae", "자세": "서기", "방향": "오른앞", "카메라": "C1", "머리화소": 200, "보임": 4.5, "옷": "기본", "원판": "L"}]}
    r = search(book, {"인물": "sae", "자세": "서기", "방향": "왼앞", "카메라": "C1", "머리": 120, "보임": 4.5})
    must(r["판정"] == "재사용" and r["뒤집기"], "왼앞 컷이 오른앞 그림을 뒤집어 0.6배로 다시 씀")
    r = search(book, {"인물": "sae", "자세": "서기", "방향": "정면", "카메라": "C1", "머리": 120, "보임": 4.5}, used={"a": 3})
    must(r["판정"] == "자세만 재사용", "방향 다르면 자세만")
    r = search(book, {"인물": "sae", "자세": "서기", "방향": "오른앞", "카메라": "C1", "머리": 200, "보임": 4.5}, used={"a": 3})
    must(r["판정"] != "재사용", "한 화 3번 다 쓴 그림은 안 씀")
    r = search(book, {"인물": "sae", "자세": "서기", "방향": "오른앞", "카메라": "C1", "머리": 200, "보임": 4.5}, prev_ids=("a",))
    must(r["판정"] != "재사용", "바로 앞 컷이 쓴 그림은 연달아 안 씀")
    r = search(book, {"인물": "sae", "자세": "서기", "방향": "오른앞", "카메라": "C1", "머리": 200, "보임": 4.5, "새로필수": "감정 절정"})
    must(r["판정"] != "재사용", "절정 컷은 새로")
    r = search(book, {"인물": "sae", "자세": "서기", "방향": "오른앞", "카메라": "C1", "머리": 120, "보임": 4.5}, plan="가안")
    must(r["판정"] != "재사용", "가안은 0.6배 못 씀")
    book2 = {"항목": [{"id": "f", "종류": "완성그림", "인물": "sin", "자세": "서기", "방향": "정면", "카메라": "C1", "머리화소": 540, "보임": 2.4, "옷": "기본", "원판": "S"}]}
    r = search(book2, {"인물": "sin", "자세": "앉기", "방향": "정면", "카메라": "C1", "머리": 480, "보임": 1.5})
    must(r["판정"] == "재사용", "얼굴 컷은 손 안 보이는 자세끼리 얼굴 원판 공유")
    r = search(book2, {"인물": "sin", "자세": "턱괴기", "방향": "정면", "카메라": "C1", "머리": 480, "보임": 1.5})
    must(r["판정"] != "재사용", "턱괴기(손이 얼굴에)는 얼굴 원판 공유 안 함")
    print("자체검사", "통과" if ok else "실패")
    return ok


def main(a):
    cmd = a[0] if a else "자체검사"
    if cmd == "채우기1화":
        b = fill_ep1(); print(json.dumps(b["요약"], ensure_ascii=False))
    elif cmd == "검색":
        q = _kv(a[1:]); plan = q.pop("안", "나안")
        print(json.dumps(search(load(), q, plan=plan), ensure_ascii=False, indent=1))
    elif cmd == "목록":
        q = _kv(a[1:]); b = load()
        for e in b["항목"]:
            if all(str(e.get(k)) == str(v) for k, v in q.items()):
                print(e["id"], e.get("종류"), e.get("크기", ""), e.get("원판", ""), e.get("상태", ""))
    elif cmd == "규격적합":
        print(json.dumps(fit_report(), ensure_ascii=False, indent=1))
    else:
        sys.exit(0 if selftest() else 1)


if __name__ == "__main__":
    main(sys.argv[1:])
