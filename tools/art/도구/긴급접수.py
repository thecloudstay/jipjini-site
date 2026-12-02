# -*- coding: utf-8 -*-
r"""긴급 접수 — 그리기 실패·판단필요·재시도 실패를 「긴급 표」로 묶어 감독(클라우드)이 바로 원인을 캘 수 있게 증거를 모은다(2026-12-02 감독).

왜: 실패가 감시 기록 한 줄로만 남아, 감독이 볼 때마다 기록·요청·묶음 요약을 손으로 찾아야 했다. 이 도구가 실패 한 건마다
    증거(요청 내용·기록 끝부분·컷 그리기 묶음 요약·공정 판단필요)를 한 파일로 묶어 기록\긴급\열림\ 에 둔다.

쓰기:
  python 긴급접수.py            새 실패를 접수하고 열린 표 요약(기록\긴급\요약.json)을 씀
  python 긴급접수.py 닫기 <표이름> <원인> <고친것>     고친 뒤 닫음(기록\긴급\닫힘\ 으로 옮기고 원인·처방을 적음)
  python 긴급접수.py 자체검사

접수 기준: 요청\기록\감시_기록.txt 의 「판단필요」 줄(다시 돌려도 실패)과 「종료 값 N — 바로 한 번 다시 넣음」 줄.
같은 일감(실패재시도 꼬리 뗀 이름)이 열려 있으면 횟수만 올림 — 표가 불어나지 않게.
"""
import glob, json, os, re, shutil, sys, time

ART = os.environ.get("ART_TRAIN") or r"D:\art_train"


def P(art=None):
    a = art or ART
    return {"감시": os.path.join(a, "요청", "기록", "감시_기록.txt"), "기록": os.path.join(a, "요청", "기록"), "끝": os.path.join(a, "요청", "끝"),
            "열림": os.path.join(a, "기록", "긴급", "열림"), "닫힘": os.path.join(a, "기록", "긴급", "닫힘"), "자리": os.path.join(a, "기록", "긴급", "읽은자리.json"),
            "요약": os.path.join(a, "기록", "긴급", "요약.json"), "컷": os.path.join(a, "기록", "컷그리기"), "판단": os.path.join(a, "기록", "공정_판단필요.json")}


def _load(p, d=None):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return d


def _dump(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)


def _tail(p, n=2500):
    try:
        with open(p, encoding="utf-8", errors="replace") as f: return f.read()[-n:]
    except Exception: return None


LINE = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) (판단필요: )?(.+?): (.*)$")


def base(name): return re.sub(r"(_실패재시도)+$", "", name)


def safe(name): return re.sub(r'[\\/:*?"<>|]', "_", name)[:120]


def parse(text):
    """감시 기록 → [(때, 일감, 판단필요?, 내용)] — 실패 줄만."""
    out = []
    for ln in text.splitlines():
        m = LINE.match(ln.strip())
        if not m: continue
        when, flag, name, msg = m.groups()
        if flag or "종료 값" in msg or "실패" in msg: out.append((when, name.strip(), bool(flag), msg))
    return out


def evidence(name, p):
    ev = {"요청": _load(os.path.join(p["끝"], name + ".json")), "기록끝": _tail(os.path.join(p["기록"], name + ".txt"))}
    b = base(name)
    if b != name: ev["첫시도기록끝"] = _tail(os.path.join(p["기록"], b + ".txt"), 1200)
    rq = ev["요청"] or {}
    if rq.get("파일") == "컷그리기요청" or "컷그리기" in name:
        mds = sorted(glob.glob(os.path.join(p["컷"], "1*.md")), key=os.path.getmtime)
        if mds:
            ev["컷그리기_최근묶음"] = os.path.basename(mds[-1]); txt = _tail(mds[-1], 100000) or ""
            ev["컷그리기_요약"] = "\n".join([l for l in txt.splitlines() if l and "이미 합격" not in l][:40])
    return ev


IDLE_NAME = "3060_놀고_있음"


def idle_ticket(art, p):
    """2026-12-02 감독(대표 「3060 11번 노는 동안 보고도 없다」): 3060 이 연속 두 번(약 10분) 놀면 실패가 아니어도 긴급 표로 접수한다.
    순찰이 한 번 더 갱신될 때마다 횟수 +1(30초마다 접수해도 불어나지 않음). 다시 바빠지면 표를 닫는다(원인 「스스로 풀림」)."""
    a = art or ART; ip = os.path.join(a, "기록", "놀고있음.json"); st = _load(ip)
    tp = os.path.join(p["열림"], IDLE_NAME + ".json"); t = _load(tp)
    if not st: return []
    n = int((st.get("횟수") or {}).get("그래픽카드", 0)); 갱신 = st.get("갱신")
    if n < 2:
        if t is not None: close(IDLE_NAME, "스스로 풀림(3060 다시 바쁨)", "-", art)
        return []
    if t is None: t = {"표": IDLE_NAME, "일감": IDLE_NAME, "처음": 갱신, "횟수": 0, "판단필요": True, "줄": [], "지킴": 갱신}
    if t.get("지킴") != 갱신 or t["횟수"] == 0:
        t["횟수"] += 1; t["지킴"] = 갱신; t["마지막"] = 갱신
        t["줄"] = (t["줄"] + [f"{갱신} 3060 놀고 있음 연속 {n}회: " + "; ".join((st.get('지금') or {}).get('남는자리') or [])[:200]])[-8:]
    sb = os.path.join(a, "상비요청"); 상비 = len([f for f in os.listdir(sb) if f.endswith(".json") and f != "상태.json"]) if os.path.isdir(sb) else 0
    t["증거"] = {"놀고있음": st, "상비줄": 상비, "감독요약": _load(os.path.join(a, "기록", "감독요약.json")),
               "해야할일": "상비 줄을 공정 우선순위(공정우선순위.py 구성)대로 채우고, 줄이 비어 있는 까닭(막힌 요청·거부)을 풀어라. 일감을 넣어 3060 이 실제로 바빠지는 것을 확인한 뒤 닫는다."}
    _dump(tp, t); return [IDLE_NAME]


def collect(art=None):
    p = P(art); pos = _load(p["자리"], {}) or {}
    try:
        with open(p["감시"], encoding="utf-8", errors="replace") as f: text = f.read()
    except Exception: text = ""
    start = int(pos.get("자리") or 0)
    if start > len(text): start = 0   # 기록이 새로 시작됨
    new = parse(text[start:]); made = []
    for when, name, flag, msg in new:
        tp = os.path.join(p["열림"], safe(base(name)) + ".json"); t = _load(tp)
        if t is None:
            t = {"표": safe(base(name)), "일감": base(name), "처음": when, "횟수": 0, "판단필요": False, "줄": []}
        t["횟수"] += 1; t["마지막"] = when; t["판단필요"] = t["판단필요"] or flag
        t["줄"] = (t["줄"] + [f"{when} {name}: {msg}"])[-8:]
        t["증거"] = evidence(name, p)
        _dump(tp, t); made.append(t["표"])
    _dump(p["자리"], {"자리": len(text), "때": time.strftime("%Y-%m-%d %H:%M:%S")})
    try: made += idle_ticket(art, p)
    except Exception as e: print("놀고 있음 접수 오류", e, flush=True)
    opened = [_load(f) for f in sorted(glob.glob(os.path.join(p["열림"], "*.json")))]
    opened = [t for t in opened if t]
    s = {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "새로접수": sorted(set(made)), "열린표": len(opened),
         "급한것": [t["표"] for t in opened if t.get("판단필요")],
         "목록": [{"표": t["표"], "횟수": t["횟수"], "판단필요": t.get("판단필요"), "마지막": t.get("마지막"), "마지막줄": (t.get("줄") or [""])[-1]} for t in opened],
         "공정_판단필요": _load(p["판단"])}
    _dump(p["요약"], s)
    return s


def close(name, cause, fix, art=None):
    p = P(art); src = os.path.join(p["열림"], safe(name) + ".json"); t = _load(src)
    if t is None: print("그런 표 없음: " + name); return 1
    t.update(원인=cause, 고친것=fix, 닫은때=time.strftime("%Y-%m-%d %H:%M:%S"))
    _dump(os.path.join(p["닫힘"], time.strftime("%m%d_%H%M%S_") + safe(name) + ".json"), t); os.remove(src)
    collect(art); return 0


def selftest():
    import tempfile
    bad = []
    def must(c, m): print(("통과 " if c else "실패 ") + m, flush=True); c or bad.append(m)
    d = tempfile.mkdtemp(prefix="긴급_"); p = P(d)
    os.makedirs(p["기록"]); os.makedirs(p["끝"])
    log = ("2026-12-02 01:05:12 4_본편_그리기_04-1_04-7: 종료 값 1 — 바로 한 번 다시 넣음(4_본편_그리기_04-1_04-7_실패재시도)\n"
           "2026-12-02 01:05:42 판단필요: 4_본편_그리기_04-1_04-7_실패재시도: 다시 돌려도 실패(종료 값 1) — 기록 끝부분을 볼 것\n"
           "2026-12-02 01:16:45 그림 줄 보조 일감 상비_0 을 주공정 9_x 에 양보(끝내고 상비 줄로 되돌림)\n")
    open(p["감시"], "w", encoding="utf-8").write(log)
    open(os.path.join(p["기록"], "4_본편_그리기_04-1_04-7_실패재시도.txt"), "w", encoding="utf-8").write("=== 종료 값 1\n")
    _dump(os.path.join(p["끝"], "4_본편_그리기_04-1_04-7_실패재시도.json"), {"작업": "실행", "파일": "컷그리기요청"})
    s = collect(d)
    must(s["열린표"] == 1 and s["급한것"] == ["4_본편_그리기_04-1_04-7"], f"실패 두 줄(첫 시도·재시도)이 표 하나로 묶임 · 양보 줄은 접수 안 함 {s['목록']}")
    t = _load(os.path.join(p["열림"], "4_본편_그리기_04-1_04-7.json"))
    must(t["횟수"] == 2 and t["증거"]["기록끝"] and t["증거"]["요청"]["파일"] == "컷그리기요청", "표에 횟수·기록 끝·요청 내용이 담김")
    s2 = collect(d); must(s2["새로접수"] == [] and s2["열린표"] == 1, "다시 돌려도 같은 줄을 또 접수하지 않음")
    open(p["감시"], "a", encoding="utf-8").write("2026-12-02 02:00:00 판단필요: 9_뼈대전체_식탁_밤_실패재시도: 다시 돌려도 실패(종료 값 1)\n")
    s3 = collect(d); must(s3["새로접수"] == ["9_뼈대전체_식탁_밤"] and s3["열린표"] == 2, "새 실패만 접수")
    must(close("9_뼈대전체_식탁_밤", "일부 컷 불합격을 실패 값으로 돌려줌", "배경만 그리는 컷은 통과", d) == 0 and collect(d)["열린표"] == 1
         and len(glob.glob(os.path.join(p["닫힘"], "*.json"))) == 1, "닫으면 닫힘으로 옮기고 원인·처방을 남김")
    ip = os.path.join(d, "기록", "놀고있음.json"); _dump(ip, {"갱신": "2026-12-02 13:00:00", "횟수": {"그래픽카드": 2}, "지금": {"남는자리": ["3060 놀고 있음 3%"]}})
    s4 = collect(d); t4 = _load(os.path.join(p["열림"], IDLE_NAME + ".json"))
    must(IDLE_NAME in s4["새로접수"] and t4 and t4["횟수"] == 1 and t4["판단필요"], "3060 이 두 번 놀면 긴급 표로 접수")
    collect(d); must(_load(os.path.join(p["열림"], IDLE_NAME + ".json"))["횟수"] == 1, "같은 순찰 갱신은 횟수를 올리지 않음")
    _dump(ip, {"갱신": "2026-12-02 13:05:00", "횟수": {"그래픽카드": 3}}); collect(d)
    must(_load(os.path.join(p["열림"], IDLE_NAME + ".json"))["횟수"] == 2, "순찰이 한 번 더 갱신되면 횟수 +1")
    _dump(ip, {"갱신": "2026-12-02 13:10:00", "횟수": {"그래픽카드": 0}}); collect(d)
    must(_load(os.path.join(p["열림"], IDLE_NAME + ".json")) is None, "다시 바빠지면 표를 닫음")
    shutil.rmtree(d, ignore_errors=True)
    print("시험 전부 통과" if not bad else f"시험 실패 {len(bad)}: {bad}"); return 1 if bad else 0


def main(a):
    if a and a[0] == "자체검사": return selftest()
    if a and a[0] == "닫기":
        if len(a) < 4: print(__doc__); return 2
        return close(a[1], a[2], a[3])
    s = collect()
    print(json.dumps({k: s[k] for k in ("때", "새로접수", "열린표", "급한것")}, ensure_ascii=False)); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
