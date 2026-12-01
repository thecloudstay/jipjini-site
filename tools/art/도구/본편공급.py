# -*- coding: utf-8 -*-
r"""본편 공급 — 1화가 완성될 때까지 「공정에 필요한 다음 일감」을 공정 순서대로 끊김 없이 요청 줄에 넣는다(2026-12-02 기술 감독).

  pythonw 본편공급.py            ← 한 번 보고 끝남(자원순찰 감시가 30초마다 부름 — 상비 공급보다 먼저)
  python  본편공급.py 상태       ← 지금 예정표(장면별 단계·다음 일감·막힌 까닭)
  python  본편공급.py 자체검사   ← 임시 폴더로 흉내(대표 컴퓨터 폴더·그림 프로그램 없이)

까닭(2026-12-02 대표 지적 「본편 공정률이 우선이라고 했는데 예정표 없이 그때그때 하는구나」)
  공정우선순위.py 는 컷마다 등급·차례를 계산해 두었지만, 그것을 읽고 다음 본편 요청을 넣는 쪽이 없어 감독이 그때그때 손으로 넣었다.
  상비 공급(standby_feed.py)은 「노는 시간 메우기」라 본편 공정을 밀지 못한다. 이 프로그램이 뿌리 자리 — 컷표·검수표·합격장부·결과 파일을
  매번 다시 읽어 「지금 1화가 어느 단계에서 멈춰 있나(다음 병목)」를 가려내고, 그 단계에 맞는 일감 하나를 넣는다.

공정 단계(상태 기계 — 매번 처음부터 다시 판정, 기억에 기대지 않음)
  ① 그리기    등급 「다시 그리기」인 컷의 층(배경·배우)이 합격장부(기록\컷그리기\합격장부.json)에 없음
               → 컷그리기요청 시작 --컷 <첫> --끝컷 <끝>(그 컷이 든 장면 범위, 「교체 예정」 컷은 범위 밖). 그림 줄.
               컷그리기가 묶음 안에서 그리기 → 판정(선따름·그림결함검사) → 미달 한 번 다시 → 합격장부까지 한다.
  ② 검사      컷그리기 묶음이 「첫그림·그리기·다시」 단계인데 기다리는 요청이 하나도 없고 30분 넘게 상태가 안 바뀜(판정 요청을 잃음)
               → 컷그리기요청 판정 <묶음> 첫장|1|2. 눈 검수 답·결함검사 보류를 기다리는 묶음은 사람 몫 → 판단필요에 한 번 올림.
  ③ 재작업    묶음이 끝났는데도 합격 못 한 층이 남은 장면 → 같은 범위를 「--씨앗더 <차수>」로 다시(씨앗이 고정이라 그대로 다시 넣으면
               같은 미달 그림이 또 나옴 — 원인 자리). 3번 넣어도 안 되면 멈추고 판단필요(마지막 묶음의 걸림 까닭을 같이 적음).
  ④ 조정      등급 「조정」 컷이 조정본 요약(결과\<화>_조정본\조정적용_요약.json)에 없음 → 조정적용 첫장 → (첫장 통과) 돌기. 그림 줄.
               첫장이 걸리면 돌기를 넣지 않고 판단필요.
  ⑤ 조각 조립 본편 장면(갈고리·오프닝 제외)에서 자동으로 할 일(①~④)이 끝났고, 그 장면의 새 그림(합격 층·조정본)이
               조각 영상(결과\s01L_조각\s01L_조각<장면>_컷목록.json)보다 새것 → 시사조립 조각 <장면>. 계산 줄.
               (조각조립 전용 프로그램은 없음 — 시사조립.py 「조각」이 그 일. 붙임그림.py 는 검수용 모음 한 장이라 조립 단계가 아님)
  ⑥ 최종 조립 1화 모든 컷에서 자동으로 할 일이 끝났고(남은 것은 교체 예정·판단필요뿐), 새 그림·컷표가 시사 영상
               (결과\s01L_시사용\s01L_시사용*_컷목록.json)보다 새것 → 시사조립 돌기 s01L(자체검사 → 첫 12초 → 전체). 계산 줄.
  ⑦ 시사 검사 최종 컷목록을 읽어 구분별 컷 수(새층·조정·정지대체·교체 예정 등)와 걸림을 예정표 「완성도」에 적음. 걸림이면 판단필요.
  「교체 예정」 컷은 인물 설정 교체(선행 작업)가 끝나지 않았다는 뜻 — 건너뛰고 예정표에 「교체 대기」로만 남김.

넣는 규칙
  - 줄마다 한 번에 하나(그림 줄 하나 · 계산 줄 하나). 그 줄에 지금 돌 수 있는 본 작업 요청이 있거나 본 작업이 돌면 넣지 않음.
    도는 일이 보조(상비_)면 넣는다 — 처리기가 보조를 선점(끝내고 상비 줄로 되돌림)하고 본편을 먼저 돌림(본편이 상비보다 항상 먼저).
  - 같은 일 겹침 막기: 기다리거나 도는 요청(요청\*.json · 진행중.json · 줄\*.json)이 같은 컷 범위를 덮으면(공정표가 미리 세운 요청 포함),
    컷그리기 묶음이 진행 중이면(기록\컷그리기\지금.json), 그 장소의 뼈대시험이 기다리거나 돌면, 같은 요청이 30분 안에 끝났으면 넣지 않음.
  - 같은 일은 3번까지(장부 기록\본편공급\상태.json). 넘으면 멈추고 기록\공정_판단필요.json(감독요약 판단필요)에 한 번 올림.
    컷표·검수표가 바뀌어 그 일의 조건이 달라지면 횟수를 새로 셈.
  - 넣기 전 점검: 「실행」 인자 글자·개수(처리기 규칙과 같음), 도구 파일 있음, 컷 범위가 컷표에 있음. 「그리기」 요청이면 주문서점검.py 로
    주문서를 재고 오류가 있으면 넣지 않음. (컷그리기요청은 주문서를 실행 때 스스로 만든다 — 그 주문서 점검은 컷그리기 쪽 몫)
  - 감시 프로그램(art_jobs)이 멈춰 있으면(감시중.json 10분 넘게 안 바뀜) 넣지 않음. 본 줄이 비었는지 두 번 봄(틈 10초).
내는 것: 기록\본편공급\예정표.json·예정표.md(장면별 단계·다음 일감·막힌 까닭·완성도 — 바뀔 때만 씀) · 기록\본편공급.txt(넣은 일·바뀐 결과)
잠금: 기록\본편공급.lock(10분 지나거나 띄운 프로세스가 죽었으면 죽은 잠금). 창 없음 — 자식 프로세스를 띄우지 않는다.
인증 키·비밀값은 다루지 않는다.
"""
import glob, hashlib, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
for _p in (HERE, CODE):
    if _p not in sys.path: sys.path.insert(0, _p)
try: import lanes as LN
except Exception: LN = None
try: import standby_feed as SF
except Exception: SF = None
try: import 공정우선순위 as GS
except Exception: GS = None
try: import 주문서점검 as JC
except Exception: JC = None

ART = os.environ.get("JJ_ART", r"D:\art_train")
EP = "s01L"
MAX_TRY = 3              # 같은 일을 이만큼 넣어도 안 끝나면 판단필요
COOL = 1800              # 같은 일을 넣은(또는 끝난) 뒤 이 초 안에는 다시 넣지 않음
STUCK = 1800             # 컷그리기 묶음 상태가 이 초 넘게 안 바뀌고 기다리는 요청도 없으면 판정을 다시 넣음
SETTLE = 10
LOCK_STALE = 600
WATCH_STALE = 600
PREFIX = "4_본편_"
SKIP = ("진행중.json", "감시중.json")
AUX = "상비_"
SAFE = re.compile(r"^[0-9A-Za-z가-힣_\-]{1,40}$")           # art_jobs.SAFE 와 같음
NUM = re.compile(r"^-?\d{1,6}(\.\d{1,6})?$")                  # art_jobs.NUM 과 같음
ARG_MAX = 8
STAGE_NAME = {"그리기": "① 그리기", "검사": "② 검사", "재작업": "③ 재작업", "조정": "④ 조정", "조각": "⑤ 조각 조립", "최종": "⑥ 최종 조립"}


# ───────────────────────── 바탕 ─────────────────────────
def paths(art=None, guseong=None):
    a = art or ART; rec = os.path.join(a, "기록"); req = os.path.join(a, "요청"); me = os.path.join(rec, "본편공급")
    return {"art": a, "req": req, "rec": rec, "me": me, "running": os.path.join(req, "진행중.json"), "watch": os.path.join(req, "감시중.json"),
            "jlock": os.path.join(req, "기록", "잠금.lock"), "done": os.path.join(req, "기록", "끝난작업.jsonl"), "orders": os.path.join(a, "주문"),
            "state": os.path.join(me, "상태.json"), "plan": os.path.join(me, "예정표.json"), "plan_md": os.path.join(me, "예정표.md"),
            "log": os.path.join(rec, "본편공급.txt"), "lock": os.path.join(rec, "본편공급.lock"), "judge": os.path.join(rec, "공정_판단필요.json"),
            "cuts": os.path.join(a, "시사", f"{EP}_시사_컷표.json"), "review": os.path.join(a, "점검", f"검수_{EP}_컷별.json"),
            "guseong": guseong or (GS.GUSEONG if GS is not None else os.path.join(HERE, "공정우선순위_구성.json")),
            "cg": os.path.join(rec, "컷그리기"), "book": os.path.join(rec, "컷그리기", "합격장부.json"),
            "eyes": os.path.join(rec, "컷그리기", "눈검수대기층.json"), "cg_now": os.path.join(rec, "컷그리기", "지금.json"),
            "adj": os.path.join(a, "결과", f"{EP}_조정본"), "piece": os.path.join(a, "결과", f"{EP}_조각"), "final": os.path.join(a, "결과", f"{EP}_시사용")}


def _now(): return time.strftime("%Y-%m-%d %H:%M:%S")


def _jload(p, d=None):
    try:
        with open(p, encoding="utf-8-sig") as f: return json.load(f)
    except Exception: return d


def _dump(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True); tmp = p + ".쓰는중"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def _append(p, line):
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "a", encoding="utf-8") as f: f.write(_now() + " " + line + "\n")
        if os.path.getsize(p) > 400_000:
            with open(p, encoding="utf-8", errors="replace") as f: ls = f.read().splitlines()[-2000:]
            with open(p, "w", encoding="utf-8") as f: f.write("\n".join(ls) + "\n")
    except Exception: pass


def _mt(p):
    try: return os.path.getmtime(p)
    except OSError: return 0.0


def _fp(x): return hashlib.md5(json.dumps(x, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:10]


def scene_of(cut): return str(cut).split("-")[0]


def cut_order(cuts):
    """공정우선순위.cut_order 와 같은 차례(03-1 이 0번, 갈고리·오프닝은 맨 뒤, 그림 없는 카드는 뺌)."""
    if GS is not None: return GS.cut_order(cuts)
    cs = [c for c in cuts if c.get("그림")]
    last_op = max([i for i, c in enumerate(cs) if c.get("갈래") == "오프닝"], default=-1)
    return cs[last_op + 1:] + cs[:last_op + 1]


def main_scenes(cuts):
    """조각 조립 대상 장면(마지막 오프닝 컷 뒤 — 시사조립.main_cuts 와 같은 경계)."""
    last_op = max([i for i, c in enumerate(cuts) if c.get("갈래") == "오프닝"], default=-1)
    out = []
    for c in cuts[last_op + 1:]:
        if c.get("그림") and scene_of(c["컷"]) not in out: out.append(scene_of(c["컷"]))
    return out


# ───────────────────────── 줄 읽기 ─────────────────────────
def pending(P):
    """기다리는 요청과 도는 요청 → [(이름, 본문, 도는중)]."""
    out = []
    for f in sorted(glob.glob(os.path.join(P["req"], "*.json"))):
        if os.path.basename(f) in SKIP: continue
        j = _jload(f)
        if isinstance(j, dict) and j.get("작업"): out.append((os.path.basename(f)[:-5], j, False))
    for f in [P["running"]] + sorted(glob.glob(os.path.join(P["req"], "줄", "*.json"))):
        r = _jload(f)
        if isinstance(r, dict) and isinstance(r.get("요청"), dict): out.append((str(r.get("이름") or ""), r["요청"], True))
    return out


def lane_of(j):
    if LN is not None: return LN.lane_of(j)[0]
    return "계산" if (j or {}).get("파일") == "시사조립" else "그림"


def runnable_names(P):
    """지금 돌 수 있는 기다리는 요청 이름(공정표가 「준비됨」을 기다리는 요청·「뒤에」로 기다리는 요청은 뺌 — 상비 공급과 같은 판정)."""
    if SF is not None:
        try: return {f[:-5] for f in SF.main_runnable(SF.paths(P["art"]))}
        except Exception: pass
    return {n for n, _, run in pending(P) if not run}


def lane_busy(P, lane, now=None):
    """그 줄이 본 작업으로 바쁜가 → (바쁨, 까닭). 보조(상비_)는 바쁨으로 안 셈(본편이 선점)."""
    now = time.time() if now is None else now
    ok = runnable_names(P)
    for n, j, run in pending(P):
        if n.startswith(AUX) or lane_of(j) != lane: continue
        if run: return True, f"{lane} 줄에서 본 작업 {n} 이 도는 중"
        if n in ok: return True, f"{lane} 줄에 본 작업 요청 {n} 이 기다림"
    if now - _mt(P["jlock"]) < 120: return True, "처리기가 요청을 집는 중(잠금)"
    return False, ""


def watch_age(P, now=None):
    t = _mt(P["watch"])
    return None if not t else (time.time() if now is None else now) - t


def _cg_cmd(j):
    a = [str(x) for x in (j.get("인자") or [])]
    return (a[0] if a and not a[0].startswith("--") else "시작"), a


def _arg(a, k):
    return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else None


def covered(pend, ids, cut):
    """기다리거나 도는 컷그리기 요청이 이 컷을 덮나 → 요청 이름 또는 None."""
    if cut not in ids: return None
    i = ids.index(cut)
    for n, j, _ in pend:
        if j.get("작업") != "실행" or j.get("파일") != "컷그리기요청": continue
        cmd, a = _cg_cmd(j)
        if cmd == "판정": return n
        if cmd not in ("시작",): continue
        s0, s1 = _arg(a, "--컷"), _arg(a, "--끝컷")
        i0 = ids.index(s0) if s0 in ids else 0; i1 = ids.index(s1) if s1 in ids else len(ids) - 1
        if i0 <= i <= i1: return n
    return None


def recent_done(P, body, now=None, within=COOL):
    """같은 요청(작업·파일·인자)이 within 초 안에 끝났나 → 끝난 때 글 또는 None."""
    now = time.time() if now is None else now
    try:
        with open(P["done"], encoding="utf-8", errors="replace") as f: lines = f.read().splitlines()[-300:]
    except Exception: return None
    for ln in reversed(lines):
        try: r = json.loads(ln)
        except Exception: continue
        q = r.get("요청") or {}
        if q.get("작업") == body.get("작업") and q.get("파일") == body.get("파일") and [str(x) for x in q.get("인자") or []] == [str(x) for x in body.get("인자") or []]:
            try: t = time.mktime(time.strptime(str(r.get("끝난때")), "%Y-%m-%d %H:%M:%S"))
            except Exception: continue
            if now - t < within: return str(r.get("끝난때"))
    return None


# ───────────────────────── 공정 상태 읽기 ─────────────────────────
def _book_file(P, v):
    p = str((v or {}).get("그림") or "")
    return p if os.path.isabs(p) else os.path.join(P["art"], p)


def load(P):
    """컷표·구성·검수표·합격장부 → 공정 판정에 쓰는 자료."""
    cp = P["cuts"] if os.path.exists(P["cuts"]) else (GS.default_cuts(P["art"]) if GS is not None else P["cuts"])
    ct = _jload(cp)
    if not isinstance(ct, dict) or not ct.get("컷"): raise RuntimeError(f"컷표를 읽을 수 없음: {cp}")
    G = _jload(P["guseong"], {}) or {}
    rv = {k: v for k, v in ((_jload(P["review"], {}) or {}).get("컷") or {}).items()}
    book = _jload(P["book"], {}) or {}
    eyes = {k: v for k, v in (_jload(P["eyes"], {}) or {}).items() if time.time() - float((v or {}).get("초") or 0) < 24 * 3600}
    return {"컷표경로": cp, "컷표": ct, "구성": G, "검수": rv, "장부": book, "눈": eyes}


def grade_of(D, c):
    """컷그리기요청.plan 과 같은 규칙: 검수표 → 구성 안 검수 → 컷표 등급."""
    g = ((D["구성"].get("그림") or {}).get(c["그림"]) or {})
    rv = D["검수"].get(c["그림"]) or g.get("검수") or {}
    return rv.get("등급") or c.get("등급"), rv.get("대상"), str(rv.get("다시그리기") or "")


def layers_of(tgt):
    return (["배경"] if tgt in ("배경만", "둘 다", None, "모름") else []) + (["배우"] if tgt in ("인물만", "둘 다", None, "모름") else [])


def adj_state(P):
    """조정적용 결과 → (요약에 든 그림 집합 또는 None, 첫장 상태 「통과」·「걸림 …」·None)."""
    s = _jload(os.path.join(P["adj"], "조정적용_요약.json"))
    done = {str(r.get("id")) for r in (s.get("컷") or [])} if isinstance(s, dict) else None
    f = _jload(os.path.join(P["adj"], "조정적용_첫장.json")); first = None
    if isinstance(f, dict):
        made = [r for r in f.get("컷") or [] if r.get("결과")]
        if made and not any(r.get("걸림") for r in made): first = "통과"
        elif made: first = "걸림 " + "; ".join(x for r in made for x in r.get("걸림") or [])[:120]
        else: first = "걸림 만든 그림 없음: " + "; ".join(x for r in f.get("컷") or [] for x in r.get("걸림") or [])[:100]
    return done, first


def batch(P):
    """진행 중인 컷그리기 묶음 → 상태 dict(「_묶음」·「_고친때」 덧붙임) 또는 None."""
    cur = _jload(P["cg_now"])
    if not isinstance(cur, dict) or not cur.get("묶음"): return None
    sp = os.path.join(P["cg"], str(cur["묶음"]), "상태.json"); st = _jload(sp)
    if not isinstance(st, dict) or st.get("단계") == "끝": return None
    return dict(st, _묶음=str(cur["묶음"]), _고친때=_mt(sp))


def stamp_of(P, D, pics, adj_done):
    """그림들의 새 결과(합격 층·조정본) 가운데 가장 늦은 수정 시각(없으면 0)."""
    t = 0.0
    for k, v in D["장부"].items():
        if k.split("|")[0] in pics: t = max(t, _mt(_book_file(P, v)))
    for pic in pics:
        if adj_done and pic in adj_done: t = max(t, _mt(os.path.join(P["adj"], pic + ".png")))
    return t


# ───────────────────────── 판정(상태 기계) ─────────────────────────
def evaluate(P, now=None):
    """지금 공정 상태 → 예정표 dict. 「할일」 = 줄별 넣을 후보(차례대로) [(줄, 단계, 열쇠, 지문, 요청 이름, 본문, 까닭)]."""
    now = time.time() if now is None else now
    D = load(P); ct = D["컷표"]; order = cut_order(ct["컷"]); ids = [c["컷"] for c in order]
    pend = pending(P); st_led = (_jload(P["state"], {}) or {}).get("장부") or {}
    adj_done, adj_first = adj_state(P)
    B = batch(P)
    rows = []
    for i, c in enumerate(order):
        grade, tgt, txt = grade_of(D, c); pic = c["그림"]; g = (D["구성"].get("그림") or {}).get(pic)
        r = {"차례": i, "컷": c["컷"], "장면": scene_of(c["컷"]), "그림": pic, "등급": grade, "상태": "", "까닭": ""}
        if grade in (None, "통과"): r["상태"] = "끝"
        elif grade == "교체 예정": r.update(상태="교체 대기", 까닭="인물 설정 교체(선행 작업)가 끝나야 함 — 건너뜀")
        elif grade == "조정":
            if adj_done is not None and pic in adj_done: r["상태"] = "끝"
            else: r.update(상태="조정", 까닭="조정본 없음")
        elif grade == "다시 그리기":
            if g is None: r.update(상태="막힘", 까닭="구성에 없는 그림(장소·인물 모름) — 저장소에서 공정우선순위.py 구성 다시")
            else:
                want = layers_of(tgt)
                if "배우" in want and "배치인물" in g and not (g.get("배치인물") or g.get("얼굴")):
                    want = [L for L in want if L != "배우"]   # 고침 2026-12-02(13-2): 구성에 인물이 없는 컷엔 배우 층이 없다 — 컷그리기요청.plan 과 같은 기준(어긋나면 재작업을 헛되이 되풀이)
                left = [L for L in want if not (f"{pic}|{L}" in D["장부"] and os.path.exists(_book_file(P, D["장부"][f"{pic}|{L}"])))]
                ew = [L for L in left if f"{pic}|{L}" in D["눈"]]
                left = [L for L in left if L not in ew]
                r["남은층"] = left; r["장소"] = g.get("장소")
                if left: r.update(상태="그리기", 까닭="남은 층 " + "·".join(left) + (f" · 검수 지시: {txt[:60]}" if txt else ""))
                elif ew: r.update(상태="사람", 까닭="눈 검수 답 기다림(" + "·".join(ew) + ")")
                else: r["상태"] = "끝"
        else: r.update(상태="막힘", 까닭=f"모르는 등급 「{grade}」")
        rows.append(r)

    todo = {"그림": [], "계산": []}; notes = []

    # ② 검사: 묶음이 판정 요청을 잃고 멈춤
    if B is not None:
        bid = B["_묶음"]; R = str(B.get("회차") or "")
        mine = [n for n, j, _ in pend if (j.get("파일") == "컷그리기요청" and bid in [str(x) for x in j.get("인자") or []]) or (R and str(j.get("회차") or "") == R)]
        human = [k for k, x in (B.get("그림") or {}).items() if isinstance(x, dict) and (x.get("눈검수") == "대기" or x.get("보류"))]
        which = {"첫그림": "첫장", "그리기": "1", "다시": "2"}.get(B.get("단계"))
        if mine: notes.append(f"컷그리기 묶음 {bid}({B.get('단계')}) 진행 중 — 요청 {len(mine)}개가 기다리거나 도는 중")
        elif human: notes.append(f"컷그리기 묶음 {bid}: 사람 답 기다림(눈 검수·결함검사 보류 {len(human)}장)"); flag(P, f"묶음 {bid} 사람 답 기다림 — 눈 검수 답을 쓰고 판정 요청을 넣을 것: " + ", ".join(human[:4]), f"본편공급_사람_{bid}")
        elif which and now - B["_고친때"] > STUCK:
            body = {"작업": "실행", "파일": "컷그리기요청", "인자": ["판정", bid, which]}
            todo["그림"].append(("그림", "검사", f"검사|{bid}|{B.get('단계')}", _fp([bid, B.get("단계")]), f"{PREFIX}검사_{bid}_{which}"[:60], body,
                                 f"묶음 {bid} 이 「{B.get('단계')}」 단계에서 {int((now - B['_고친때']) / 60)}분째 멈춤·기다리는 요청 없음 — 판정 다시"))
        else: notes.append(f"컷그리기 묶음 {bid}({B.get('단계')}) 진행 중")
        for r in rows:
            if r["상태"] == "그리기": r["상태"], r["까닭"] = "그리는 중", f"묶음 {bid} 진행 중 — " + r["까닭"]

    # ① 그리기 · ③ 재작업 (컷 차례대로, 장면 범위로 묶음)
    seen_rng = set()
    for r in rows:
        if r["상태"] != "그리기": continue
        sc = r["장면"]; idx = [k for k, x in enumerate(rows) if x["장면"] == sc]; p = idx.index(r["차례"])
        lo = hi = p
        while lo - 1 >= 0 and rows[idx[lo - 1]]["상태"] != "교체 대기": lo -= 1
        while hi + 1 < len(idx) and rows[idx[hi + 1]]["상태"] != "교체 대기": hi += 1
        if idx[hi] - idx[lo] != hi - lo: lo = hi = p                     # 장면 컷이 차례에서 떨어져 있으면 그 컷 하나만
        a, b = rows[idx[lo]]["컷"], rows[idx[hi]]["컷"]
        if (a, b) in seen_rng: continue
        seen_rng.add((a, b))
        rng = [rows[k] for k in range(idx[lo], idx[hi] + 1)]
        cov = next((covered(pend, ids, x["컷"]) for x in rng if covered(pend, ids, x["컷"])), None)
        if cov:
            for x in rng:
                if x["상태"] == "그리기": x["상태"], x["까닭"] = "그리는 중", f"요청 {cov} 가 덮음"
            continue
        places = {x.get("장소") for x in rng if x["상태"] == "그리기" and x.get("장소")}
        rig = next((n for n, j, _ in pend if j.get("파일") == "뼈대시험" and str((j.get("인자") or [""])[0]) in places), None)
        if rig:
            for x in rng:
                if x["상태"] == "그리기": x["상태"], x["까닭"] = "뼈대 기다림", f"뼈대시험 {rig} 가 끝나야 그림"
            continue
        key = f"그리기|{a}|{b}"; led = st_led.get(key) or {}
        fp = _fp([(x["컷"], x["등급"]) for x in rng])          # 검수 등급이 바뀌면 횟수를 새로 셈(차수는 계속 늘어 씨앗이 겹치지 않음)
        n_prev = int(led.get("차수") or 0)
        args = ["시작", "--컷", a, "--끝컷", b] + (["--씨앗더", str(n_prev)] if n_prev else [])
        stage = "재작업" if n_prev else "그리기"
        why = f"장면 {sc} {a}~{b}: " + ", ".join(f"{x['컷']}({'·'.join(x.get('남은층') or [])})" for x in rng if x["상태"] == "그리기")
        if n_prev: why += f" — 앞 {n_prev}번 넣었는데 합격 못 한 층이 남음, 씨앗 옮겨 다시" + (f"(앞 묶음 걸림: {led.get('걸림')})" if led.get("걸림") else "")
        todo["그림"].append(("그림", stage, key, fp, f"{PREFIX}{stage}_{a}_{b}", {"작업": "실행", "파일": "컷그리기요청", "인자": args}, why))

    # ④ 조정
    adj_rows = [r for r in rows if r["상태"] == "조정"]
    if adj_rows:
        busy_adj = next((n for n, j, _ in pend if j.get("파일") == "조정적용"), None)
        if busy_adj:
            for r in adj_rows: r["상태"], r["까닭"] = "조정 중", f"요청 {busy_adj}"
        elif adj_first and adj_first.startswith("걸림") and adj_done is None:
            for r in adj_rows: r["상태"], r["까닭"] = "막힘", "조정적용 첫장 " + adj_first
            flag(P, "조정적용 첫장 걸림 — 돌기를 넣지 않음: " + adj_first, "본편공급_조정첫장")
        else:
            mode = "돌기" if adj_first == "통과" else "첫장"
            fp = _fp(sorted(r["그림"] for r in adj_rows))
            todo["그림"].append(("그림", "조정", f"조정|{mode}", fp, f"{PREFIX}조정_{mode}", {"작업": "실행", "파일": "조정적용", "인자": [mode, EP]},
                                 f"조정 {len(adj_rows)}컷(" + ", ".join(r["컷"] for r in adj_rows[:6]) + ")" + (" — 첫장 통과, 나머지 전부" if mode == "돌기" else " — 첫 장 먼저")))
    # 그림 줄 후보 차례: 검사 → 컷 차례(그리기·재작업·조정 섞어 첫 컷 차례가 이른 것부터)
    first_idx = lambda t: 0 if t[1] == "검사" else (min(r["차례"] for r in adj_rows) if t[1] == "조정" else ids.index(t[2].split("|")[1]) + 0.5)
    todo["그림"].sort(key=first_idx)

    # ⑤ 조각 조립 · ⑥ 최종 조립
    ACTIVE = ("그리기", "그리는 중", "조정", "조정 중", "뼈대 기다림")
    assembling = [n for n, j, _ in pend if j.get("파일") == "시사조립"]
    scenes = []
    for sc in [x for i, x in enumerate([r["장면"] for r in rows]) if x not in [r["장면"] for r in rows][:i]]:
        rs = [r for r in rows if r["장면"] == sc]
        st = {"장면": sc, "컷": len(rs), "끝": sum(r["상태"] == "끝" for r in rs), "교체대기": sum(r["상태"] == "교체 대기" for r in rs),
              "막힘": sum(r["상태"] in ("막힘", "사람") for r in rs), "본편": sc in main_scenes(ct["컷"])}
        active = [r for r in rs if r["상태"] in ACTIVE] or ([1] if B is not None and any(r["컷"] in [x.get("컷") for x in B.get("계획") or []] for r in rs) else [])
        if active: st["단계"] = "그리기·조정 진행 — " + ", ".join(sorted({r["상태"] for r in rs if r["상태"] in ACTIVE}))
        elif not st["본편"]: st["단계"] = "자동 일 끝(갈고리·오프닝은 최종 조립에만)"
        else:
            stamp = stamp_of(P, D, {r["그림"] for r in rs}, adj_done)
            pj = os.path.join(P["piece"], f"{EP}_조각{sc}_컷목록.json")
            if not stamp: st["단계"] = "자동 일 끝 · 새 그림 없음(조각 조립 안 함)"
            elif _mt(pj) >= stamp: st["단계"] = "조각 조립 끝"
            elif any([str(x) for x in j.get("인자") or []][:1] == ["조각"] and sc in [str(x) for x in j.get("인자") or []] for n, j, _ in pend if j.get("파일") == "시사조립"):
                st["단계"] = "조각 조립 중"
            else:
                st["단계"] = STAGE_NAME["조각"] + " 대기"
                body = {"작업": "실행", "파일": "시사조립", "인자": ["조각", sc], "줄": "계산", "메모리MB": 4000, "3060MB": 1}
                todo["계산"].append(("계산", "조각", f"조각|{sc}", _fp(round(stamp)), f"{PREFIX}조각조립_{sc}", body,
                                     f"장면 {sc} 자동 일 끝 · 새 그림({time.strftime('%m-%d %H:%M', time.localtime(stamp))})이 조각 영상보다 새것"))
        scenes.append(st)
    all_auto_done = B is None and not any(r["상태"] in ACTIVE for r in rows) and not any(
        j.get("파일") in ("컷그리기요청", "조정적용") for n, j, _ in pend) and not todo["그림"]
    finals = sorted(glob.glob(os.path.join(P["final"], f"{EP}_시사용*_컷목록.json")), key=_mt)
    final_t = _mt(finals[-1]) if finals else 0.0
    stamp_all = max([stamp_of(P, D, {r["그림"] for r in rows}, adj_done), _mt(D["컷표경로"]), _mt(P["review"])])
    epi = {"자동일끝": all_auto_done, "최종영상": finals[-1] if finals else None}
    if all_auto_done:
        if final_t >= stamp_all: epi["단계"] = "⑦ 시사 조립 끝"
        elif assembling: epi["단계"] = "최종 조립 중·조각 조립 중 — 끝나기를 기다림"
        elif todo["계산"]: epi["단계"] = "⑤ 조각 조립 먼저 — 끝나면 ⑥ 최종 조립"
        else:
            epi["단계"] = STAGE_NAME["최종"] + " 대기"
            todo["계산"].append(("계산", "최종", "최종", _fp(round(stamp_all)), f"{PREFIX}최종조립", {"작업": "실행", "파일": "시사조립", "인자": ["돌기", EP]},
                                    "1화 자동 일 모두 끝(남은 것은 교체 예정·판단필요뿐) · 새 그림이 시사 영상보다 새것"))
    else: epi["단계"] = "제작 중"
    if finals:   # ⑦ 시사 검사: 최종 컷목록 → 완성도
        J = _jload(finals[-1], {}) or {}; cs = J.get("컷") or []
        from collections import Counter
        kinds = dict(Counter(str(x.get("구분")) for x in cs if isinstance(x, dict)))
        epi["완성도"] = {"컷": len(cs), "구분별": kinds, "걸림": J.get("걸림") or [], "만든때": time.strftime("%Y-%m-%d %H:%M", time.localtime(final_t))}
        if J.get("걸림"): flag(P, "1화 시사 조립 걸림: " + "; ".join(map(str, J["걸림"]))[:120], "본편공급_시사걸림_" + _fp(J["걸림"]))
    cnt = {}
    for r in rows: cnt[r["상태"]] = cnt.get(r["상태"], 0) + 1
    return {"때": _now(), "컷표": D["컷표경로"], "셈": cnt, "1화": epi, "장면": scenes, "컷": rows, "알림": notes, "할일": todo}


# ───────────────────────── 장부·점검·넣기 ─────────────────────────
def flag(P, msg, key):
    """감독요약 「판단필요」(art_jobs._flag 와 같은 파일·꼴). 같은 열쇠는 한 번만."""
    d = _jload(P["judge"], {"항목": []}) or {"항목": []}
    if any(x.get("요청") == key for x in d.get("항목") or []): return False
    d.setdefault("항목", []).append({"때": _now(), "요청": key, "글": msg[:160]}); d["항목"] = d["항목"][-30:]
    try: _dump(P["judge"], d)
    except Exception: return False
    _append(P["log"], "판단필요: " + msg); return True


def check_request(P, body, ids=None):
    """넣기 전 점검 → (통과, [문제]). 처리기 「실행」 규칙 + 도구 파일 + 컷 범위 + (그리기면) 주문서점검."""
    bad = []
    w = body.get("작업")
    if w == "실행":
        f = str(body.get("파일") or ""); a = body.get("인자") or []
        if not SAFE.match(f): bad.append(f"파일 이름 글자 「{f}」")
        elif not any(os.path.exists(os.path.join(d, f + ".py")) for d in (HERE, CODE)): bad.append(f"도구 없음 {f}.py")
        if not isinstance(a, list) or len(a) > ARG_MAX: bad.append(f"인자 {len(a) if isinstance(a, list) else '꼴'} 개(최대 {ARG_MAX})")
        else: bad += [f"인자 글자 「{x}」" for x in a if not (SAFE.match(str(x)) or NUM.match(str(x)))]
        if ids is not None and f == "컷그리기요청":
            for k in ("--컷", "--끝컷"):
                v = _arg([str(x) for x in a], k)
                if v is not None and v not in ids: bad.append(f"{k} {v} 이 컷표에 없음")
    elif w == "그리기":
        rn = str(body.get("회차") or ""); op = os.path.join(P["orders"], rn + ".json")
        if not os.path.exists(op): bad.append(f"주문서 없음 주문\\{rn}.json")
        elif JC is None: bad.append("주문서점검.py 를 못 불러옴")
        else:
            try: items = JC.장들(op)
            except Exception as e: items = []; bad.append(f"주문서 못 읽음 {e}")
            for x in items:
                bad += [f"{x.get('id', '?')} {n}: {m}" for lv, n, m in JC.점검(x) if lv == JC.오류]
    else: bad.append(f"모르는 작업 「{w}」")
    return not bad, bad


def gate(P, led, key, fp, body, now, stage=""):
    """장부·최근 끝남으로 넣어도 되나 → (됨, 까닭). 지문(조건)이 바뀐 일은 새 일로 봄(횟수·쉼 없음)."""
    e = led.get(key) or {}
    same = e.get("지문") == fp
    cnt = int(e.get("횟수") or 0) if same else 0
    if cnt >= MAX_TRY:
        flag(P, f"{key}: {MAX_TRY}번 넣었는데 끝나지 않음 — 멈춤(원인을 볼 것)" + (f" · 걸림 {e.get('걸림')}" if e.get("걸림") else ""), f"본편공급_{key}_{fp}")
        return False, f"{MAX_TRY}번 넣어도 안 끝남 — 판단필요"
    if same and now - float(e.get("마지막") or 0) < COOL: return False, f"{int((now - float(e['마지막'])) / 60)}분 전에 넣음 — 쉼"
    rd = recent_done(P, body, now) if stage not in ("조각", "최종") else None   # 조립은 결과 파일 시각으로 판정(새 그림이 생기면 바로)
    if rd: return False, f"같은 요청이 {rd} 에 끝남 — 쉼"
    return True, ""


def last_batch_fail(P, a, b):
    """이 범위를 마지막으로 그린 컷그리기 묶음의 합격 못 한 층 까닭(짧게)."""
    best = None
    for sp in glob.glob(os.path.join(P["cg"], "*", "상태.json")):
        st = _jload(sp, {}) or {}
        cuts = [str(x.get("컷")) for x in st.get("계획") or [] if isinstance(x, dict)]
        if a in cuts or b in cuts:
            if best is None or _mt(sp) > best[0]: best = (_mt(sp), st)
    if not best: return ""
    out = []
    for k, L in ((best[1].get("층") or {}).items()):
        if isinstance(L, dict) and L.get("판정") not in (None, "통과"): out.append(f"{k} {L.get('판정')}" + (f"({'; '.join(map(str, L.get('걸림') or []))[:40]})" if L.get("걸림") else ""))
    return " / ".join(out)[:150]


def put(P, name, body):
    os.makedirs(P["req"], exist_ok=True); p = os.path.join(P["req"], name + ".json"); tmp = p + ".쓰는중"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(body, f, ensure_ascii=False)
    os.replace(tmp, p); return p


def write_plan(P, E):
    """예정표를 바뀔 때만 씀(json·md)."""
    keep = {k: v for k, v in E.items() if k not in ("때", "할일")}
    keep["다음"] = {l: [{"단계": t[1], "요청": t[4], "까닭": t[6]} for t in v[:3]] for l, v in E["할일"].items()}
    old = _jload(P["plan"], {}) or {}
    if {k: v for k, v in old.items() if k != "때"} == keep: return False
    _dump(P["plan"], dict(keep, 때=E["때"]))
    L = [f"# 1화 본편 예정표 ({E['때']})", "", f"1화 단계: {E['1화'].get('단계')}", ""]
    if E["1화"].get("완성도"): L += [f"시사 영상 완성도: {json.dumps(E['1화']['완성도'], ensure_ascii=False)}", ""]
    L += ["| 장면 | 컷 | 끝 | 교체 대기 | 판단필요 | 단계 |", "|---|---:|---:|---:|---:|---|"]
    L += [f"| {s['장면']} | {s['컷']} | {s['끝']} | {s['교체대기']} | {s['막힘']} | {s['단계']} |" for s in E["장면"]]
    L += ["", "다음 일감(줄마다 차례):"] + [f"- {l}: {t['단계']} {t['요청']} — {t['까닭']}" for l, v in keep["다음"].items() for t in v]
    L += ["", "| 차례 | 컷 | 그림 | 등급 | 상태 | 까닭 |", "|---:|---|---|---|---|---|"]
    L += [f"| {r['차례']} | {r['컷']} | {r['그림']} | {r['등급']} | {r['상태']} | {str(r['까닭']).replace('|', '/')[:90]} |" for r in E["컷"]]
    os.makedirs(os.path.dirname(P["plan_md"]), exist_ok=True)
    with open(P["plan_md"], "w", encoding="utf-8") as f: f.write("\n".join(L) + "\n")
    return True


def feed_once(P, settle=SETTLE, now=None):
    """한 번 보고 → 결과 글. 줄(그림·계산)마다 비었으면 그 줄의 첫 후보 하나만 넣음."""
    now = time.time() if now is None else now
    E = evaluate(P, now)
    write_plan(P, E)
    age = watch_age(P, now)
    if age is None or age > WATCH_STALE:
        return "감시 멈춤 — 감시중.json " + ("없음" if age is None else f"{age / 60:.0f}분째 안 바뀜") + ", 넣지 않음 · 1화 " + str(E["1화"].get("단계"))
    S = _jload(P["state"], {}) or {}; led = S.setdefault("장부", {})
    ids = [r["컷"] for r in E["컷"]]; out = []
    for lane in ("그림", "계산"):
        cands = E["할일"][lane]
        if not cands: continue
        busy, why = lane_busy(P, lane, now)
        if busy: out.append(f"{lane}: 본 작업 우선 — {why}"); continue
        for _, stage, key, fp, name, body, reason in cands:
            ok, why = gate(P, led, key, fp, body, now, stage)
            if not ok: out.append(f"{lane}: {key} 건너뜀({why})"); continue
            ok, bad = check_request(P, body, ids)
            if not ok:
                flag(P, f"{name} 점검 걸림 — 넣지 않음: " + "; ".join(bad), f"본편공급_점검_{name}"); out.append(f"{lane}: {name} 점검 걸림"); continue
            if settle:
                time.sleep(settle)
                busy, why2 = lane_busy(P, lane)
                if busy: out.append(f"{lane}: 본 작업 우선 — {why2}"); break
            p = put(P, name, body)
            e = led.get(key) or {}
            cnt = (int(e.get("횟수") or 0) if e.get("지문") == fp else 0) + 1
            e2 = {"횟수": cnt, "차수": int(e.get("차수") or 0) + 1, "마지막": now, "지문": fp, "요청": name}
            if stage in ("그리기", "재작업"):
                fails = last_batch_fail(P, *key.split("|")[1:3])
                if fails: e2["걸림"] = fails
            led[key] = e2
            _append(P["log"], f"넣음 [{STAGE_NAME.get(stage, stage)}] {os.path.basename(p)} {json.dumps(body, ensure_ascii=False)} — {reason} (이 일 {cnt}번째)")
            out.append(f"{lane}: 넣음 {STAGE_NAME.get(stage, stage)} {name}")
            break
    S["마지막"] = _now()
    _dump(P["state"], S)
    res = " · ".join(out) if out else "넣을 일 없음 — 1화 " + str(E["1화"].get("단계"))
    if S.get("마지막결과") != res:
        S["마지막결과"] = res; _dump(P["state"], S); _append(P["log"], "결과: " + res)
    return res


def _alive(pid):
    if LN is not None: return LN.pid_alive(pid)
    try: os.kill(int(pid), 0); return True
    except Exception: return False


def run(art=None, settle=SETTLE, guseong=None):
    P = paths(art, guseong); os.makedirs(P["rec"], exist_ok=True)
    try:
        if os.path.exists(P["lock"]):
            j = _jload(P["lock"], {}) or {}
            if time.time() - _mt(P["lock"]) > LOCK_STALE or not _alive(j.get("pid")): os.remove(P["lock"])
        fd = os.open(P["lock"], os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, json.dumps({"pid": os.getpid(), "때": _now()}).encode()); os.close(fd)
    except FileExistsError:
        return "다른 실행이 도는 중"
    try:
        try: return feed_once(P, settle)
        except Exception as e:
            res = f"오류 {type(e).__name__}: {str(e)[:200]}"; _append(P["log"], res); return res
    finally:
        try: os.remove(P["lock"])
        except OSError: pass


def status(art=None):
    P = paths(art)
    try: print(open(P["plan_md"], encoding="utf-8").read())
    except OSError: print("예정표 없음 — 한 번 돌린 뒤 보기")


# ───────────────────────── 자체 검사(임시 폴더로 흉내) ─────────────────────────
def self_test():
    import tempfile, shutil, ast
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    d = tempfile.mkdtemp(prefix="본편공급_")
    w = lambda p, j: (os.makedirs(os.path.dirname(p), exist_ok=True), json.dump(j, open(p, "w", encoding="utf-8"), ensure_ascii=False))
    gp = os.path.join(d, "구성.json"); P = paths(d, gp)
    assert P["art"].startswith(tempfile.gettempdir())
    try:
        os.makedirs(os.path.join(P["req"], "기록"))
        w(gp, {"형식": "공정우선순위 구성 1", "그림": {
            "k01": {"장소": "방"}, "k02": {"장소": "무대"}, "k31": {"장소": "거리", "검수": {"등급": "다시 그리기", "대상": "배경만"}},
            "k32": {"장소": "거리"}, "k33": {"장소": "거리", "검수": {"등급": "다시 그리기", "대상": "인물만"}},
            "k41": {"장소": "거실"}, "k42": {"장소": "거실", "검수": {"등급": "다시 그리기", "대상": "둘 다"}}, "k51": {"장소": "현관"}}})
        C = lambda cut, gal, pic, gr, t: {"컷": cut, "갈래": gal, "그림": pic, "등급": gr, "시작초": t, "길이초": 2}
        cuts = {"컷": [C("01-1", "개그터짐", "k01", "조정", 0), C("02-1", "오프닝", "k02", "통과", 2), C("03-1", "정경", "k31", "다시 그리기", 4),
                      C("03-2", "대사", "k32", "통과", 6), C("03-3", "대사", "k33", "다시 그리기", 8), C("04-1", "대사", "k41", "교체 예정", 10),
                      C("04-2", "대사", "k42", "다시 그리기", 12), C("05-1", "대사", "k51", "조정", 14), C("05-2", "대사", "k52", "다시 그리기", 16),
                      {"컷": "05-3", "갈래": "카드", "그림": None, "시작초": 18, "길이초": 2}], "자막": []}
        w(P["cuts"], cuts)
        touch_watch = lambda: w(P["watch"], {"pid": 1})
        reqs = lambda: sorted(f for f in os.listdir(P["req"]) if f.endswith(".json") and f not in SKIP)
        body = lambda f: _jload(os.path.join(P["req"], f), {})
        clear = lambda: [os.remove(os.path.join(P["req"], f)) for f in reqs()]
        def age_state(key=None):   # 장부의 「마지막」을 30분 넘게 앞으로(쉼 시간 지난 것으로)
            S = _jload(P["state"], {}) or {}
            for k, e in (S.get("장부") or {}).items():
                if key is None or k == key: e["마지막"] = time.time() - COOL - 5
            _dump(P["state"], S)
        feed = lambda: feed_once(P, settle=0)

        # 예정표만: 감시가 없으면 넣지 않음
        r = feed(); must("감시 멈춤" in r and not reqs(), f"감시중.json 이 없으면 넣지 않음({r})")
        E = _jload(P["plan"], {}) or {}
        must(E.get("셈", {}).get("교체 대기") == 1 and any(x["컷"] == "05-2" and x["상태"] == "막힘" for x in E.get("컷", [])) and os.path.exists(P["plan_md"]),
             "예정표: 교체 예정은 「교체 대기」, 구성에 없는 그림은 「막힘」, md 도 씀")
        touch_watch()

        # 본 작업이 그림 줄에서 돌면 기다림 / 보조(상비_)가 돌면 넣음(선점)
        w(P["running"], {"이름": "딴본작업", "요청": {"작업": "그리기", "회차": "x"}, "pid": 1})
        r = feed(); must(not reqs() and "본 작업 우선" in r, f"그림 줄에서 본 작업이 돌면 넣지 않음({r})")
        w(P["running"], {"이름": "상비_P1_01_표정", "요청": {"작업": "그리기", "회차": "상비"}, "pid": 1})
        # 전이 1: 그림 부족 → 그리기(장면 03 전체 범위)
        r = feed(); q = reqs()
        must(q == [f"{PREFIX}그리기_03-1_03-3.json"] and body(q[0]).get("인자") == ["시작", "--컷", "03-1", "--끝컷", "03-3"],
             f"[그림 부족 → 그리기] 첫 다시 그리기 컷 03-1 의 장면 범위 03-1~03-3 하나만 넣음 · 보조가 돌아도 넣음({r} {q})")
        os.remove(P["running"])
        r = feed(); must(reqs() == q, f"넣은 요청이 줄에 있으면 더 넣지 않음(한 번에 하나)({r})")
        must("넣음" in open(P["log"], encoding="utf-8").read(), "넣은 일을 본편공급.txt 에 남김")

        # 전이 2: 그림 쌓임(묶음 진행) → 판정 요청을 잃고 멈춤 → 검사 넣음
        clear(); bid = "컷그리기_0001"
        w(P["cg_now"], {"묶음": bid}); sp = os.path.join(P["cg"], bid, "상태.json")
        w(sp, {"묶음": bid, "회차": "s01L컷그리기_0001", "단계": "그리기", "그림": {}, "계획": [{"컷": "03-1"}, {"컷": "03-3"}], "층": {}})
        r = feed(); must(not any("그리기" in f or "검사" in f for f in reqs()), f"묶음이 막 바뀌었으면(30분 안) 기다림 — 그리기도 안 넣음({r} {reqs()})")
        must(any("조정_첫장" in f for f in reqs()), "묶음이 도는 동안에도 컷그리기와 무관한 조정은 넣음(그림 줄 빈틈 없음)")
        clear(); age_state(); os.utime(sp, (time.time() - STUCK - 60,) * 2)
        r = feed(); q = [f for f in reqs() if "검사" in f]
        must(q and body(q[0]).get("인자") == ["판정", bid, "1"] and len(reqs()) == 1, f"[그림 쌓임 → 검사] 묶음이 30분 넘게 멈추고 요청이 없으면 판정 <묶음> 1 을 넣음({r} {reqs()})")
        must(not any(f.startswith(PREFIX + "그리기") for f in reqs()), "묶음 진행 중에는 다른 장면 그리기를 안 넣음(컷그리기가 새 묶음을 거부)")
        clear()
        st = _jload(sp); st["그림"] = {"x": {"눈검수": "대기"}}; w(sp, st); os.utime(sp, (time.time() - STUCK - 60,) * 2)
        age_state(); r = feed()
        must(not any("검사" in f for f in reqs()) and "사람 답" in json.dumps(_jload(P["judge"]), ensure_ascii=False), f"눈 검수 답을 기다리는 묶음은 판정을 넣지 않고 판단필요에 올림({r})")
        clear()

        # 전이 3: 묶음 끝 · 탈락 있음 → 재작업(씨앗 옮김)
        os.remove(P["cg_now"]); st["단계"] = "끝"; st["그림"] = {}; st["층"] = {"k33|배우": {"판정": "미달", "걸림": ["손 뜯김"]}, "k31|배경": {"판정": "통과"}}; w(sp, st)
        res = os.path.join(d, "결과", "s01L컷그리기_0001", "완성"); os.makedirs(res)
        open(os.path.join(res, "k31_배경.png"), "wb").write(b"x")
        w(P["book"], {"k31|배경": {"그림": os.path.join(res, "k31_배경.png"), "묶음": bid, "컷": "03-1"}})
        age_state(); r = feed(); q = [f for f in reqs() if "재작업" in f]
        must(q and body(q[0])["인자"][-2:] == ["--씨앗더", "1"], f"[탈락 → 재작업] 합격 못 한 층(k33 배우)이 남으면 같은 범위를 씨앗 옮겨 다시({r} {reqs()})")
        must("손 뜯김" in json.dumps(_jload(P["state"]), ensure_ascii=False), "재작업 장부에 앞 묶음 걸림 까닭을 남김")
        # 같은 때 계산 줄: 장면 03 은 아직 그리는 일이 남아 조각 조립 안 함
        must(not any("조각" in f for f in reqs()), "그릴 일이 남은 장면은 조각 조립을 안 넣음")
        clear(); age_state(); feed(); clear(); age_state(); r = feed()
        must(not any("03-1_03-3" in f for f in reqs()) and "3번 넣었는데" in json.dumps(_jload(P["judge"]), ensure_ascii=False),
             f"같은 일 3번 넘으면 멈추고 판단필요({r} {reqs()})")
        must(any(f"{PREFIX}그리기_04-2_04-2" in f for f in reqs()), f"멈춘 장면 다음 차례(04-2 — 교체 예정 04-1 은 범위 밖)로 넘어감({reqs()})")
        clear()

        # 뼈대 기다림 · 공정표 요청이 덮음
        S = _jload(P["state"]); S["장부"] = {}; _dump(P["state"], S)
        w(os.path.join(P["req"], "9_뼈대전체_거실_밤.json"), {"작업": "실행", "파일": "뼈대시험", "인자": ["거실", "밤", "--전체"]})
        w(os.path.join(P["req"], "5_공정03_3그리기.json"), {"작업": "실행", "파일": "컷그리기요청", "인자": ["시작", "--컷", "03-1", "--끝컷", "03-3"],
                                                          "준비됨": [{"파일": "없는/기록.json"}], "공정": {"조각": "03", "단계": "그리기"}})
        r = feed(); new = [f for f in reqs() if f.startswith(PREFIX)]
        E = _jload(P["plan"])
        must(new == [f"{PREFIX}조정_첫장.json"] and body(new[0]).get("인자") == ["첫장", EP],
             f"공정표 요청이 덮은 03·뼈대를 기다리는 04 는 건너뛰고 다음 일(조정 첫장)({r} {new})")
        must(any(x["컷"] == "04-2" and x["상태"] == "뼈대 기다림" for x in E["컷"]) and any(x["컷"] == "03-3" and x["상태"] == "그리는 중" for x in E["컷"]),
             "예정표에 「뼈대 기다림」「그리는 중(요청이 덮음)」")
        clear()

        # 조정: 첫장 통과 → 돌기 · 첫장 걸림 → 판단필요
        w(os.path.join(P["adj"], "조정적용_첫장.json"), {"컷": [{"id": "k51", "결과": "x.png", "걸림": []}]})
        age_state(); w(P["book"], {"k31|배경": {"그림": os.path.join(res, "k31_배경.png")}, "k33|배우": {"그림": os.path.join(res, "k31_배경.png")},
                                    "k42|배경": {"그림": os.path.join(res, "k31_배경.png")}, "k42|배우": {"그림": os.path.join(res, "k31_배경.png")}})
        r = feed(); q = [f for f in reqs() if "조정" in f]
        must(q == [f"{PREFIX}조정_돌기.json"] and body(q[0])["인자"] == ["돌기", EP], f"[조정] 첫장이 통과면 돌기({r} {reqs()})")
        clear()
        w(os.path.join(P["adj"], "조정적용_첫장.json"), {"컷": [{"id": "k51", "결과": "x.png", "걸림": ["크기 다름"]}]})
        r = feed(); must(not any("조정" in f for f in reqs()) and "조정적용 첫장 걸림" in json.dumps(_jload(P["judge"]), ensure_ascii=False), f"첫장 걸림이면 돌기를 안 넣고 판단필요({r})")
        must(not any("최종" in f for f in reqs()), f"조각 조립이 남아 있으면 최종 조립을 먼저 넣지 않음({reqs()})")
        clear(); S = _jload(P["state"]); S["장부"] = {}; _dump(P["state"], S)

        # 전이 4: 장면 그림 전부 통과 → 조각 조립(계산 줄)
        w(os.path.join(P["adj"], "조정적용_요약.json"), {"컷": [{"id": "k51"}, {"id": "k01"}]})
        open(os.path.join(P["adj"], "k51.png"), "wb").write(b"x")
        r = feed(); q = reqs()
        must(f"{PREFIX}조각조립_03.json" in q and body(f"{PREFIX}조각조립_03.json").get("인자") == ["조각", "03"] and lane_of(body(f"{PREFIX}조각조립_03.json")) == "계산",
             f"[전부 통과 → 조각 조립] 자동 일이 끝난 장면 03 의 조각 조립을 계산 줄에 하나({r} {q})")
        must(len([f for f in q if "조각" in f]) == 1, "계산 줄에도 한 번에 하나")
        must(not any("최종" in f for f in q), "막힌 컷(05-2)이 있어도 최종 조립은 조각 조립이 끝난 뒤")
        clear(); pdir = P["piece"]; os.makedirs(pdir, exist_ok=True)
        for sc in ("03", "04", "05"): w(os.path.join(pdir, f"{EP}_조각{sc}_컷목록.json"), {"컷": []})
        # 전이 5: 조각 조립 끝(자동 일 모두 끝) → 최종 조립
        r = feed(); q = reqs()
        must(q == [f"{PREFIX}최종조립.json"] and body(q[0])["인자"] == ["돌기", EP], f"[조립 끝 → 최종 조립] 시사조립 돌기 s01L 하나({r} {q})")
        clear(); os.makedirs(P["final"], exist_ok=True)
        w(os.path.join(P["final"], f"{EP}_시사용_3단_컷목록.json"), {"컷": [{"구분": "새층"}, {"구분": "그밖(교체 예정)"}, {"구분": "조정"}]})
        r = feed(); E = _jload(P["plan"])
        must(not reqs() and E["1화"]["단계"].startswith("⑦") and E["1화"]["완성도"]["구분별"].get("그밖(교체 예정)") == 1,
             f"[시사 검사] 최종 영상이 새것이면 더 넣지 않고 완성도(구분별 컷 수)를 예정표에 적음({r})")
        # 새 그림이 생기면 그 장면 조각부터 다시
        t = time.time() + 5; os.utime(os.path.join(res, "k31_배경.png"), (t, t))
        r = feed(); must(reqs() == [f"{PREFIX}조각조립_03.json"], f"새 합격 그림이 생기면 그 장면 조각 조립부터 다시({r} {reqs()})")
        clear()

        # 최근에 끝난 같은 요청은 쉼(사람이 손으로 넣어 끝낸 것 포함)
        bd = {"작업": "실행", "파일": "조정적용", "인자": ["돌기", EP]}
        open(P["done"], "a", encoding="utf-8").write(json.dumps({"이름": "1_조정적용_돌기", "요청": bd, "끝난때": _now(), "결과": "성공"}, ensure_ascii=False) + "\n")
        g1 = gate(P, {}, "조정|돌기", "x", bd, time.time(), "조정")
        must(not g1[0] and "끝남 — 쉼" in g1[1], f"같은 요청이 30분 안에 끝났으면 다시 넣지 않음({g1})")

        # 넣기 전 점검
        ids = [c["컷"] for c in cut_order(cuts["컷"])]
        must(check_request(P, {"작업": "실행", "파일": "컷그리기요청", "인자": ["시작", "--컷", "03-1", "--끝컷", "03-3", "--씨앗더", "2"]}, ids)[0], "점검: 정상 요청 통과")
        must(not check_request(P, {"작업": "실행", "파일": "컷그리기요청", "인자": ["시작", "--컷", "99-9"]}, ids)[0], "점검: 컷표에 없는 컷 거름")
        must(not check_request(P, {"작업": "실행", "파일": "조정적용", "인자": ["돌기", "s01L/.."]}, ids)[0], "점검: 경로 글자 인자 거름")
        must(not check_request(P, {"작업": "실행", "파일": "없는도구", "인자": []}, ids)[0], "점검: 없는 도구 거름")
        w(os.path.join(P["orders"], "시험.json"), {"주문": [{"id": "t", "종류": "소품설정", "공통": "white background, thin outlines", "지시어_추가": "pen", "빼는말_통째": "text"}]})
        okk, bad = check_request(P, {"작업": "그리기", "회차": "시험", "단계": "완성"})
        must((not okk and any("가는선" in b for b in bad)) if JC is not None else not okk, f"점검: 그리기 요청은 주문서점검으로 재고 오류면 거름({bad[:2]})")

        # 잠금
        open(P["lock"], "w").write(json.dumps({"pid": os.getpid()}))
        must(run(d, settle=0, guseong=gp) == "다른 실행이 도는 중", "잠금이 살아 있으면 두 번째 실행은 바로 끝남")
        os.utime(P["lock"], (time.time() - LOCK_STALE - 5,) * 2)
        r = run(d, settle=0, guseong=gp); must(r != "다른 실행이 도는 중" and not os.path.exists(P["lock"]), f"10분 넘은 잠금은 치우고 돎({r})")
        # 창 없음
        tree = ast.parse(open(os.path.abspath(__file__), encoding="utf-8").read())
        names = {n.names[0].name for n in ast.walk(tree) if isinstance(n, ast.Import)} | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        must("subprocess" not in names, "자식 프로세스·창을 띄우지 않음")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print("자체 검사", "통과" if ok else "실패")
    return ok


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else ""
    if a == "자체검사": sys.exit(0 if self_test() else 1)
    elif a == "상태": status()
    else: print(run())
