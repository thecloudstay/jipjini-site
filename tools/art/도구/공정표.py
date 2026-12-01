# -*- coding: utf-8 -*-
r"""1화 전체 공정표 — 컷표의 조각(장면) 순서대로 모든 단계를 미리 한 번에 줄 세운다(2026-12-01 기술 감독, 대표 「반응형 대신 전체 공정표」).

요청(미술팀 요청 처리기 「실행」이 창 없이 부름 — 인자는 글자·숫자·「-」·「_」만)
  {"작업": "실행", "파일": "공정표", "인자": ["세우기"]}             ← 본편 조각 전부(03 → 04 → … 컷표 순서)
  {"작업": "실행", "파일": "공정표", "인자": ["세우기", "03", "05"]} ← 조각 03~05 만
  {"작업": "실행", "파일": "공정표", "인자": ["상태"]}               ← 끝난 단계·남은 예상 시간 다시 계산(자원순찰이 감독요약을 쓸 때마다 부름)
  python 공정표.py 자체검사

조각 하나의 단계(앞 단계 결과 파일이 생겨야 「준비됨」 — 처리기 art_jobs 가 준비될 때까지 집지 않음, 이른 실행 「그릴 컷 0」 없음)
  ① 뼈대 첫 장(장소·시간마다 한 번)   뼈대시험 <장소> <시간> --이음끔                     준비됨: 없음(이미 합격이면 안 넣음)
  ② 뼈대 전체(장소·시간마다 한 번)    뼈대시험 <장소> <시간> --전체 --이음끔              준비됨: 입체\뼈대시험\<장소>_<시간>\뼈대\합격판정.json 통과=참
  ③ 그리기(그리기·판정·다시 그리기)   컷그리기요청 시작 --컷 <첫> --끝컷 <끝> --이음       준비됨: 장소마다 시험기록.json 「전체」
     (판정·다시 그리기는 컷그리기가 「새치기 주공정」 요청으로 스스로 넣음 — 공정 도중 새로 생긴 주공정 일)
  ④ 조립·검사                          시사조립 조각 <조각>(계산 줄)                       준비됨: 기록\컷그리기\조각끝_<조각>.json(세운 뒤)
     상태 「끝」은 조각끝의 「남음」이 0 일 때만(미달·눈검수대기·보류·못 그린 컷이 남으면 「남음」 — 조립은 그대로 하되 끝으로 안 셈, 2026-12-02).
     검사 = 조립이 잰 크기·초당칸·길이(컷목록 「걸림」 없음).
  같은 장소의 뼈대는 처음 쓰는 조각에서 한 번만 세움. 요청 이름은 5_공정<조각>_<차례><단계>, 수정 시각을 1초씩 벌려 컷표 순서를 지킴.
  실패·멈춤: 앞 단계 요청이 끝났는데 결과 파일이 한도(예상 시간×2+30분) 넘게 안 생기면 처리기가 앞 요청을 한 번 다시 넣고,
            그래도 안 되면 기록\공정_판단필요.json → 감독요약 「판단필요」(art_jobs._stall).
줄 우선순위(lanes.rank): 새치기 주공정 > 공정표 주공정 > 보통 > 보조(상비, 공정우선순위 점수 순) > 곁가지(밤 학습).
  공정표 요청이 「준비됨」을 기다리는 동안은 빈틈 — 상비 공급이 보조 일감을 옮겨 채움. 공정표 단계가 준비되면 도는 보조는 선점(끝내고 0_ 로 되돌림).
예상 시간(2026-12-01 실측): 뼈대 첫 장 345초 · 뼈대 8컷 565초(컷당 70.6초) · 그림 장당 34초(배경 층 걸음 20 → 24초) · 다시 그리기 30% 가정 ·
  판정 한 번 15초 · 조립 컷당 5초+20초. 뼈대(계산 줄)와 그리기(그림 줄)는 따로 흐르므로 두 줄 시간을 따로 셈.
내는 것: 기록\공정표.json·공정표.md(조각별 단계·상태·끝나는 시각 예측) · 「한줄」은 감독요약에 올라감. 실행 기록 기록\공정표.txt.
잠금: 기록\공정표.lock(죽은 잠금은 치움). 창 없음(자식 프로세스 없음). 인증 키·비밀값은 다루지 않는다. 게임 여부는 보지 않는다.
"""
import glob, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(1, CODE)
import 컷그리기요청 as CG
import 시사조립 as SJ

EP = "s01L"
EST = {"뼈대첫장": 345.0, "뼈대컷": 565.0 / 8, "그림배우": 34.0, "그림배경": 34.0 * 20 / 28, "다시율": 0.3, "판정": 15.0, "조립컷": 5.0, "조립": 20.0}
STEP_NAMES = ("뼈대첫장", "뼈대전체", "그리기", "조립")


def art(): return CG.art()
def R(*a): return os.path.join(art(), *a)
def now_s(t=None): return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t or time.time()))


def log(m):
    p = R("기록", "공정표.txt")
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "a", encoding="utf-8") as f: f.write(now_s() + " " + m + "\n")
    except Exception: pass
    try: print(m, flush=True)
    except Exception: pass


class Lock(CG.SI.Lock):
    def __init__(self): self.p = R("기록", "공정표.lock")


def rel(*a): return "/".join(a)


def rig_time(place):
    dirs = sorted(glob.glob(R("입체", "뼈대시험", f"{place}_*")), key=os.path.getmtime)
    if dirs: return os.path.basename(dirs[-1])[len(place) + 1:]
    return ((CG._load(R("세트", f"{EP}_{place}.json"), {}) or {}).get("시간대") or ["낮"])[0]


def rig_cuts(place):
    return max(1, len((CG._load(R("세트", f"{EP}_{place}.json"), {}) or {}).get("컷카메라") or {}))


def pieces(sel=None):
    """본편 조각 [{조각, 컷: [..], 그릴컷: [{컷, 그림, 장소, 층수}]}] — 컷표 순서."""
    SJ.set_art(art()); t = SJ.load_table(); main = SJ.main_cuts(t); by = {c["컷"]: c for c in t["컷"]}
    G, _ = CG.guseong(); RV = CG.review(EP); out = []
    for cid in main:
        sc = cid.split("-")[0]
        if not out or out[-1]["조각"] != sc: out.append({"조각": sc, "컷": [], "그릴컷": []})
        out[-1]["컷"].append(cid); c = by[cid]; pic = c.get("그림")
        if not pic: continue
        g = (G.get("그림") or {}).get(pic) or {}; rv = RV.get(pic) or g.get("검수") or {}
        grade = rv.get("등급") or c.get("등급"); tgt = rv.get("대상") or "모름"
        if grade not in CG.REDRAW: continue
        place = CG.place_of(pic, G, EP)
        if place: out[-1]["그릴컷"].append({"컷": cid, "그림": pic, "장소": place, "층수": 1 if tgt in ("배경만", "인물만") else 2, "대상": tgt})
    if sel:
        lo, hi = sel[0], (sel[1] if len(sel) > 1 else sel[0])
        out = [p for p in out if lo <= p["조각"] <= hi]
    return out


def draw_secs(pc):
    s = 0.0
    for c in pc["그릴컷"]:
        s += EST["그림배경"] if c["대상"] == "배경만" else EST["그림배우"] if c["대상"] == "인물만" else EST["그림배경"] + EST["그림배우"]
    return round(s * (1 + EST["다시율"]) + 3 * EST["판정"], 1) if pc["그릴컷"] else 0.0


def build(sel=None, t0=None):
    """공정표(요청 목록과 표) 만들기 — 요청은 아직 넣지 않음."""
    t0 = t0 or time.time(); stamp = time.strftime("%m%d_%H%M%S", time.localtime(t0))
    reqs = []; rows = []; seen_rig = {}
    for pc in pieces(sel):
        P_ = pc["조각"]; steps = []; places = []
        for c in pc["그릴컷"]:
            if c["장소"] not in places: places.append(c["장소"])
        rig_names = []; gates = []
        for L in places:
            t = rig_time(L); key = f"{L}_{t}"
            first_ok = (CG._load(R("입체", "뼈대시험", key, "뼈대", "합격판정.json"), {}) or {}).get("통과")
            full_ok = bool((CG._load(R("입체", "뼈대시험", key, "시험기록.json"), {}) or {}).get("전체"))
            gates.append({"파일": rel("입체", "뼈대시험", key, "시험기록.json"), "칸": "전체"})
            if key in seen_rig: rig_names += seen_rig[key]; continue
            names = []
            if not first_ok and not full_ok:
                n1 = f"5_공정{P_}_1뼈대첫장_{L}"
                b1 = {"작업": "실행", "파일": "뼈대시험", "인자": [L, t, "--이음끔"],
                      "공정": {"표": stamp, "조각": P_, "단계": "뼈대첫장", "장소": key, "한도초": EST["뼈대첫장"] * 2 + 1800}}
                reqs.append((n1, b1)); names.append(n1); steps.append({"이름": n1, "단계": "뼈대첫장", "줄": "계산", "예상초": EST["뼈대첫장"], "장소": key})
            if not full_ok:
                n2 = f"5_공정{P_}_2뼈대전체_{L}"; sec = round(EST["뼈대컷"] * rig_cuts(L), 1)
                b2 = {"작업": "실행", "파일": "뼈대시험", "인자": [L, t, "--전체", "--이음끔"],
                      "준비됨": [{"파일": rel("입체", "뼈대시험", key, "뼈대", "합격판정.json"), "칸": "통과", "값": True}],
                      "공정": {"표": stamp, "조각": P_, "단계": "뼈대전체", "장소": key, "한도초": sec * 2 + 1800}}
                if names: b2["뒤에"] = list(names); b2["공정"]["앞요청"] = {"이름": names[-1], "본문": reqs[-1][1]}
                reqs.append((n2, b2)); names.append(n2); steps.append({"이름": n2, "단계": "뼈대전체", "줄": "계산", "예상초": sec, "장소": key})
                gates[-1]["이후"] = t0
            seen_rig[key] = names[-1:]; rig_names += names[-1:]
        draw_name = None
        if pc["그릴컷"]:
            draw_name = f"5_공정{P_}_3그리기"; sec = draw_secs(pc)
            a, b = pc["그릴컷"][0]["컷"], pc["그릴컷"][-1]["컷"]
            bd = {"작업": "실행", "파일": "컷그리기요청", "인자": ["시작", "--컷", a, "--끝컷", b, "--이음"], "준비됨": gates,
                  "공정": {"표": stamp, "조각": P_, "단계": "그리기", "한도초": sec * 2 + 1800}}
            if rig_names:
                bd["뒤에"] = rig_names; prev = next(x for x in reqs if x[0] == rig_names[-1]); bd["공정"]["앞요청"] = {"이름": prev[0], "본문": prev[1]}
            reqs.append((draw_name, bd)); steps.append({"이름": draw_name, "단계": "그리기", "줄": "그림", "예상초": sec, "층": sum(c["층수"] for c in pc["그릴컷"])})
        n4 = f"5_공정{P_}_4조립"; sec = round(EST["조립"] + EST["조립컷"] * len(pc["컷"]), 1)
        b4 = dict(SJ.piece_request([P_]), 공정={"표": stamp, "조각": P_, "단계": "조립", "한도초": 3600})
        if draw_name:
            b4["준비됨"] = [{"파일": rel("기록", "컷그리기", f"조각끝_{P_}.json"), "이후": t0}]; b4["뒤에"] = [draw_name]
            b4["공정"]["앞요청"] = {"이름": draw_name, "본문": next(x for x in reqs if x[0] == draw_name)[1]}
        reqs.append((n4, b4)); steps.append({"이름": n4, "단계": "조립", "줄": "계산", "예상초": sec})
        rows.append({"조각": P_, "컷": pc["컷"], "그릴컷": [c["컷"] for c in pc["그릴컷"]], "장소": places, "단계": steps})
    return {"세운때": now_s(t0), "세운초": t0, "표": stamp, "조각": rows, "기준초": EST}, reqs


def step_done(s, T0):
    a = art()
    if s["단계"] == "뼈대첫장": return bool((CG._load(os.path.join(a, "입체", "뼈대시험", s["장소"], "뼈대", "합격판정.json"), {}) or {}).get("통과"))
    if s["단계"] == "뼈대전체":
        p = os.path.join(a, "입체", "뼈대시험", s["장소"], "시험기록.json")
        return os.path.exists(p) and os.path.getmtime(p) >= T0 - 1 and bool((CG._load(p, {}) or {}).get("전체"))
    if s["단계"] == "그리기":   # 고침 2026-12-02(정6): 조각끝 파일이 생겼어도 미달·눈검수대기·보류·못 그린 컷이 남으면 「끝」이 아니라 「남음」
        p = os.path.join(a, "기록", "컷그리기", f"조각끝_{s['이름'].split('_')[1][2:]}.json")
        if not (os.path.exists(p) and os.path.getmtime(p) >= T0 - 1): return False
        e = CG._load(p, {}) or {}
        if "남음" not in e: return "남음"   # 옛 판 컷그리기가 쓴 표시(층 셈 없음) — 모두 통과인지 알 수 없으니 끝으로 치지 않음
        if int(e.get("남음") or 0) > 0:
            s["남은것"] = {k: e.get(k) for k in ("미달층", "눈검수대기층", "보류층", "안그려짐층", "못그린컷") if e.get(k)}
            return "남음"
        return True
    if s["단계"] == "조립":
        p = os.path.join(a, "결과", "s01L_조각", f"s01L_조각{s['이름'].split('_')[1][2:]}_컷목록.json")
        if not (os.path.exists(p) and os.path.getmtime(p) >= T0 - 1): return False
        return "걸림" if (CG._load(p, {}) or {}).get("걸림") else True
    return False


def refresh(J, now=None):
    """단계별 상태(끝·도는 중·준비 안 됨·줄 섬)와 끝나는 시각 예측(계산 줄·그림 줄을 따로 셈)."""
    now = now or time.time(); T0 = float(J.get("세운초") or 0)
    run = {n for n, _ in CG.pending_requests() if n}
    rq = CG.P()["요청"]; waiting = {os.path.basename(f)[:-5] for f in glob.glob(os.path.join(rq, "*.json"))}
    lane_t = {"계산": now, "그림": now}; ends = {}; nxt = None
    for row in J["조각"]:
        for s in row["단계"]:
            s.pop("남은것", None); d = step_done(s, T0)
            if d == "걸림": s["상태"] = "검사 걸림"
            elif d == "남음": s["상태"] = "남음(" + (" · ".join(f"{k} {v if not isinstance(v, list) else '·'.join(v)}" for k, v in (s.get("남은것") or {}).items()) or "층 셈 없음") + ")"
            elif d: s["상태"] = "끝"
            elif s["이름"] in waiting: s["상태"] = "줄 섬"
            elif s["이름"] in run: s["상태"] = "도는 중"
            else: s["상태"] = "요청 없음(끝났는데 결과 없음 — 처리기가 재시도·판단필요)"
            if s["상태"] in ("끝", "검사 걸림") or s["상태"].startswith("남음"): s["예상끝"] = None; continue
            if nxt is None: nxt = f"{row['조각']} {s['단계']}"
            dep = max([ends.get(x, now) for x in ([y["이름"] for y in row["단계"] if y is not s and row["단계"].index(y) < row["단계"].index(s)])] or [now])
            start = max(lane_t[s["줄"]], dep); fin = start + float(s["예상초"]); lane_t[s["줄"]] = fin
            ends[s["이름"]] = fin; s["예상끝"] = now_s(fin)
        row["예상끝"] = max([ends.get(s["이름"], 0) for s in row["단계"]] or [0])
        rest = any(s["상태"].startswith("남음") or s["상태"] == "검사 걸림" for s in row["단계"])
        row["예상끝"] = now_s(row["예상끝"]) if row["예상끝"] else ("남음" if rest else "끝")   # 남음: 조립은 되지만 미달·대기 층이 남은 조각(끝으로 안 셈)
    left = [r for r in J["조각"] if r["예상끝"] not in ("끝", "남음")]
    rest_n = sum(1 for r in J["조각"] if any(x.get("상태", "").startswith("남음") for x in r["단계"])); done_n = sum(1 for r in J["조각"] if r["예상끝"] == "끝")
    J["갱신"] = now_s(now)
    tail = f" · 남음 {rest_n}개(미달·대기 층)" if rest_n else ""
    J["한줄"] = (f"공정표 {J['표']}: 조각 {len(J['조각'])}개 중 {done_n}개 끝{tail} · 다음 {nxt} · 마지막 조각 {left[-1]['조각']} 끝 예상 {left[-1]['예상끝'][5:16]}"
                if left else (f"공정표 {J['표']}: 조각 {len(J['조각'])}개 중 {done_n}개 끝{tail} — 도는 단계 없음" if rest_n else f"공정표 {J['표']}: 조각 {len(J['조각'])}개 모두 끝"))
    return J


def write(J):
    CG._dump(R("기록", "공정표.json"), J)
    L = [f"# 1화 공정표 {J['표']}", "", f"세운 때 {J['세운때']} · 갱신 {J.get('갱신')}", "", J.get("한줄", ""), "",
         "| 조각 | 단계 | 줄 | 예상(분) | 상태 | 끝 예상 |", "|---|---|---|---:|---|---|"]
    for r in J["조각"]:
        for s in r["단계"]:
            L.append(f"| {r['조각']} | {s['단계']}{(' ' + s['장소']) if s.get('장소') else ''} | {s['줄']} | {float(s['예상초']) / 60:.1f} | {s.get('상태', '-')} | {(s.get('예상끝') or '-')[5:16]} |")
        L.append(f"| {r['조각']} | 조각 끝 | | | | {str(r.get('예상끝'))[5:16]} |")
    with open(R("기록", "공정표.md"), "w", encoding="utf-8") as f: f.write("\n".join(L) + "\n")


def cmd_set(sel):
    J, reqs = build(sel)
    rq = R("요청"); os.makedirs(rq, exist_ok=True); have = {n for n, _ in CG.pending_requests()}; t = time.time(); put = []
    for i, (n, b) in enumerate(reqs):
        if n in have or os.path.exists(os.path.join(rq, n + ".json")): continue
        p = os.path.join(rq, n + ".json"); tmp = p + ".쓰는중"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(b, f, ensure_ascii=False)
        os.replace(tmp, p); os.utime(p, (t + i, t + i)); put.append(n)
    refresh(J); write(J)
    log(f"공정표 {J['표']}: 조각 {len(J['조각'])}개 · 요청 {len(put)}개 미리 줄 세움 — {J['한줄']}"); return 0


def cmd_status():
    J = CG._load(R("기록", "공정표.json"))
    if not J: print("공정표 없음"); return 0
    refresh(J); write(J); print(J["한줄"]); return 0


def one_line():
    """감독요약용 한 줄(자원순찰이 부름). 공정표가 없으면 None."""
    J = CG._load(R("기록", "공정표.json"))
    if not J: return None
    try:
        with Lock(): refresh(J); write(J)
    except CG.Busy: pass
    return J.get("한줄")


# ───────────────────────── 자체 검사 ─────────────────────────
def selftest():
    import tempfile, shutil
    sys.path.insert(0, CODE); import lanes as LN
    bad = []
    def must(c, m): print(("통과 " if c else "실패 ") + m, flush=True); c or bad.append(m)
    d = tempfile.mkdtemp(prefix="공정표_"); old = dict(os.environ); os.environ["JJ_ART"] = d
    try:
        cut = lambda c, g, kind, grade, t0, ln: {"컷": c, "갈래": kind, "그림": g, "등급": grade, "시작초": t0, "길이초": ln, "카메라": {"종류": "고정"}}
        cuts = [cut("02-4", "k02d", "오프닝", "조정", 0.0, 2.0), cut("03-1", "k03a", "정경", "다시 그리기", 2.0, 3.0), cut("03-4", "k03d", "감정", "다시 그리기", 5.0, 3.0),
                cut("04-1", "k04a", "정경", "다시 그리기", 8.0, 3.0), cut("04-2", "k04b", "대사", "통과", 11.0, 3.0), cut("05-1", "k05a", "대사", "통과", 14.0, 2.0)]
        CG._dump(os.path.join(d, "시사", "s01L_시사_컷표.json"), {"화": "s01L", "총초": 16.0, "컷": cuts, "자막": [], "효과음": [{"이름": "x", "초": 0}] * 10, "검수": {}})
        gp = os.path.join(d, "구성.json"); os.environ["JJ_컷그리기_구성"] = gp
        CG._dump(gp, {"그림": {"k03a": {"장소": "부동산앞"}, "k03d": {"장소": "부동산앞"}, "k04a": {"장소": "아파트앞"}}})
        CG._dump(os.path.join(d, "점검", "검수_s01L_컷별.json"), {"컷": {"k03a": {"등급": "다시 그리기", "대상": "배경만"}, "k03d": {"등급": "다시 그리기", "대상": "둘 다"},
                                                                       "k04a": {"등급": "다시 그리기", "대상": "배경만"}}})
        CG._dump(os.path.join(d, "세트", "s01L_부동산앞.json"), {"시간대": ["낮"], "컷카메라": {"k03a": {}, "k03d": {}}})
        CG._dump(os.path.join(d, "세트", "s01L_아파트앞.json"), {"시간대": ["밤"], "컷카메라": {"k04a": {}}})
        must(cmd_set([]) == 0, "세우기")
        rq = os.path.join(d, "요청"); names = sorted((os.path.getmtime(f), os.path.basename(f)[:-5]) for f in glob.glob(os.path.join(rq, "*.json")))
        order = [n for _, n in names]
        must(order == ["5_공정03_1뼈대첫장_부동산앞", "5_공정03_2뼈대전체_부동산앞", "5_공정03_3그리기", "5_공정03_4조립",
                       "5_공정04_1뼈대첫장_아파트앞", "5_공정04_2뼈대전체_아파트앞", "5_공정04_3그리기", "5_공정04_4조립", "5_공정05_4조립"], f"조각 03 → 04 → 05 모든 단계를 미리 줄 세움 {order}")
        J = lambda n: json.load(open(os.path.join(rq, n + ".json"), encoding="utf-8"))
        must(J("5_공정03_3그리기")["인자"] == ["시작", "--컷", "03-1", "--끝컷", "03-4", "--이음"] and J("5_공정04_2뼈대전체_아파트앞")["인자"] == ["아파트앞", "밤", "--전체", "--이음끔"],
             "그리기는 조각 컷 범위 · 뼈대는 세트 시간대 · 공정표 요청은 자동 이음 끔")
        must(not LN.prereq(J("5_공정03_3그리기"), d)[0] and not LN.prereq(J("5_공정03_2뼈대전체_부동산앞"), d)[0] and LN.prereq(J("5_공정03_1뼈대첫장_부동산앞"), d)[0],
             "앞 단계 결과가 없으면 준비 안 됨(이른 실행 없음) · 첫 단계는 바로 준비됨")
        must(LN.rank("5_공정03_3그리기", J("5_공정03_3그리기")) == 1 and LN.rank("9_컷그리기판정_x_1", {"작업": "실행", "파일": "컷그리기요청", "인자": ["판정"]}) == 0
             and LN.rank("상비_표정", {"작업": "그리기", "회차": "상비1201_표정"}) == 3 and LN.rank("a", {"작업": "인물학습밤"}) == 4, "줄 우선순위: 새치기 0 > 공정표 1 > 보조 3 > 곁가지 4")
        J0 = json.load(open(os.path.join(d, "기록", "공정표.json"), encoding="utf-8"))
        s03 = J0["조각"][0]["단계"]; s04 = J0["조각"][1]["단계"]
        must(abs(s03[0]["예상초"] - 345) < 1 and abs(s03[1]["예상초"] - 565 / 8 * 2) < 1 and s03[2]["층"] == 3, "예상 시간: 뼈대 첫 장 345초 · 뼈대 컷당 70.6초 · 그릴 층 3")
        must(s04[0]["예상끝"] < J0["조각"][1]["예상끝"] and J0["조각"][0]["예상끝"] <= J0["조각"][1]["예상끝"] and "끝 예상" in J0["한줄"], f"조각별 끝 예상 · 한 줄 {J0['한줄']}")
        # 결과 파일이 생기면 준비됨 → 상태 끝
        CG._dump(os.path.join(d, "입체", "뼈대시험", "부동산앞_낮", "뼈대", "합격판정.json"), {"통과": True})
        must(LN.prereq(J("5_공정03_2뼈대전체_부동산앞"), d)[0], "뼈대 첫 장 합격판정이 생기면 뼈대 전체가 준비됨")
        CG._dump(os.path.join(d, "입체", "뼈대시험", "부동산앞_낮", "시험기록.json"), {"전체": {"컷": []}})
        must(LN.prereq(J("5_공정03_3그리기"), d)[0], "뼈대 전체 기록이 생기면 그리기가 준비됨")
        os.remove(os.path.join(rq, "5_공정03_1뼈대첫장_부동산앞.json")); os.remove(os.path.join(rq, "5_공정03_2뼈대전체_부동산앞.json"))
        cmd_status(); J1 = json.load(open(os.path.join(d, "기록", "공정표.json"), encoding="utf-8"))
        must([s["상태"] for s in J1["조각"][0]["단계"]][:3] == ["끝", "끝", "줄 섬"], f"상태 갱신 {[s['상태'] for s in J1['조각'][0]['단계']]}")
        must(cmd_set([]) == 0 and len(glob.glob(os.path.join(rq, "*.json"))) == 7, "다시 세워도 이미 선 요청은 겹쳐 넣지 않음")
        must(os.path.exists(os.path.join(d, "기록", "공정표.md")) and one_line().startswith("공정표"), "공정표.md · 감독요약 한 줄")
        # 정6(2026-12-02): 조각끝이 생겨도 미달·대기 층이 남으면 「남음」, 모두 통과여야 「끝」
        ce = os.path.join(d, "기록", "컷그리기", "조각끝_03.json")
        CG._dump(ce, {"묶음": "x", "통과층": 2, "미달층": 1, "눈검수대기층": 0, "보류층": 0, "안그려짐층": 0, "못그린컷": [], "남음": 1})
        cmd_status(); J2 = json.load(open(os.path.join(d, "기록", "공정표.json"), encoding="utf-8")); g2 = next(x for x in J2["조각"][0]["단계"] if x["단계"] == "그리기")
        must(g2["상태"].startswith("남음") and "미달층 1" in g2["상태"] and "남음" in J2["한줄"] and "0개 끝" in J2["한줄"], f"미달 층이 남으면 그리기 「남음」·끝으로 안 셈 ({g2['상태']} / {J2['한줄']})")
        CG._dump(ce, {"묶음": "x", "통과층": 3, "남음": 0})
        cmd_status(); J3 = json.load(open(os.path.join(d, "기록", "공정표.json"), encoding="utf-8"))
        must(next(x for x in J3["조각"][0]["단계"] if x["단계"] == "그리기")["상태"] == "끝", "모든 층 통과(남음 0)일 때만 그리기 「끝」")
        CG._dump(ce, {"묶음": "x", "통과층": 3})
        cmd_status(); J4 = json.load(open(os.path.join(d, "기록", "공정표.json"), encoding="utf-8"))
        must(next(x for x in J4["조각"][0]["단계"] if x["단계"] == "그리기")["상태"].startswith("남음"), "층 셈이 없는 옛 표시는 끝으로 안 셈")
    except Exception:
        import traceback; traceback.print_exc(); bad.append("오류")
    finally:
        os.environ.clear(); os.environ.update(old); shutil.rmtree(d, ignore_errors=True)
    print("시험", "전부 통과" if not bad else f"실패 {len(bad)}: {bad}"); return 1 if bad else 0


def main(a):
    a = list(a); c = a[0] if a else "상태"
    if c == "자체검사": return selftest()
    try:
        with Lock():
            if c == "세우기": return cmd_set([x for x in a[1:] if not x.startswith("--")])
            if c == "상태": return cmd_status()
    except CG.Busy as e: log(f"{c}: {e} — 건너뜀"); return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
