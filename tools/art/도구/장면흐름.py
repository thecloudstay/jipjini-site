# -*- coding: utf-8 -*-
r"""장면 흐름표 — 장면 단위 겹침 공정(SDK작업 장면병렬공정 2026-12-03, 감독 지시 20:08 · 대표 승인).

뜻
  화 하나를 「장면 × 단계」 칸으로 나눈 표(로컬 json). 장면 하나가 앞 단계를 끝내면 바로 다음 단계가 「준비」가 되고,
  자원(클라우드 일꾼·처리 장치·1050·3060·캐글)마다 「다음」 명령이 지금 집을 칸을 돌려준다. 병목(3060 그리기)만 남기고 나머지는 겹친다.
  줄 잠금(요청\기록\잠금.lock)·진행 표시(요청\진행중.json)는 건드리지 않는다 — 이 표는 자기 잠금(<흐름표>.잠금)만 쓴다.
  관제창·텔레그램은 <흐름표 이름>_요약.json(쓸 때마다 갱신)만 읽으면 된다.

단계(순서 = 기본 의존)              자원          의존
  콘티      장면 콘티·컷 확정            클라우드      각본(화 단위, 표 밖)
  주문      장면 주문서(깊이 주문)        클라우드      콘티
  세트      장소 세트(블렌더, 장소당 한 번) 처리          콘티 — 같은 장소를 앞 장면이 찍었으면 그 장면의 세트를 기다림(뱅크 재사용)
  깊이      장면 인형층·깊이 지도          처리          세트
  그리기    배경·배우·부분 그림           3060|캐글     주문 + 깊이
  검수      자동 검수 3종(잘림·등신·구도)   처리          그리기 (그림마다 흘려 보내도 됨 — 진행 칸)
  눈검사    감독 눈검사(소넷) 대기열       클라우드      검수     · 못 쓸 것은 「다시」로 그리기 칸을 다시 엶
  합성      층 합성·눈입 끼우기            메모리        눈검사
  소리      대사·효과음                    처리          콘티(각본만 있으면 시작 가능 — 장면 길이 확정용)
  조립      장면 조각 조립·압축            1050          합성 + 소리
  (최종 조립·시사는 모든 장면 조립이 끝나면 — 표 머리 「최종」 칸)

캐글(보조, 대표 20:11): 흐름표·일정은 3060 하나 기준. 「설정.캐글.쓰기」가 참일 때만 캐글이 뒤쪽 장면부터 집는다(3060 은 앞쪽부터 — 서로 안 겹침).
  캐글이 집은 그리기 칸이 기한(설정.캐글.기한분) 안에 안 끝나거나 신호(설정.캐글.신호분)가 끊기면 「되돌림」이 그 칸을 3060 몫으로 돌린다.
  되돌림은 「다음 --자원 3060」 을 부를 때마다 먼저 돈다(따로 감시 프로그램이 없어도 흐름이 멈추지 않음).

쓰기
  python 장면흐름.py 만들기 <콘티_상세.json> <흐름표.json> [--장면 1,2] [--새로그림 3.5] [--배경비율 0.5]
  python 장면흐름.py 보기 <흐름표.json> [--json]
  python 장면흐름.py 다음 <흐름표.json> --자원 3060|캐글|처리|1050|메모리|클라우드 [--개수 1] [--집기 담당이름]
  python 장면흐름.py 표시 <흐름표.json> <장면> <단계> <대기|준비|도는중|끝|실패|다시> [--담당 x] [--진행 3/10] [--메모 글]
  python 장면흐름.py 신호 <흐름표.json> <장면>            (캐글 일꾼이 살아 있음을 알림)
  python 장면흐름.py 되돌림 <흐름표.json>
  python 장면흐름.py 모의 <설정.json|-> [--출력 결과.json]   (가상 시간으로 겹침 공정을 돌려 단계별 시간·자원표·끝나는 시각 계산)
표준 라이브러리만 쓴다. 비밀 키·계정 정보는 다루지 않는다.
"""
import argparse, copy, io, json, math, os, sys, time

STAGES = ["콘티", "주문", "세트", "깊이", "그리기", "검수", "눈검사", "합성", "소리", "조립"]
RES = {"콘티": "클라우드", "주문": "클라우드", "세트": "처리", "깊이": "처리", "그리기": "3060",
       "검수": "처리", "눈검사": "클라우드", "합성": "메모리", "소리": "처리", "조립": "1050"}
DEPS = {"콘티": [], "주문": ["콘티"], "세트": ["콘티"], "깊이": ["세트"], "그리기": ["주문", "깊이"],
        "검수": ["그리기"], "눈검사": ["검수"], "합성": ["눈검사"], "소리": ["콘티"], "조립": ["합성", "소리"]}
STATES = ("대기", "준비", "도는중", "끝", "실패", "다시")
LOCK_STALE = 30


def now(): return time.strftime("%Y-%m-%d %H:%M:%S")
def tsec(s):
    try: return time.mktime(time.strptime(s, "%Y-%m-%d %H:%M:%S"))
    except Exception: return None


# ── 파일: 자기 잠금 + 통째 바꿔 쓰기 ─────────────────────────────────────────
class Lock:
    def __init__(self, path): self.p = path + ".잠금"
    def __enter__(self):
        t0 = time.time()
        while True:
            try:
                fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, str(os.getpid()).encode()); os.close(fd); return self
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(self.p) > LOCK_STALE: os.remove(self.p); continue
                except OSError: pass
                if time.time() - t0 > 60: raise SystemExit("흐름표 잠금을 60초 안에 못 얻음: " + self.p)
                time.sleep(0.2)
    def __exit__(self, *a):
        try: os.remove(self.p)
        except OSError: pass


def load(p): return json.load(io.open(p, encoding="utf-8"))


def save(p, d):
    d["갱신"] = now()
    tmp = p + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)
    s = summary(d)
    tmp = summary_path(p) + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f: json.dump(s, f, ensure_ascii=False, indent=1)
    os.replace(tmp, summary_path(p))


def summary_path(p): return os.path.splitext(p)[0] + "_요약.json"


# ── 상태 계산 ─────────────────────────────────────────────────────────────
def scene_by(d, n):
    for s in d["장면"]:
        if str(s["번호"]) == str(n): return s
    raise SystemExit("장면 없음: %s" % n)


def set_owner(d, s):
    """이 장면의 세트를 실제로 찍는 장면(같은 장소를 처음 쓰는 장면). 자기면 None."""
    o = d.get("장소세트", {}).get(s.get("장소") or "", {}).get("찍는장면")
    return None if o is None or str(o) == str(s["번호"]) else o


def deps_done(d, s, st):
    c = s["단계"]
    for dep in DEPS[st]:
        if c[dep]["상태"] != "끝": return False
    if st == "깊이":
        o = set_owner(d, s)
        if o is not None and scene_by(d, o)["단계"]["세트"]["상태"] != "끝": return False
    return True


def refresh(d):
    """대기 → 준비(의존 끝). 세트를 남이 찍는 장면은 세트 칸을 바로 끝으로(재사용)."""
    for s in d["장면"]:
        c = s["단계"]
        if c["세트"]["상태"] in ("대기", "준비") and set_owner(d, s) is not None and c["콘티"]["상태"] == "끝":
            c["세트"].update(상태="끝", 메모="장면 %s 세트 재사용" % set_owner(d, s), 끝=now())
        for st in STAGES:
            if c[st]["상태"] == "대기" and deps_done(d, s, st): c[st]["상태"] = "준비"
    if all(s["단계"]["조립"]["상태"] == "끝" for s in d["장면"]) and d["최종"]["상태"] == "대기":
        d["최종"]["상태"] = "준비"


def kaggle_on(d): return bool(d.get("설정", {}).get("캐글", {}).get("쓰기"))


def revert_kaggle(d):
    """캐글이 집은 그리기 칸이 기한 넘김·신호 끊김이면 3060 몫으로 되돌림. 되돌린 장면 번호 목록."""
    k = d.get("설정", {}).get("캐글", {})
    lim, sig = float(k.get("기한분", 90)) * 60, float(k.get("신호분", 15)) * 60
    out, t = [], time.time()
    for s in d["장면"]:
        c = s["단계"]["그리기"]
        if c["상태"] != "도는중" or c.get("담당") != "캐글": continue
        st, lastsig = tsec(c.get("시작") or ""), tsec(c.get("신호") or c.get("시작") or "")
        why = None
        if st and t - st > lim: why = "기한 %d분 넘김" % (lim / 60)
        elif lastsig and t - lastsig > sig: why = "신호 %d분 끊김" % (sig / 60)
        if why:
            c.update(상태="준비", 담당="3060몫", 되돌림=now(), 메모="캐글 " + why + " → 3060 줄로")
            d.setdefault("기록", []).append({"때": now(), "장면": s["번호"], "일": "캐글 되돌림", "까닭": why})
            out.append(s["번호"])
    if not kaggle_on(d):  # 캐글을 끈 뒤 남은 캐글 칸도 되돌림
        for s in d["장면"]:
            c = s["단계"]["그리기"]
            if c["상태"] == "도는중" and c.get("담당") == "캐글":
                c.update(상태="준비", 담당="3060몫", 되돌림=now(), 메모="캐글 끔 → 3060 줄로"); out.append(s["번호"])
    return out


def ready_for(d, res):
    """자원이 지금 집을 수 있는 (장면, 단계) — 우선: 앞 장면부터(첫 장면을 끝까지 빨리 흘려 조립·시사를 일찍 시작).
    3060: 앞 장면부터. 캐글: 뒤 장면부터(3060 과 반대쪽 — 되돌려도 3060 이 맨 마지막에 닿는 칸)."""
    refresh(d)
    want = [st for st in STAGES if RES[st] == res] if res not in ("캐글",) else ["그리기"]
    cand = []
    for s in d["장면"]:
        for st in want:
            c = s["단계"][st]
            if c["상태"] in ("준비", "다시"):
                if res == "캐글" and c.get("담당") == "3060몫": continue  # 되돌린 칸은 다시 캐글에 안 줌
                cand.append((s["번호"], st))
    # 같은 자원 안에서는 앞쪽 단계(뒤 단계를 막는 것)보다 뒤쪽 단계(끝에 가까운 것)를 먼저 — 장면을 빨리 닫음
    order = {st: i for i, st in enumerate(STAGES)}
    if res == "캐글": cand.sort(key=lambda x: -int(x[0]))
    else: cand.sort(key=lambda x: (int(x[0]), -order[x[1]]))
    return cand


def summary(d):
    cnt = {st: {k: 0 for k in STATES} for st in STAGES}
    for s in d["장면"]:
        for st in STAGES: cnt[st][s["단계"][st]["상태"]] += 1
    done = sum(1 for s in d["장면"] if s["단계"]["조립"]["상태"] == "끝")
    img_all = sum(int(s.get("그림수", 0)) for s in d["장면"])
    img_done = 0
    for s in d["장면"]:
        c = s["단계"]["그리기"]
        if c["상태"] == "끝": img_done += int(s.get("그림수", 0))
        elif c.get("진행"):
            try: img_done += int(str(c["진행"]).split("/")[0])
            except ValueError: pass
    running = [{"장면": s["번호"], "단계": st, "담당": s["단계"][st].get("담당"), "시작": s["단계"][st].get("시작"),
                "진행": s["단계"][st].get("진행")} for s in d["장면"] for st in STAGES if s["단계"][st]["상태"] == "도는중"]
    return {"화": d.get("화"), "갱신": d.get("갱신"), "장면수": len(d["장면"]), "조립끝장면": done,
            "그림": "%d/%d" % (img_done, img_all), "최종": d["최종"]["상태"], "캐글": "켬" if kaggle_on(d) else "끔",
            "단계별": {st: {k: v for k, v in cnt[st].items() if v} for st in STAGES}, "도는중": running,
            "되돌림수": sum(1 for x in d.get("기록", []) if x.get("일") == "캐글 되돌림")}


# ── 만들기 ────────────────────────────────────────────────────────────────
ART = r"D:\art_train"
FLOW_DIR = os.path.join(ART, "기록", "장면흐름")      # 관제창이 여기의 *_요약.json 중 가장 새것을 읽음


def place_key(pan):
    """판 글 → 세트 묶음 열쇠: 첫 낱말(빈칸·쉼표·+ 앞). 예) '동네_버스정류장 점심 판 + …' → '동네_버스정류장'."""
    import re
    return re.split(r"[\s,+]", pan.strip())[0] if pan.strip() else ""


def set_file(ep, place):
    """세트\\<화>_<이름>.json 중 판 열쇠의 가장 긴 앞부분과 맞는 것(부동산앞_낮 → s01L_부동산앞). 없으면 None."""
    try: names = [f[len(ep) + 1:-5] for f in os.listdir(os.path.join(ART, "세트")) if f.startswith(ep + "_") and f.endswith(".json")]
    except OSError: return None
    hit = sorted([x for x in names if place == x or place.startswith(x + "_")], key=len)
    return hit[-1] if hit else None


def cut_kind(c):
    src = str(c.get("그림출처") or "새로 그림")
    if src.startswith("재사용"): return "재사용"
    if "인쇄물" in src or "편집" in src: return "편집"
    return "새"
def build(conti, out, only=None, per_cut=3.5, bg_ratio=0.5):
    c = load(conti)
    scenes = c.get("장면") or []
    d = {"화": c.get("화") or os.path.basename(conti).split("_")[0], "판": 1, "만든때": now(), "콘티": conti,
         "설정": {"캐글": {"쓰기": False, "기한분": 90, "신호분": 15, "메모": "보조 수단 — 캐글그리기시험 성공 때만 켬(대표 20:11)"},
                "그림셈": {"컷당새그림": per_cut, "배경비율": bg_ratio,
                         "근거": "콘티_메뉴얼 7절 컷당 새 그림 3~4장(바탕 1 + 바뀌는 부분) · 같은 장소·각도 배경은 뱅크 재사용"}},
         "장소세트": {}, "장면": [], "최종": {"상태": "대기"}, "기록": []}
    for s in scenes:
        n = s.get("번호")
        if only and str(n) not in only: continue
        cuts = s.get("컷") or []
        # 고침 12-03 20:4x: 세트 묶음은 「판」(방_밤·부동산앞_낮 …) 기준 — 「장소」 글은 같은 판이라도 글이 달라 뱅크 재사용을 놓침
        place = place_key(s.get("판") or s.get("장소") or "")
        ps = d["장소세트"].setdefault(place, {"찍는장면": n, "장면": [], "세트파일": set_file(d["화"], place)}); ps["장면"].append(n)
        new = [x for x in cuts if cut_kind(x) == "새"]
        actor = sum(1 for x in new if x.get("인물"))
        imgs = int(math.ceil(actor * per_cut + len(new) * bg_ratio))
        d["장면"].append({"번호": n, "이름": s.get("이름"), "장소": place, "판": s.get("판"), "컷": [x.get("id") for x in cuts],
                         "새컷": [x.get("id") for x in new], "인물컷": actor,
                         "초": round(sum(float(x.get("초") or 0) for x in cuts), 1), "그림수": imgs,
                         "단계": {st: {"상태": "대기"} for st in STAGES}})
        if not new:   # 전부 재사용·편집 층 → 그리기·검수·눈검사·깊이·세트 칸은 할 일 없음
            for st in ("세트", "깊이", "그리기", "검수", "눈검사"):
                d["장면"][-1]["단계"][st].update(상태="끝", 메모="새 그림 없음(재사용·편집 층)")
    refresh(d); save(out, d)
    return d


# ── 모의(가상 시간 겹침 공정) ──────────────────────────────────────────────
DEFAULT_SIM = {
    "장면": None,                       # [{"번호","장소","컷","인물컷","초"}] 없으면 「장면수」「컷수」로 고르게 나눔
    "장면수": 15, "컷수": 180, "화초": 810, "장소수": 6,
    "자원": {"클라우드": 4, "처리": 2, "1050": 1, "메모리": 2, "3060": 1, "캐글": 0},
    "그림": {"컷당새그림": 3.5, "배경비율": 0.5, "인물컷비율": 0.85, "뱅크장수": 36, "재그림배수": 1.4,
            "장당초": 50.0, "장면데우기초": 30.0},
    "캐글": {"장당초": 60.0, "준비초": 1500, "성공": True},
    "초": {"콘티_장면": 900, "주문_장면": 600, "세트_장소": 600, "깊이_컷": 5, "검수_장": 3, "눈검사_장": 25,   # 깊이_컷: 세 장 한 번 찍기 실측 카메라당 1.5~3.3초(부하 때 13초) + 장소 불러오기 몫
          "합성_컷": 20, "소리_화초당": 1.5, "조립_장면": 120, "최종": 1200},
    "앞일": {"각본": 0},
}


def deep(a, b):
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict): deep(a[k], v)
        else: a[k] = v
    return a


def simulate(cfg):
    """목록 일정(list scheduling) 모의. 돌려줌: 끝 초, 단계별 시간, 자원별 바쁜 초, 30분 칸 자원표, 장면별 끝 초."""
    g, T, R = cfg["그림"], cfg["초"], cfg["자원"]
    sc = cfg.get("장면")
    if not sc:
        n, cuts = int(cfg["장면수"]), int(cfg["컷수"])
        sc = []
        for i in range(n):
            k = cuts // n + (1 if i < cuts % n else 0)
            sc.append({"번호": i + 1, "장소": "장소%d" % (i % int(cfg["장소수"]) + 1), "컷": k,
                       "인물컷": round(k * g["인물컷비율"]), "초": cfg["화초"] / n})
    # 장면 일감 크기
    first_place = {}
    jobs = {}  # (장면, 단계) → {"자원", "초", "의존": [...]}
    bank_left = int(g["뱅크장수"])
    nsc = len(sc)
    for s in sc:
        n, k = s["번호"], int(s["컷"])
        imgs = (int(s["인물컷"]) * g["컷당새그림"] + k * g["배경비율"]) * g["재그림배수"]
        if bank_left:  # 뱅크(눈·입) 장수는 앞 장면들에 나눠 얹음(첫 등장 인물)
            b = min(bank_left, math.ceil(g["뱅크장수"] / max(1, min(3, nsc)))); imgs += b; bank_left -= b
        s["_img"] = imgs
        place = s["장소"]
        set_sec = T["세트_장소"] if place not in first_place else 0
        dep_set = [] if place not in first_place else [(first_place[place], "세트")]
        first_place.setdefault(place, n)
        J = {
            "콘티": (T["콘티_장면"], []),
            "주문": (T["주문_장면"], ["콘티"]),
            "세트": (set_sec, ["콘티"]),
            "깊이": (T["깊이_컷"] * k, ["세트"]),
            "그리기": (g["장면데우기초"] + imgs * g["장당초"], ["주문", "깊이"]),
            "검수": (imgs * T["검수_장"], ["그리기"]),
            "눈검사": (imgs / g["재그림배수"] * T["눈검사_장"], ["검수"]),
            "합성": (T["합성_컷"] * k, ["눈검사"]),
            "소리": (T["소리_화초당"] * float(s["초"]), ["콘티"]),
            "조립": (T["조립_장면"], ["합성", "소리"]),
        }
        for st, (sec, dps) in J.items():
            jobs[(n, st)] = {"자원": RES[st], "초": float(sec), "의존": [(n, x) for x in dps] + (dep_set if st == "깊이" else [])}
    # 검수·눈검사는 그리기와 흘려 겹침(그림 한 장 나오면 바로) — 모의에서는 그리기 끝 뒤 남는 꼬리만 일감으로 둠
    for s in sc:
        n = s["번호"]
        per = jobs[(n, "그리기")]["초"] / max(1.0, s["_img"])
        tail_k = max(T["검수_장"], 0)
        jobs[(n, "검수")]["초"] = min(jobs[(n, "검수")]["초"], tail_k * 3)           # 마지막 몇 장분만 꼬리
        jobs[(n, "검수")]["겹침초"] = s["_img"] * T["검수_장"]
        eye_tail = T["눈검사_장"] * 3 / max(1, R["클라우드"])
        jobs[(n, "눈검사")]["겹침초"] = jobs[(n, "눈검사")]["초"]
        jobs[(n, "눈검사")]["초"] = eye_tail
    cap = dict(R)
    kag = cfg.get("캐글", {})
    use_k = cap.get("캐글", 0) > 0 and kag.get("성공", True)
    t, done, running, start = 0.0, {}, [], {}
    busy = {r: 0.0 for r in cap}
    timeline = []   # (자원, 시작, 끝, 장면, 단계)
    k_ready_at = float(kag.get("준비초", 0))
    order_idx = {st: i for i, st in enumerate(STAGES)}
    pending = set(jobs)
    while pending or running:
        # 끝난 일 거두기
        running.sort(key=lambda x: x[0])
        # 시작 가능한 일 집기
        free = {r: cap[r] - sum(1 for x in running if x[2] == r) for r in cap}
        ready = [j for j in pending if all(dp in done and done[dp] <= t for dp in jobs[j]["의존"])]
        ready.sort(key=lambda j: (int(j[0]), -order_idx[j[1]]))
        started = False
        for j in ready:
            r = jobs[j]["자원"]
            sec = jobs[j]["초"]
            if r == "3060":
                if free.get("3060", 0) > 0:
                    pass
                elif use_k and free.get("캐글", 0) > 0 and t >= k_ready_at and j[0] == max(x[0] for x in ready if x[1] == "그리기"):
                    r = "캐글"; sec = sec / g["장당초"] * kag["장당초"]
                else: continue
            elif free.get(r, 0) <= 0: continue
            if sec <= 0:
                done[j] = t; start[j] = t; pending.discard(j); started = True; continue
            free[r] -= 1; pending.discard(j); start[j] = t
            running.append((t + sec, j, r)); busy[r] += sec; timeline.append((r, t, t + sec, j[0], j[1])); started = True
        if started: continue
        if not running: break
        t_next = min(x[0] for x in running)
        if use_k and k_ready_at > t: t_next = min(t_next, k_ready_at) if any(j[1] == "그리기" for j in ready) else t_next
        t = t_next
        for x in [x for x in running if x[0] <= t]:
            done[x[1]] = x[0]; running.remove(x)
    end_all = max(done.values()) + T["최종"]
    # 단계별 시간
    stage = {}
    for st in STAGES:
        xs = [j for j in jobs if j[1] == st]
        tot = sum(jobs[j]["초"] + jobs[j].get("겹침초", 0) - (jobs[j]["초"] if "겹침초" in jobs[j] and st in ("눈검사",) else 0) for j in xs)
        stage[st] = {"자원": RES[st], "일감초합": round(sum(jobs[j].get("겹침초", jobs[j]["초"]) for j in xs)),
                     "처음시작분": round(min(start.get(j, 0) for j in xs) / 60, 1), "마지막끝분": round(max(done[j] for j in xs) / 60, 1)}
    # 자원표(30분 칸, 사용률 %)
    slot = 1800
    nslot = int(math.ceil(end_all / slot))
    table = []
    for i in range(nslot):
        a, b = i * slot, (i + 1) * slot
        row = {"칸": "%02d:%02d~" % (a // 3600, (a % 3600) // 60)}
        for r in cap:
            if cap[r] <= 0: continue
            occ = sum(max(0, min(b, e) - max(a, s0)) for (rr, s0, e, _, _) in timeline if rr == r)
            # 검수·눈검사의 겹침 몫(그리기와 같이 흐름)
            if r in ("처리", "클라우드"):
                for (rr, s0, e, n, st) in timeline:
                    if rr in ("3060", "캐글") and st == "그리기":
                        frac = max(0, min(b, e) - max(a, s0)) / max(1e-9, e - s0)
                        if r == "처리": occ += frac * jobs[(n, "검수")]["겹침초"]
                        else: occ += frac * jobs[(n, "눈검사")]["겹침초"] / 1  # 클라우드 일꾼 1명 몫으로 셈
            v = 100 * occ / (slot * cap[r])
            if v > 100: row.setdefault("넘침", {})[r] = round(v)   # 겹침 몫까지 얹으면 넘침 = 그 자원이 그 칸에서 줄을 세움(대기)
            row[r] = min(100, round(v))
        table.append(row)
    draw = [x for x in timeline if x[4] == "그리기"]
    first_draw = min(x[1] for x in draw)
    gap = 0.0; cur = first_draw
    for x in sorted([x for x in draw if x[0] == "3060"], key=lambda x: x[1]):
        if x[1] > cur: gap += x[1] - cur
        cur = max(cur, x[2])
    return {"끝시간": round(end_all / 3600, 2), "끝초": round(end_all),
            "3060": {"첫그리기분": round(first_draw / 60, 1), "바쁜시간": round(busy.get("3060", 0) / 3600, 2),
                     "첫그리기뒤빈틈분": round(gap / 60, 1)},
            "캐글바쁜시간": round(busy.get("캐글", 0) / 3600, 2), "그림장수": round(sum(s["_img"] for s in sc)),
            "단계별": stage, "자원표30분": table,
            "장면끝분": {str(s["번호"]): round(done[(s["번호"], "조립")] / 60, 1) for s in sc},
            "캐글몫장면": sorted({x[3] for x in timeline if x[0] == "캐글"})}


def serial(cfg):
    """겹치지 않고 단계별로 화 전체를 차례로(지금 방식) 돌렸을 때 — 자원 수는 같음."""
    c = copy.deepcopy(cfg)
    r = simulate(c)
    st = r["단계별"]
    tot = 0.0
    for k in STAGES:
        cap = max(1, cfg["자원"].get(RES[k], 1))
        tot += st[k]["일감초합"] / cap
    return round((tot + cfg["초"]["최종"]) / 3600, 2)


# ── 깊이 단계: 콘티가 나온 장면의 새 컷을 한 번 찍기로 세 장(세트만·인물만·합침 + 가림판) ─────────
def shoot_depth(flow, n, dry=False):
    """깊이지도찍기.py(처리 장치, 3060 안 씀)를 그 장면 새 컷만으로 부르고 흐름표 「깊이」 칸을 도는중 → 끝/실패로."""
    import subprocess
    with Lock(flow):
        d = load(flow); s = scene_by(d, n); ep = d.get("화") or "s01L"
        sf = (d.get("장소세트", {}).get(s.get("장소") or "", {}) or {}).get("세트파일") or set_file(ep, s.get("장소") or "")  # 세트 단계가 뒤에 만든 파일도 찾음
        cuts = s.get("새컷") or s.get("컷") or []
        if not dry: s["단계"]["깊이"].update(상태="도는중", 담당="처리", 시작=now()); save(flow, d)
    if dry: return {"세트파일": sf, "컷": cuts}
    if not sf or not cuts:
        why = "세트 파일 없음(세트 단계 먼저)" if not sf else "새 컷 없음"
        _mark(flow, n, "깊이", "실패" if not sf else "끝", why); return {"장면": n, "까닭": why}
    out = os.path.join(ART, "자산창고", "깊이지도") if ep == "s01L" else os.path.join(ART, "자산창고", "깊이지도", ep)
    cmd = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "깊이지도찍기.py"), sf, "--화", ep, "--컷", ",".join(cuts)]
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=0x08000000 if os.name == "nt" else 0, timeout=3600)
    wall = round(time.time() - t0, 1)
    lst = load(os.path.join(out, "목록.json")) if os.path.exists(os.path.join(out, "목록.json")) else {}
    got = [lst[k] for k in cuts if k in lst and lst[k].get("상태") == "됨"]
    three = sum(1 for e in got if e.get("세장"))
    per = [e["찍은초"]["초"] for e in got if (e.get("찍은초") or {}).get("초") is not None]
    memo = "카메라 %d/%d · 세 장 %d · 카메라당 %.1f초(블렌더 안) · 전체 %.0f초%s" % (
        len(got), len(cuts), three, (sum(per) / len(per)) if per else -1, wall,
        (" · 세트에 없는 컷 " + ",".join(k for k in cuts if k not in lst)) if len(got) < len(cuts) else "")
    _mark(flow, n, "깊이", "끝" if r.returncode == 0 and got else "실패", memo, 진행="%d/%d" % (len(got), len(cuts)))
    return {"장면": n, "코드": r.returncode, "메모": memo, "카메라당초": round(sum(per) / len(per), 2) if per else None, "전체초": wall, "세장": three}


def _mark(flow, n, st, state, memo, **kw):
    with Lock(flow):
        d = load(flow); c = scene_by(d, n)["단계"][st]
        c.update(상태=state, 메모=memo, 끝=now(), **kw)
        d.setdefault("기록", []).append({"때": now(), "장면": n, "단계": st, "상태": state, "메모": memo})
        refresh(d); save(flow, d)


# ── 다시셈: 시험 결과(결과.json)가 나오면 장당 초를 바꿔 2화 예상 시간을 다시 계산 ─────────────────
SDK = os.path.join(ART, "기록", "SDK작업")
TESTS = ["경량판시험", "묶음그리기시험", "데우기줄이기", "캐글그리기시험"]


def _find_sec(obj, path=""):
    """결과.json 안에서 「장당」이 들어간 숫자 칸을 모두 찾음 → [(경로, 값)]. 형식이 일꾼마다 달라 이름으로 찾는다."""
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = path + "/" + str(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and "장당" in str(k) and 3 <= v <= 600: out.append((p, float(v)))
            elif isinstance(v, dict) and "장당" in str(k) and v and all(isinstance(x, (int, float)) for x in v.values() if x is not None):
                xs = [float(x) for x in v.values() if x is not None and 3 <= x <= 600]   # 컷별 {k05b: 69.5, …} → 평균 하나
                if xs: out.append((p, round(sum(xs) / len(xs), 1)))
            else: out += _find_sec(v, p)
    elif isinstance(obj, list):
        for i, v in enumerate(obj): out += _find_sec(v, path + "[%d]" % i)
    return out


def test_numbers():
    """각 시험 결과.json 에서 채택·최종 장당 초를 고름(경로에 「채택」「최종」「권장」이 있으면 그것, 없으면 가장 작은 값은 낙관 후보로만)."""
    got = {}
    for t in TESTS:
        p = os.path.join(SDK, t, "결과.json")
        if not os.path.exists(p): got[t] = {"상태": "결과 없음"}; continue
        try: j = load(p)
        except Exception as e: got[t] = {"상태": "읽기 실패 " + str(e)[:60]}; continue
        xs = _find_sec(j)
        pick = [x for x in xs if any(w in x[0] for w in ("채택", "최종", "권장"))]
        ad = j.get("채택") if isinstance(j, dict) else None   # 「채택」: "q4" 처럼 조합 이름만 적은 꼴 → 그 조합의 장당
        if isinstance(ad, dict): ad = ad.get("조합") or ad.get("이름")
        if isinstance(ad, str): pick += [x for x in xs if ("/" + ad + "/") in x[0]]
        got[t] = {"상태": "있음", "갱신": time.strftime("%m-%d %H:%M", time.localtime(os.path.getmtime(p))),
                  "장당후보": xs[:12], "채택장당": (min(v for _, v in pick) if pick else None)}
    return got


EP2 = {"장면수": 15, "컷수": 180, "화초": 810, "장소수": 7}   # 지시: 2화 15분, 새 분량 약 13분 30초, 약 180컷


def recalc(out_path, base_sec=None):
    """낙관/기본/비관 × (3060 하나 · 3060+캐글 덤) 모의 → 결과.json. base_sec 이 없으면 시험 결과에서, 그것도 없으면 경량판 목표 22초."""
    tn = test_numbers()
    measured_now = {"깊이제어_지금판_장당초_중간": 72.7, "깊이제어_지금판_범위": [39.7, 228.3], "근거": "기록\\SDK작업\\깊이제어시험\\*_깊이기록.jsonl 10장(19:43~20:11)",
                    "제어없는_그리기_장당초": 10.8, "근거2": "곁자원채우기 결과.json 기준(19:27, 최근 40장 8.3~15.8)"}
    adopted = tn.get("경량판시험", {}).get("채택장당")
    warm_cut = tn.get("데우기줄이기", {}).get("채택장당")
    base = base_sec or adopted or 22.0
    src = "인자" if base_sec else ("경량판시험 결과.json 채택" if adopted else "경량판 목표 상한(15~22초) — 시험 결과 나오면 다시셈")
    cases = {
        "낙관": {"장당초": min(15.0, base), "재그림배수": 1.1, "장면데우기초": 15, "눈검사_장": 20, "콘티_장면": 600},
        "기본": {"장당초": base, "재그림배수": 1.25, "장면데우기초": 30, "눈검사_장": 25, "콘티_장면": 900},
        "비관": {"장당초": max(measured_now["깊이제어_지금판_장당초_중간"], base), "재그림배수": 1.6, "장면데우기초": 60, "눈검사_장": 35, "콘티_장면": 1500},
        "참고_옛기준50초": {"장당초": 50.0, "재그림배수": 1.25, "장면데우기초": 30, "눈검사_장": 25, "콘티_장면": 900},
    }
    res = {"때": now(), "2화_가정": dict(EP2, 컷당새그림=3.5, 인물컷비율=0.85, 배경비율=0.5, 뱅크장수=36,
                                       근거="콘티_메뉴얼 7절(컷당 새 그림 3~4장 · 눈 3·입 6 뱅크) · 같은 장소·각도 배경 뱅크 재사용(길잡이 규칙 15)"),
           "기본장당초_출처": src, "시험결과": tn, "지금실측": measured_now, "경우": {}}
    kag = tn.get("캐글그리기시험", {})
    k_ok = kag.get("상태") == "있음"
    k_sec = kag.get("채택장당") or 60.0
    for name, c in cases.items():
        cfg = deep(copy.deepcopy(DEFAULT_SIM), {**EP2, "그림": {"장당초": c["장당초"], "재그림배수": c["재그림배수"], "장면데우기초": c["장면데우기초"]},
                                                 "초": {"눈검사_장": c["눈검사_장"], "콘티_장면": c["콘티_장면"]}})
        r = simulate(copy.deepcopy(cfg)); ser = serial(copy.deepcopy(cfg))
        cfgk = deep(copy.deepcopy(cfg), {"자원": {"캐글": 1}, "캐글": {"장당초": k_sec, "성공": True}})
        rk = simulate(cfgk)
        res["경우"][name] = {"가정": c, "3060하나_시간": r["끝시간"], "안겹침_시간": ser, "줄어든비": round(1 - r["끝시간"] / ser, 3),
                            "그림장수": r["그림장수"], "3060바쁜시간": r["3060"]["바쁜시간"], "첫그리기분": r["3060"]["첫그리기분"],
                            "3060빈틈분(첫그리기뒤)": r["3060"]["첫그리기뒤빈틈분"], "단계별": r["단계별"], "장면끝분": r["장면끝분"],
                            "캐글덤_시간": rk["끝시간"], "캐글몫장면": rk["캐글몫장면"],
                            "캐글덤_메모": "선택 칸 — 캐글그리기시험 성공 때만" + ("" if k_ok else "(아직 결과 없음, 캐글 장당 60초 가정)")}
        if name == "기본": res["자원표30분_기본"] = r["자원표30분"]
    res["상시채움"] = {"1050": "조각 압축(h264_nvenc, 조각당 10.5~15.2초 실측) · 등신선별 onnx · 작은 확대 — 장면 조립이 없을 때 앞 장면 조각부터",
                    "메모리": "모델 미리 읽기(모델미리읽기.py 상시) · 장면별 층 합성",
                    "처리": "세트·깊이(사이클스 CPU) · 자동 검수 3종 · 소리 — 유휴 우선순위, 3060 장당 시간이 늘면 멈춤",
                    "클라우드": "콘티·주문(앞 장면 먼저) → 남는 일꾼은 눈검사 대기열",
                    "3060": "그리기만 — 앞 장면부터, 장면 사이 데우기만 빈틈"}
    res["요약"] = {k: {"3060하나": v["3060하나_시간"], "안겹침": v["안겹침_시간"], "캐글덤": v["캐글덤_시간"], "장당초": v["가정"]["장당초"]} for k, v in res["경우"].items()}
    whole = load(out_path) if os.path.exists(out_path) else {}   # 결과.json 의 다른 칸(깊이 전후·시운전 등)은 남김
    whole["2화예상"] = res; whole["2화예상_시간(낙관/기본/비관)"] = [res["요약"][k]["3060하나"] for k in ("낙관", "기본", "비관")]
    tmp = out_path + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f: json.dump(whole, f, ensure_ascii=False, indent=1)
    os.replace(tmp, out_path)
    return res


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="명령", required=True)
    a = sub.add_parser("만들기"); a.add_argument("콘티"); a.add_argument("흐름표"); a.add_argument("--장면"); a.add_argument("--새로그림", type=float, default=3.5); a.add_argument("--배경비율", type=float, default=0.5)
    a = sub.add_parser("보기"); a.add_argument("흐름표"); a.add_argument("--json", action="store_true")
    a = sub.add_parser("다음"); a.add_argument("흐름표"); a.add_argument("--자원", required=True); a.add_argument("--개수", type=int, default=1); a.add_argument("--집기")
    a = sub.add_parser("표시"); a.add_argument("흐름표"); a.add_argument("장면"); a.add_argument("단계", choices=STAGES + ["최종"]); a.add_argument("상태", choices=STATES)
    a.add_argument("--담당"); a.add_argument("--진행"); a.add_argument("--메모")
    a = sub.add_parser("신호"); a.add_argument("흐름표"); a.add_argument("장면")
    a = sub.add_parser("되돌림"); a.add_argument("흐름표")
    a = sub.add_parser("모의"); a.add_argument("설정"); a.add_argument("--출력")
    a = sub.add_parser("깊이찍기"); a.add_argument("흐름표"); a.add_argument("장면"); a.add_argument("--미리", action="store_true")
    a = sub.add_parser("다시셈"); a.add_argument("--출력", default=os.path.join(SDK, "장면병렬공정", "결과.json")); a.add_argument("--장당초", type=float)
    x = ap.parse_args()
    out = sys.stdout
    if x.명령 == "깊이찍기":
        print(json.dumps(shoot_depth(x.흐름표, x.장면, x.미리), ensure_ascii=False)); return
    if x.명령 == "다시셈":
        r = recalc(x.출력, x.장당초); print(json.dumps({"요약": r["요약"], "기본장당초_출처": r["기본장당초_출처"]}, ensure_ascii=False)); return
    if x.명령 == "만들기":
        d = build(x.콘티, x.흐름표, set(x.장면.split(",")) if x.장면 else None, x.새로그림, x.배경비율)
        print(json.dumps(summary(d), ensure_ascii=False, indent=1)); return
    if x.명령 == "모의":
        cfg = deep(copy.deepcopy(DEFAULT_SIM), load(x.설정) if x.설정 != "-" else {})
        r = simulate(cfg); r["안겹침시간"] = serial(cfg)
        if x.출력:
            with io.open(x.출력, "w", encoding="utf-8") as f: json.dump(r, f, ensure_ascii=False, indent=1)
        print(json.dumps({k: r[k] for k in ("끝시간", "안겹침시간", "3060", "그림장수")}, ensure_ascii=False)); return
    with Lock(x.흐름표):
        d = load(x.흐름표)
        if x.명령 == "보기":
            refresh(d); s = summary(d)
            print(json.dumps(s, ensure_ascii=False, indent=1)); save(x.흐름표, d); return
        if x.명령 == "되돌림":
            r = revert_kaggle(d); refresh(d); save(x.흐름표, d); print(json.dumps({"되돌림": r}, ensure_ascii=False)); return
        if x.명령 == "신호":
            c = scene_by(d, x.장면)["단계"]["그리기"]; c["신호"] = now(); save(x.흐름표, d); return
        if x.명령 == "다음":
            if x.자원 == "캐글" and not kaggle_on(d):
                print(json.dumps({"자원": "캐글", "일": [], "까닭": "캐글 끔(보조 수단)"}, ensure_ascii=False)); return
            rv = revert_kaggle(d) if x.자원 in ("3060", "캐글") else []
            c = ready_for(d, x.자원)[: x.개수]
            if x.집기:
                for n, st in c:
                    cell = scene_by(d, n)["단계"][st]
                    cell.update(상태="도는중", 담당=x.집기, 시작=now())
                    if x.집기 == "캐글": cell["신호"] = now()
            save(x.흐름표, d)
            print(json.dumps({"자원": x.자원, "일": [{"장면": n, "단계": st} for n, st in c], "되돌림": rv}, ensure_ascii=False)); return
        if x.명령 == "표시":
            if x.단계 == "최종": cell = d["최종"]
            else: cell = scene_by(d, x.장면)["단계"][x.단계]
            if x.상태 == "도는중": cell["시작"] = now()
            if x.상태 in ("끝", "실패"): cell["끝"] = now()
            cell["상태"] = x.상태
            for k in ("담당", "진행", "메모"):
                v = getattr(x, k)
                if v is not None: cell[k] = v
            if x.상태 == "다시" and x.단계 == "눈검사":   # 눈검사에서 못 쓸 것 → 그리기를 다시 엶
                sc = scene_by(d, x.장면)["단계"]
                sc["그리기"].update(상태="다시", 메모="눈검사 못 쓸 것 다시 그림"); sc["검수"]["상태"] = "대기"; cell["상태"] = "대기"
            d.setdefault("기록", []).append({"때": now(), "장면": x.장면, "단계": x.단계, "상태": x.상태, "담당": x.담당})
            refresh(d); save(x.흐름표, d)
            print(json.dumps(summary(d)["단계별"][x.단계] if x.단계 != "최종" else d["최종"], ensure_ascii=False)); return


if __name__ == "__main__":
    main()
