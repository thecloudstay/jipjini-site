# -*- coding: utf-8 -*-
r"""상비 줄 — 그래픽 카드가 노는 시간을 메운다. 작업 스케줄러가 5분마다 창 없이(pythonw) 부른다.

  pythonw standby_feed.py            ← 한 번 보고 끝남(옮길 때가 되면 상비 요청 하나만 본 줄로)
  python  standby_feed.py 상태       ← 상비 줄 남은 개수·마지막 기록
  python  standby_feed.py 자체검사   ← 임시 폴더로 흉내(대표 컴퓨터·그림 프로그램 없이)

규칙(2026-12-01 대표 「컴퓨터 자원을 24시간 365일 꽉 채워 돌릴 것」 — 아침에 그래픽 카드가 몇 시간 논 일 때문)
  1. 본 작업이 먼저다. 본 줄(D:\art_train\요청\)에 요청 파일이 하나라도 있거나 진행중.json 이 있거나
     감시 프로그램(art_jobs.py)이 요청을 집는 중(요청\기록\잠금.lock)이면 아무것도 하지 않는다.
  2. 한 번에 하나만 옮긴다. 상비요청\ 의 *.json 을 「공정 우선순위표」(상비요청\우선순위.json) 점수가 낮은 것부터 하나 골라
     요청\상비_<이름>.json 으로 옮긴다. 표에 없는 요청은 맨 뒤, 점수가 같으면 끊겼다 되돌아온 것(0_) → 이름 차례.
     표가 없거나 읽을 수 없으면 예전처럼 이름 차례(그 사실을 기록.txt 에 한 번 적음).
     옮긴 파일의 수정 시각은 7일 뒤로 둔다 — art_jobs 는 수정 시각이 이른 요청부터 집으므로,
     옮기는 사이에 본 요청이 들어와도 본 요청이 먼저 돈다.
  3. 감시 프로그램이 죽어 있으면(감시중.json 이 없거나 10분 넘게 안 바뀜) 옮기지 않고 「감시 멈춤」을 기록한다.
  4. 상비 줄이 20개 아래로 줄면 상비요청\부족.txt 를 쓴다(총괄이 읽고 채움). 다시 20개 이상이면 지운다.
  5. 옮긴 기록은 상비요청\기록.txt, 실행마다 한 줄은 상비요청\실행기록.txt(2000줄만 남김).
  6. 이 프로그램이 동시에 두 번 돌지 않게 상비요청\옮기기.lock(10분 지나면 죽은 잠금으로 보고 치움).
  7. 읽을 수 없는 요청·주문서가 없는 그리기 요청은 상비요청\불량\ 로 빼고 기록(줄이 막히지 않게).
  8. 본 작업이 「끼어들기」로 상비 작업을 끊었으면(요청\기록\끝난작업.jsonl) 그 요청을 상비 줄에 0_ 을 붙여 한 번 되돌린다.
     그리기는 이미 그린 장을 건너뛰므로 이어서 그린다. 차례는 우선순위표 점수를 따르고, 같은 점수 안에서만 맨 앞.
  9. 우선순위표는 도구\공정우선순위.py 가 1화 컷표(D:\art_train\시사\s01L_시사_컷표.json)와 구성(도구\공정우선순위_구성.json)으로
     계산한다. 컷표나 구성이 표를 만들 때와 달라지면(지문 비교) 옮기기 전에 저절로 다시 계산한다(2026-12-01 대표
     「자원에 여유가 있을 때 일감을 마구잡이로 주지 말고, 1화 목표 공정에 필요한 것을 우선순위 순서로」).
  10. 곁줄 인지(2026-12-01): 곁줄(도구\곁줄.py)이 3060 으로 상비 그리기를 돌리는 중이면(상비요청\곁줄.json, lanes.side_lane)
     그림 줄로 갈 요청(그리기 등 3060 일)은 옮기지 않는다 — 옮기면 처리기가 곁줄과 겹쳐 그려 둘 다 장당 114초(22:05 사고).
     3060 을 안 쓰는 요청(계산·가벼운 줄)은 차례대로 옮김. 곁줄 표시가 120초 넘게 갱신이 없거나 painter 가 끝났으면 없는 것으로 봄(갇히지 않게).
     곁줄 표시·표본 파일(곁줄.json·곁줄표본.json)은 요청이 아니다 — 예전에는 요청으로 읽어 「작업」이 없다고 불량\ 으로 빼냈다
     (곁줄이 자기 표시를 잃어 다음 순찰 때 곁줄을 또 띄울 수 있던 자리). 이제 SB_SKIP 으로 뺌.
인증 키·비밀값은 다루지 않는다.
"""
import glob, json, os, re, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)
try: import lanes as LN   # 곁줄 판정(side_lane)·줄 판정(lane_of) — 처리기와 같은 함수
except Exception: LN = None

ART = os.environ.get("JJ_ART", r"D:\art_train")
WATCH_STALE = 600        # 감시중.json 이 이 초 넘게 안 바뀌면 감시가 멈춘 것
LOW = 20                 # 상비 줄이 이 개수 아래면 부족 알림
FUTURE = 7 * 86400       # 옮긴 요청의 수정 시각을 이만큼 뒤로(본 요청이 늘 먼저)
SETTLE = 20              # 본 줄이 비었는지 두 번 보는 사이(초) — art_jobs 가 요청을 「끝」으로 옮기고 진행중.json 을 쓰는 틈
LOCK_STALE = 600
PREFIX = "상비_"
SKIP = ("진행중.json", "감시중.json")
SB_SKIP = ("상태.json", "우선순위.json", "곁줄.json", "곁줄표본.json")   # 상비요청\ 안에 있지만 요청이 아닌 파일(곁줄 표시·표본 포함)
NOSCORE = 10 ** 9                          # 우선순위표에 없는 요청(맨 뒤)


def paths(art=None):
    a = art or ART
    req = os.path.join(a, "요청"); sb = os.path.join(a, "상비요청")
    return {"art": a, "req": req, "sb": sb, "l2": os.path.join(a, "둘째요청"), "running": os.path.join(req, "진행중.json"), "watch": os.path.join(req, "감시중.json"),
            "jlock": os.path.join(req, "기록", "잠금.lock"), "done": os.path.join(req, "기록", "끝난작업.jsonl"),
            "orders": os.path.join(a, "주문"), "log": os.path.join(sb, "기록.txt"), "runlog": os.path.join(sb, "실행기록.txt"),
            "low": os.path.join(sb, "부족.txt"), "bad": os.path.join(sb, "불량"), "lock": os.path.join(sb, "옮기기.lock"),
            "state": os.path.join(sb, "상태.json"), "prio": os.path.join(sb, "우선순위.json"), "side": os.path.join(sb, "곁줄.json")}


SECOND_LANE_OK = {"채점", "깊이", "확대", "얼굴", "검사일괄", "붙임그림"}   # second_lane.py 의 JOBS 와 같은 이름(1050·CPU 전용 — 3060 안 씀) — 2026-12-02 대표 지시: "1050과 메모리카드로 돌릴 수 있다고 판단되는 것들(속도저하 없이) 그건 빼내서 이쪽으로 돌릴 것"


def to_second_lane(P):
    """상비 줄에서 둘째 줄(1050·CPU)이 이미 할 줄 아는 작업을 찾아 둘째요청\ 으로 바로 옮긴다(본 줄 거치지 않음 — 3060 을 전혀 안 씀).
    한 번에 최대 3개(둘째 줄이 한 번에 하나씩 돌리므로 너무 많이 쌓아 두지 않음). → 옮긴 이름 목록."""
    moved = []
    for name in standby_list(P):
        if len(moved) >= 3: break
        j = _jload(os.path.join(P["sb"], name))
        if not isinstance(j, dict) or j.get("작업") not in SECOND_LANE_OK or j.get("끼어들기"): continue
        os.makedirs(P["l2"], exist_ok=True)
        dst = os.path.join(P["l2"], name)
        if os.path.exists(dst): continue
        try: shutil.move(os.path.join(P["sb"], name), dst)
        except Exception: continue
        moved.append(name)
        _append(P["log"], f"둘째 줄로 옮김 {name}(「{j.get('작업')}」은 1050·CPU 로 가능 — 3060 안 거침)")
    return moved


def _now(): return time.strftime("%Y-%m-%d %H:%M:%S")


def _append(p, line):
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "a", encoding="utf-8") as f: f.write(_now() + " " + line + "\n")
    except Exception: pass


def _trim(p, keep=2000):
    try:
        if os.path.getsize(p) < 400_000: return
        lines = open(p, encoding="utf-8", errors="replace").read().splitlines()[-keep:]
        open(p, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    except Exception: pass


def _jload(p, d=None):
    try: return json.load(open(p, encoding="utf-8-sig"))
    except Exception: return d


def main_queue(P):
    """본 줄에 있는 요청 파일 이름들(진행중·감시중 표시는 뺌)."""
    try: return sorted(f for f in os.listdir(P["req"]) if f.endswith(".json") and f not in SKIP)
    except FileNotFoundError: return []


def main_runnable(P):
    """본 줄 요청 중 지금 돌 수 있는 것(2026-12-01 공정표: 「준비됨」을 기다리는 공정표 요청은 빈틈으로 봄 → 그 사이 보조 일감을 옮김).
    공정표 요청이 준비되면 처리기가 줄 우선순위로 보조보다 먼저 집고, 도는 보조는 선점해 0_ 로 되돌림."""
    out = []; qn = main_queue(P); names = {f[:-5] for f in qn}
    for f in qn:
        try: j = json.load(open(os.path.join(P["req"], f), encoding="utf-8"))
        except Exception: j = {}
        if LN is not None and hasattr(LN, "prereq") and isinstance(j, dict) and j.get("준비됨") and not LN.prereq(j, P["art"])[0]: continue
        # 2026-12-02 효3: 「뒤에」 칸의 앞 요청이 아직 줄에 있는 요청도 지금은 못 돎(공정표 조립 등) → 빈틈으로 봄
        if LN is not None and isinstance(j, dict) and j.get("뒤에") and LN.deps_waiting(j, names - {f[:-5]}, set()): continue
        out.append(f)
    return out


def main_busy(P, now=None):
    """본 줄이 바쁜가 → (바쁨, 까닭)."""
    now = time.time() if now is None else now
    q = main_runnable(P)
    if q: return True, f"본 줄에 요청 {len(q)}개({', '.join(q[:3])})"
    if os.path.exists(P["running"]): return True, "진행중.json 있음(작업이 도는 중)"
    try:
        if now - os.path.getmtime(P["jlock"]) < 120: return True, "감시 프로그램이 요청을 집는 중(잠금)"
    except OSError: pass
    return False, ""


def watch_age(P, now=None):
    """감시중.json 이 마지막으로 바뀐 뒤 지난 초(없으면 None)."""
    try: return (time.time() if now is None else now) - os.path.getmtime(P["watch"])
    except OSError: return None


def standby_list(P):
    try: return sorted(f for f in os.listdir(P["sb"]) if f.endswith(".json") and f not in SB_SKIP)
    except FileNotFoundError: return []


def _gs():
    """도구\공정우선순위.py 를 불러옴(없으면 None)."""
    try:
        d = os.path.join(HERE, "도구")
        if d not in sys.path: sys.path.insert(0, d)
        import 공정우선순위 as GS
        return GS
    except Exception: return None


def refresh_priority(P, guseong=None):
    """컷표·구성이 바뀌었으면 우선순위표를 다시 계산. → 한 일(글, 없으면 빈 글)."""
    GS = _gs()
    if GS is None:
        if _state_note(P, "우선순위", "계산 도구 없음"): _append(P["log"], "공정우선순위.py 를 못 불러옴 — 있는 표 또는 이름 차례로 옮김")
        return ""
    g = guseong or GS.GUSEONG
    try:
        why = GS.stale(P["prio"], art=P["art"], guseong=g)
        if not why: return ""
        GS.compute(art=P["art"], guseong=g, sbdir=P["sb"], out=P["prio"])
        _state_note(P, "우선순위", "정상")
        msg = f"우선순위표 다시 계산 — {why}"; _append(P["log"], msg); return msg
    except Exception as e:
        msg = f"우선순위표 계산 실패({type(e).__name__}: {str(e)[:150]}) — 있는 표 또는 이름 차례로 옮김"
        if _state_note(P, "우선순위", msg): _append(P["log"], msg)
        return ""


def _core(name):
    s = name[:-5] if name.endswith(".json") else name
    while s.startswith("0_") or s.startswith(PREFIX): s = s[2:] if s.startswith("0_") else s[len(PREFIX):]
    return re.sub(r"^P\d+_\d+_", "", s)


def lookup(table, name, req=None):
    """우선순위표에서 요청 하나의 (점수, 근거). 공정우선순위.lookup 과 같은 규칙(그 파일이 없어도 돌게 여기 따로 둠)."""
    if not isinstance(table, dict): return None, ""
    names = [_core(name)]
    rn = str((req or {}).get("회차") or "")
    if rn: names.append(re.sub(r"^상비[0-9A-Za-z]*_", "", rn))
    rules = table.get("점수") or []
    for n in names:
        for r in rules:
            if r.get("이름") == n: return r.get("점수"), r.get("근거", "")
    for n in names:
        best = None
        for r in rules:
            p = r.get("접두")
            if p and n.startswith(p) and (best is None or len(p) > len(best["접두"])): best = r
        if best: return best.get("점수"), best.get("근거", "")
    return None, ""


def ordered(P):
    """상비 요청을 옮길 차례로 → [(이름, 점수 또는 None, 근거)]."""
    t = _jload(P["prio"])
    ok = isinstance(t, dict) and isinstance(t.get("점수"), list)
    if not ok and _state_note(P, "우선순위표", "없음"): _append(P["log"], "우선순위표 없음·읽을 수 없음 — 이름 차례로 옮김")
    if ok: _state_note(P, "우선순위표", "있음")
    rows = []
    for f in standby_list(P):
        sc, why = lookup(t, f, _jload(os.path.join(P["sb"], f), {}) or {}) if ok else (None, "")
        rows.append((f, sc, why))
    rows.sort(key=lambda r: (r[1] if isinstance(r[1], (int, float)) else NOSCORE, 0 if r[0].startswith("0_") else 1, r[0]))
    return rows


def _bad(P, name, why):
    os.makedirs(P["bad"], exist_ok=True)
    try: shutil.move(os.path.join(P["sb"], name), os.path.join(P["bad"], name))
    except Exception: pass
    _append(P["log"], f"불량 빼냄 {name} — {why}")


def _check(P, name):
    """요청이 옮길 만한가 → (요청, 까닭). 요청이 None 이면 불량."""
    j = _jload(os.path.join(P["sb"], name))
    if not isinstance(j, dict) or not j.get("작업"): return None, "읽을 수 없음·「작업」 없음"
    if j.get("끼어들기"): return None, "상비 요청에 「끼어들기」는 쓸 수 없음(본 작업을 끊음)"
    if j.get("작업") == "그리기":
        rn = str(j.get("회차") or "")
        if not os.path.exists(os.path.join(P["orders"], rn + ".json")): return None, f"주문서 없음 주문\\{rn}.json"
    return j, ""


def requeue_cut(P):
    """본 작업의 「끼어들기」로 끊긴 상비 작업을 상비 줄 맨 앞(이름 앞 0_)으로 한 번 되돌림. → 되돌린 개수."""
    st = _jload(P["state"], {}) or {}
    seen = set(st.get("되돌림", []))
    n = 0
    try: lines = open(P["done"], encoding="utf-8", errors="replace").read().splitlines()[-200:]
    except Exception: lines = []
    for ln in lines:
        try: r = json.loads(ln)
        except Exception: continue
        name = str(r.get("이름") or "")
        if not name.startswith(PREFIX) or "끼어들기" not in str(r.get("정리") or ""): continue
        key = name + "|" + str(r.get("끝난때"))
        if key in seen: continue
        seen.add(key)
        req = dict(r.get("요청") or {})
        if not req.get("작업"): continue
        req["_되돌림"] = int(req.get("_되돌림", 0)) + 1
        if req["_되돌림"] > 3: _append(P["log"], f"되돌림 3번 넘어 그만 {name}"); continue
        dst = os.path.join(P["sb"], "0_" + name[len(PREFIX):] + ".json")
        json.dump(req, open(dst, "w", encoding="utf-8"), ensure_ascii=False)
        _append(P["log"], f"되돌림 {name} — 본 작업 끼어들기로 끊겨 상비 줄 맨 앞으로({os.path.basename(dst)})"); n += 1
    if n or len(seen) != len(st.get("되돌림", [])):
        st["되돌림"] = sorted(seen)[-300:]
        try: json.dump(st, open(P["state"], "w", encoding="utf-8"), ensure_ascii=False)
        except Exception: pass
    return n


def low_alert(P):
    n = len(standby_list(P))
    if n < LOW:
        open(P["low"], "w", encoding="utf-8").write(
            f"{_now()} 상비 줄 {n}개 남음(기준 {LOW}개). art/상비작업.json 의 우선순위대로 주문·요청을 채워 주세요.\n"
            f"채우는 도구: python tools/art/도구/상비주문.py 만들기 <날짜표> (저장소) → 상비요청\\ 와 주문\\ 로 옮김\n")
    elif os.path.exists(P["low"]):
        try: os.remove(P["low"])
        except Exception: pass
    return n


def _state_note(P, key, val):
    """같은 알림을 5분마다 되풀이해 적지 않게, 바뀔 때만 True."""
    st = _jload(P["state"], {}) or {}
    if st.get(key) == val: return False
    st[key] = val
    try: json.dump(st, open(P["state"], "w", encoding="utf-8"), ensure_ascii=False)
    except Exception: pass
    return True


def side_busy(P, now=None):
    """곁줄이 3060 으로 그리는 중인가 → (표시 또는 None, 까닭). lanes 를 못 불러오면 곁줄을 모르는 것으로(예전과 같음)."""
    if LN is None: return None, "lanes 못 불러옴 — 곁줄 확인 안 함"
    return LN.side_lane(P["side"], now)


def uses_3060(j):
    """그림 줄로 갈(3060 을 쓰는) 요청인가 — 처리기와 같은 줄 판정. lanes 가 없으면 「실행」 아닌 것은 모두 그림 줄로(안전 쪽)."""
    if LN is None: return (j or {}).get("작업") != "실행"
    lane, _, v = LN.lane_of(j)
    return lane == "그림" or bool(v)


def feed_once(P, settle=SETTLE, now=None, auto_prio=True):
    """한 번 보고 → 결과 글. 옮길 때가 되면 하나만 옮김(우선순위표 점수가 낮은 것부터)."""
    os.makedirs(P["sb"], exist_ok=True)
    requeue_cut(P)
    둘째옮김 = to_second_lane(P)   # 본 줄 바쁨과 상관없이 먼저(3060 을 안 쓰므로 본 줄 사정을 기다릴 까닭이 없음)
    if auto_prio: refresh_priority(P)
    left = low_alert(P)
    if 둘째옮김 and not standby_list(P): return f"둘째 줄로 {len(둘째옮김)}개 옮김({', '.join(둘째옮김)}) · 상비 줄 비었음"
    age = watch_age(P, now)
    if age is None or age > WATCH_STALE:
        msg = "감시 멈춤 — 감시중.json " + ("없음" if age is None else f"{age / 60:.0f}분째 안 바뀜") + ", 옮기지 않음"
        if _state_note(P, "감시", "멈춤"): _append(P["log"], msg)
        return msg
    if _state_note(P, "감시", "살아 있음"): _append(P["log"], "감시 다시 살아남")
    busy, why = main_busy(P, now)
    if busy: return "본 작업 우선 — " + why
    if not left: return "상비 줄 비었음"
    if settle:   # art_jobs 가 요청을 「끝」으로 옮긴 뒤 진행중.json 을 쓰기 전의 틈을 빈 줄로 잘못 보지 않게 한 번 더 봄
        time.sleep(settle)
        busy, why = main_busy(P)
        if busy: return "본 작업 우선 — " + why
    side, side_why = side_busy(P, now)
    if side is None and "갱신 없음" in side_why and _state_note(P, "곁줄", "죽은 표시"): _append(P["log"], side_why)
    if side is not None: _state_note(P, "곁줄", "도는 중")
    held = 0
    for name, sc, swhy in ordered(P):
        j, why = _check(P, name)
        if j is None: _bad(P, name, why); continue
        if side is not None and uses_3060(j): held += 1; continue   # 곁줄이 3060 으로 그리는 중 — 3060 일은 그대로 두고 다음 차례로
        dst = os.path.join(P["req"], PREFIX + name)
        if os.path.exists(dst): _bad(P, name, "본 줄에 같은 이름이 이미 있음"); continue
        if main_runnable(P) or os.path.exists(P["running"]): return "본 작업 우선 — 옮기기 직전에 본 요청이 들어옴"
        shutil.move(os.path.join(P["sb"], name), dst)
        t = time.time() + FUTURE
        try: os.utime(dst, (t, t))
        except Exception: pass
        left = low_alert(P)
        pr = f"점수 {sc} — {swhy}" if sc is not None else "우선순위표에 없음(맨 뒤 차례)"
        _append(P["log"], f"옮김 {name} → 요청\\{PREFIX + name} {json.dumps(j, ensure_ascii=False)} (남은 상비 {left}개 · {pr})")
        return f"옮김 {name}(남은 상비 {left}개 · {pr[:60]})" + (f" · {side_why} — 3060 일 {held}개는 남김" if held else "")
    if held: return f"곁줄 우선 — {side_why}, 3060 일 {held}개는 옮기지 않음"
    return "옮길 만한 상비 요청 없음"


def run(art=None, settle=SETTLE, auto_prio=True):
    P = paths(art)
    os.makedirs(P["sb"], exist_ok=True)
    try:
        if os.path.exists(P["lock"]) and time.time() - os.path.getmtime(P["lock"]) > LOCK_STALE: os.remove(P["lock"])
        fd = os.open(P["lock"], os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, str(os.getpid()).encode()); os.close(fd)
    except FileExistsError:
        _append(P["runlog"], "다른 상비 줄 실행이 도는 중 — 끝냄"); return "다른 실행이 도는 중"
    try:
        try: res = feed_once(P, settle, auto_prio=auto_prio)
        except Exception as e: res = f"오류 {type(e).__name__}: {str(e)[:200]}"; _append(P["log"], res)
        _append(P["runlog"], res); _trim(P["runlog"])
        return res
    finally:
        try: os.remove(P["lock"])
        except Exception: pass


def status(art=None):
    P = paths(art); L = ordered(P)
    print(f"상비 줄 {len(L)}개 — 나갈 차례" + (" (부족 알림 켜짐)" if os.path.exists(P["low"]) else ""))
    for n, sc, why in L[:30]: print(f"  {sc if sc is not None else '표에 없음':>10}  {n:34s} {why[:70]}")
    try: print("마지막 기록:", open(P["log"], encoding="utf-8").read().splitlines()[-5:])
    except Exception: pass


# ───────────────────────── 자체 검사(임시 폴더로 흉내) ─────────────────────────
def self_test():
    import tempfile
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    d = tempfile.mkdtemp(prefix="sb_"); P = paths(d)
    os.makedirs(os.path.join(P["req"], "기록")); os.makedirs(P["sb"]); os.makedirs(P["orders"])
    w = lambda p, j: json.dump(j, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    touch_watch = lambda age=0: (w(P["watch"], {"pid": 1}), os.utime(P["watch"], (time.time() - age,) * 2))
    for i in range(22):
        w(os.path.join(P["orders"], f"상비시험_{i:02d}.json"), [{"id": "x"}])
        w(os.path.join(P["sb"], f"P1_{i:02d}_시험.json"), {"작업": "그리기", "회차": f"상비시험_{i:02d}", "단계": "완성"})
    feed = lambda: run(d, settle=0, auto_prio=False)

    # 감시 없음·멈춤
    r = feed(); must("감시 멈춤" in r and not main_queue(P), "감시중.json 이 없으면 옮기지 않음")
    touch_watch(11 * 60); r = feed()
    must("감시 멈춤" in r and not main_queue(P), "감시중.json 이 10분 넘게 안 바뀌면 옮기지 않음")
    log = open(P["log"], encoding="utf-8").read()
    must(log.count("감시 멈춤") == 1, "감시 멈춤은 바뀔 때 한 번만 기록(5분마다 되풀이 안 함)")

    # 본 줄에 일이 있으면 끼어들지 않음
    touch_watch(0); w(os.path.join(P["req"], "본작업.json"), {"작업": "그리기", "회차": "본편4"})
    r = feed(); must(r.startswith("본 작업 우선") and len(standby_list(P)) == 22, "본 줄에 요청이 있으면 끼어들지 않음")
    os.remove(os.path.join(P["req"], "본작업.json")); w(P["running"], {"이름": "본작업", "pid": 1})
    r = feed(); must(r.startswith("본 작업 우선") and len(standby_list(P)) == 22, "진행중.json 이 있으면 끼어들지 않음")
    os.remove(P["running"]); open(P["jlock"], "w").close()
    r = feed(); must(r.startswith("본 작업 우선"), "감시 프로그램이 요청을 집는 중(잠금)이면 기다림")
    os.remove(P["jlock"])

    # 2026-12-01 공정표 빈틈: 「준비됨」을 기다리는 공정표 요청만 있으면 빈 줄로 보고 보조 일감을 옮김
    gate = os.path.join(P["req"], "5_공정03_3그리기.json")
    w(gate, {"작업": "실행", "파일": "컷그리기요청", "인자": ["시작"], "준비됨": [{"파일": "입체/없는기록.json", "칸": "전체"}], "공정": {"조각": "03"}})
    must(main_runnable(P) == [] and main_queue(P) == ["5_공정03_3그리기.json"], "준비 안 된 공정표 요청은 「지금 돌 수 있는 요청」이 아님")
    os.makedirs(os.path.join(d, "입체"), exist_ok=True); w(os.path.join(d, "입체", "없는기록.json"), {"전체": 1})
    must(main_runnable(P) == ["5_공정03_3그리기.json"], "준비되면 본 작업으로 셈(보조를 더 옮기지 않음)")
    os.remove(os.path.join(d, "입체", "없는기록.json"))

    # 비었으면 하나만, 이름 차례로, 수정 시각은 뒤로
    r = feed(); q = [x for x in main_queue(P) if x.startswith(PREFIX)]
    must(q == [PREFIX + "P1_00_시험.json"] and len(standby_list(P)) == 21, "본 줄이 비면(준비 안 된 공정표 요청만 있어도) 이름 차례 첫 요청 하나만 옮김")
    os.remove(gate)
    must(os.path.getmtime(os.path.join(P["req"], q[0])) > time.time() + 86400, "옮긴 요청의 수정 시각을 뒤로(본 요청이 먼저 집힘)")
    must("옮김 P1_00_시험.json" in open(P["log"], encoding="utf-8").read(), "옮긴 기록을 기록.txt 에")
    r = feed(); must(r.startswith("본 작업 우선") and len(main_queue(P)) == 1, "옮긴 요청이 아직 줄에 있으면 더 옮기지 않음(한 번에 하나)")
    os.remove(os.path.join(P["req"], q[0]))
    must(not os.path.exists(P["low"]), "상비 줄이 20개 이상이면 부족 알림 없음")
    feed(); os.remove(os.path.join(P["req"], main_queue(P)[0]))
    must(len(standby_list(P)) == 20 and not os.path.exists(P["low"]), "20개면 아직 알림 없음")
    feed(); os.remove(os.path.join(P["req"], main_queue(P)[0]))
    must(os.path.exists(P["low"]) and "19개" in open(P["low"], encoding="utf-8").read(), "20개 아래로 줄면 부족.txt")
    w(os.path.join(P["sb"], "P9_채움.json"), {"작업": "그리기", "회차": "상비시험_00", "단계": "완성"}); feed()
    must(os.path.exists(P["low"]), "옮기면서 다시 19개 → 알림 유지")
    for i in range(3): w(os.path.join(P["sb"], f"P9_더채움{i}.json"), {"작업": "그리기", "회차": "상비시험_00", "단계": "완성"})
    os.remove(os.path.join(P["req"], main_queue(P)[0])); low_alert(P)
    must(not os.path.exists(P["low"]), "다시 20개 이상으로 채우면 부족.txt 지움")

    # 불량 요청은 빼고 다음 것
    for f in standby_list(P): os.remove(os.path.join(P["sb"], f))
    open(os.path.join(P["sb"], "A_깨짐.json"), "w").write("{깨짐")
    w(os.path.join(P["sb"], "B_주문없음.json"), {"작업": "그리기", "회차": "없는회차", "단계": "완성"})
    w(os.path.join(P["sb"], "C_끼어들기.json"), {"작업": "그리기", "끼어들기": True})
    w(os.path.join(P["sb"], "D_정상.json"), {"작업": "그리기", "회차": "상비시험_01", "단계": "완성"})
    feed()
    must(main_queue(P) == [PREFIX + "D_정상.json"] and sorted(os.listdir(P["bad"])) == ["A_깨짐.json", "B_주문없음.json", "C_끼어들기.json"],
         "읽을 수 없음·주문서 없음·끼어들기 요청은 불량으로 빼고 다음 정상 요청을 옮김")
    os.remove(os.path.join(P["req"], main_queue(P)[0]))

    # 끼어들기로 끊긴 상비 작업 되돌림(한 번만)
    rec = {"이름": PREFIX + "P1_05_시험", "요청": {"작업": "그리기", "회차": "상비시험_05", "단계": "완성"}, "정리": "끼어들기 요청으로 끝냄", "끝난때": "2026-12-01 10:00:00"}
    open(P["done"], "a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n")
    w(os.path.join(P["req"], "본작업.json"), {"작업": "그리기"}); feed(); feed()
    must(standby_list(P).count("0_P1_05_시험.json") == 1, "끼어들기로 끊긴 상비 작업은 상비 줄 맨 앞에 한 번만 되돌림")
    os.remove(os.path.join(P["req"], "본작업.json")); feed()
    must(main_queue(P) == [PREFIX + "0_P1_05_시험.json"], "되돌린 요청이 다음 차례")

    # 잠금: 동시에 두 번 돌지 않음
    open(P["lock"], "w").close(); r = run(d, settle=0, auto_prio=False)
    must(r == "다른 실행이 도는 중", "잠금이 있으면 두 번째 실행은 바로 끝남")
    os.utime(P["lock"], (time.time() - LOCK_STALE - 5,) * 2); r = run(d, settle=0, auto_prio=False)
    must(r != "다른 실행이 도는 중" and not os.path.exists(P["lock"]), "10분 넘은 죽은 잠금은 치우고 돎")
    must(os.path.exists(P["runlog"]) and len(open(P["runlog"], encoding="utf-8").read().splitlines()) >= 10, "실행마다 실행기록.txt 한 줄")

    # 틈 기다림: 두 번째 볼 때 본 작업이 생기면 물러남
    for f in main_queue(P): os.remove(os.path.join(P["req"], f))
    w(os.path.join(P["sb"], "E_틈.json"), {"작업": "그리기", "회차": "상비시험_02", "단계": "완성"})
    import threading
    threading.Timer(0.3, lambda: w(P["running"], {"이름": "본작업"})).start()
    r = feed_once(P, settle=1, auto_prio=False)
    must(r.startswith("본 작업 우선") and "E_틈.json" in standby_list(P), "art_jobs 가 진행중.json 을 쓰는 틈에도 끼어들지 않음(두 번 봄)")

    # 2026-12-02(대표 지시): 둘째 줄(1050·CPU)이 이미 할 줄 아는 작업은 본 줄 사정과 상관없이 둘째요청\ 으로 바로 옮김
    for f in main_queue(P): os.remove(os.path.join(P["req"], f))
    for f in standby_list(P): os.remove(os.path.join(P["sb"], f))
    w(P["running"], {"이름": "딴일"})   # 본 줄이 바빠도
    w(os.path.join(P["sb"], "F_채점.json"), {"작업": "채점", "회차": "상비시험_03", "단계": "완성"})
    w(os.path.join(P["sb"], "G_깊이.json"), {"작업": "깊이", "회차": "상비시험_04"})
    w(os.path.join(P["sb"], "H_그리기.json"), {"작업": "그리기", "회차": "상비시험_05", "단계": "완성"})
    r = feed_once(P, settle=0, auto_prio=False)
    must(sorted(os.listdir(P["l2"])) == ["F_채점.json", "G_깊이.json"] and "F_채점.json" not in standby_list(P) and "G_깊이.json" not in standby_list(P),
         "채점·깊이는 본 줄이 바빠도 즉시 둘째요청\\ 으로(3060 안 거침) — " + r)
    must("H_그리기.json" in standby_list(P) and not os.path.exists(os.path.join(P["req"], PREFIX + "H_그리기.json")),
         "그리기는 그대로 상비 줄에 남아 본 줄 차례를 기다림(둘째 줄이 못 하는 일)")
    must("둘째 줄로 옮김 F_채점.json" in open(P["log"], encoding="utf-8").read(), "옮긴 기록을 기록.txt 에(까닭 포함)")
    os.remove(P["running"])
    for i in range(5):
        w(os.path.join(P["sb"], f"I_넘침{i}.json"), {"작업": "채점", "회차": "상비시험_06", "단계": "완성"})
    feed_once(P, settle=0, auto_prio=False)
    must(len(os.listdir(P["l2"])) <= 5, "한 번에 최대 3개만 둘째 줄로(쌓아 두지 않음, 기존 둘 포함 과하지 않게)")

    shutil.rmtree(d, ignore_errors=True)

    # 곁줄 인지(2026-12-01): 곁줄이 그리는 중이면 3060 일은 안 옮김 · 죽은 표시는 무시 · 표시·표본 파일은 요청 아님
    if LN is None: must(False, "lanes.py 를 못 불러옴(곁줄 확인 불가)")
    else:
        d = tempfile.mkdtemp(prefix="sbs_"); P = paths(d)
        os.makedirs(os.path.join(P["req"], "기록")); os.makedirs(P["sb"]); os.makedirs(P["orders"]); touch_watch(0)
        w(os.path.join(P["orders"], "상비시험_g.json"), [{"id": "x"}])
        w(os.path.join(P["sb"], "P1_01_그리기.json"), {"작업": "그리기", "회차": "상비시험_g", "단계": "완성"})
        w(P["side"], {"이름": "P0_곁", "pid": os.getpid(), "시작": "22:00:00"})
        w(os.path.join(P["sb"], "곁줄표본.json"), [{"t": 1, "use": 10, "mb": 3000}])
        r = feed()
        must(r.startswith("곁줄 우선") and not main_queue(P) and "P1_01_그리기.json" in standby_list(P), f"곁줄이 3060 으로 그리는 중이면 그리기를 안 옮김({r})")
        must(os.path.exists(P["side"]) and os.path.exists(os.path.join(P["sb"], "곁줄표본.json")) and not os.path.isdir(P["bad"]),
             "곁줄 표시·표본 파일을 요청으로 읽어 불량으로 빼지 않음(예전 결함)")
        must("곁줄.json" not in standby_list(P) and "곁줄표본.json" not in standby_list(P), "곁줄 표시·표본은 상비 줄 개수에 안 셈")
        w(os.path.join(P["sb"], "P2_01_받기.json"), {"작업": "본즈시드받기"})
        r = feed()
        must(main_queue(P) == [PREFIX + "P2_01_받기.json"] and "P1_01_그리기.json" in standby_list(P), f"곁줄 중에도 3060 을 안 쓰는 받기는 옮김({r})")
        for f in main_queue(P): os.remove(os.path.join(P["req"], f))
        os.utime(P["side"], (time.time() - 125,) * 2); r = feed()
        must(main_queue(P) == [PREFIX + "P1_01_그리기.json"], f"곁줄 표시가 120초 넘게 갱신 없으면 죽은 것으로 보고 옮김 — 갇히지 않음({r})")
        must("갱신 없음" in open(P["log"], encoding="utf-8").read(), "죽은 곁줄 표시를 무시한 사실을 기록.txt 에 남김")
        for f in main_queue(P): os.remove(os.path.join(P["req"], f))
        w(os.path.join(P["sb"], "P1_02_그리기.json"), {"작업": "그리기", "회차": "상비시험_g", "단계": "완성"})
        w(P["side"], {"이름": "P0_곁", "pid": 99999999}); r = feed()
        must(main_queue(P) == [PREFIX + "P1_02_그리기.json"], f"표시가 새것이어도 곁줄 painter 가 끝났으면 옮김({r})")
        shutil.rmtree(d, ignore_errors=True)

    # 공정 우선순위표(2026-12-01): 이름 차례가 아니라 1화 컷 순서 점수로
    d = tempfile.mkdtemp(prefix="sbp_"); P = paths(d)
    os.makedirs(os.path.join(P["req"], "기록")); os.makedirs(P["sb"]); os.makedirs(P["orders"]); touch_watch(0)
    q = lambda: [f for f in main_queue(P)]
    clear = lambda: [os.remove(os.path.join(P["req"], f)) for f in main_queue(P)]
    for n in ("P1_01_표정_sae", "P2_01_설정_mil", "P3_01_소품_4", "P1_02_눈입_rang", "모르는일"):
        w(os.path.join(P["orders"], f"상비시험_{n}.json"), [{"id": "x"}])
        w(os.path.join(P["sb"], n + ".json"), {"작업": "그리기", "회차": f"상비시험_{n}", "단계": "완성"})
    feed()
    must(q() == [PREFIX + "P1_01_표정_sae.json"], "우선순위표가 없으면 예전처럼 이름 차례")
    must("우선순위표 없음" in open(P["log"], encoding="utf-8").read(), "표가 없다는 사실을 기록.txt 에 적음")
    clear()
    w(P["prio"], {"형식": "상비 우선순위표 1", "점수": [{"이름": "눈입_rang", "점수": 1230, "근거": "03-5 대사"},
                                                    {"이름": "설정_mil", "점수": 90990, "근거": "곁가지"}, {"이름": "소품_4", "점수": 98004, "근거": "곁가지"}]})
    feed(); must(q() == [PREFIX + "P1_02_눈입_rang.json"], "표가 있으면 점수가 가장 낮은 요청(눈입_rang)을 이름 차례보다 먼저")
    must("점수 1230" in open(P["log"], encoding="utf-8").read(), "옮긴 기록에 점수와 근거를 남김")
    clear(); feed(); must(q() == [PREFIX + "P2_01_설정_mil.json"], "다음은 곁가지 중 점수 낮은 것(90990 < 98004)")
    clear(); feed(); must(q() == [PREFIX + "P3_01_소품_4.json"], "그다음 98004")
    clear(); feed(); must(q() == [PREFIX + "모르는일.json"], "표에 없는 요청은 맨 뒤")
    must("우선순위.json" not in os.listdir(P["bad"]) if os.path.isdir(P["bad"]) else True, "우선순위.json 은 요청으로 보지 않음(불량으로 빼지 않음)")
    must(os.path.exists(P["prio"]) and "우선순위.json" not in standby_list(P), "우선순위.json 은 상비 줄 개수에 안 셈")
    clear()
    # 끊겨 되돌아온 0_ 요청도 점수를 따름(곁가지가 1화 일을 앞지르지 않음), 같은 점수면 0_ 먼저
    w(os.path.join(P["sb"], "0_설정_mil.json"), {"작업": "그리기", "회차": "상비시험_P2_01_설정_mil", "단계": "완성"})
    w(os.path.join(P["sb"], "P1_09_눈입_rang.json"), {"작업": "그리기", "회차": "상비시험_P1_02_눈입_rang", "단계": "완성"})
    w(os.path.join(P["sb"], "0_눈입_rang.json"), {"작업": "그리기", "회차": "상비시험_P1_02_눈입_rang", "단계": "완성"})
    feed(); must(q() == [PREFIX + "0_눈입_rang.json"], "같은 점수면 끊겼던 0_ 요청이 먼저, 0_ 곁가지는 1화 일 뒤")
    clear(); shutil.rmtree(d, ignore_errors=True)

    # 컷표가 바뀌면 표를 저절로 다시 계산(공정우선순위.py 가 있을 때)
    GS = _gs()
    if GS is None: must(True, "공정우선순위.py 없음 — 자동 다시 계산 시험은 건너뜀")
    else:
        d = tempfile.mkdtemp(prefix="sbq_"); P = paths(d)
        os.makedirs(os.path.join(P["req"], "기록")); os.makedirs(P["sb"]); os.makedirs(P["orders"]); touch_watch(0)
        g = os.path.join(d, "구성.json")
        w(g, {"형식": "공정우선순위 구성 1", "그림": {"k1": {"장소": "거리", "배치인물": ["sae"], "얼굴": ["sae"], "소품": [], "검수": {"등급": "다시 그리기", "대상": "인물만"}}},
              "물건": {}, "대사": {}, "소품주문": {}, "배역화": {}, "인물설정": ["sae", "mil"]})
        cp = os.path.join(d, "시사", "s01L_시사_컷표.json"); os.makedirs(os.path.dirname(cp))
        cuts = {"컷": [{"컷": "03-1", "갈래": "감정", "그림": "k1", "등급": "다시 그리기", "시작초": 0, "길이초": 3}], "자막": []}
        w(cp, cuts)
        for n in ("P1_01_설정_mil", "P1_02_표정_sae"):
            w(os.path.join(P["orders"], f"상비시험_{n}.json"), [{"id": "x"}])
            w(os.path.join(P["sb"], n + ".json"), {"작업": "그리기", "회차": f"상비시험_{n}", "단계": "완성"})
        r1 = refresh_priority(P, guseong=g)
        must("다시 계산" in r1 and [x[0] for x in ordered(P)][0] == "P1_02_표정_sae.json", "표가 없으면 계산 → 1화 컷에 필요한 표정_sae 가 곁가지 설정_mil 보다 먼저")
        must(refresh_priority(P, guseong=g) == "", "컷표가 그대로면 다시 계산하지 않음")
        cuts["컷"][0]["등급"] = "통과"; w(cp, cuts)
        r2 = refresh_priority(P, guseong=g)
        must("컷표가 바뀜" in r2 and [x[0] for x in ordered(P)][0] == "P1_01_설정_mil.json", "컷표가 바뀌면(컷이 통과) 다시 계산해 순서가 바뀜")
        shutil.rmtree(d, ignore_errors=True)
    print("자체 검사", "통과" if ok else "실패")
    return ok


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else ""
    if a == "자체검사": sys.exit(0 if self_test() else 1)
    elif a == "상태": status()
    else: print(run())
