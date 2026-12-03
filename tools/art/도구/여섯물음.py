# -*- coding: utf-8 -*-
r"""여섯 물음 상시 점검 (2026-12-03 감독 지시 20:26, 대표 승인 「응 진행해」).

대표가 찌르지 않아도 공정 단계마다 여섯 물음이 저절로 던져지게 한다.
  ① 왜 놀고 있나(자원)  ② 검수는 하나(검사 사각지대)  ③ 더 작게는 안 되나(크기·비트·캔버스)
  ④ 묶어서는 안 되나(한 번에 여러 개)  ⑤ 동시에는 안 되나(겹쳐 돌리기)  ⑥ 왜 아직 안 했나(이미 가능한데 안 쓰는 것)

3단:
  1단(토큰 0) 숫자 모으기 — 지난 점검 뒤 바뀐 것만: 자원순찰.jsonl(3060·1050·처리 장치·메모리), 끝난작업.jsonl(단계별 걸린 시간·
       대기 시간(요청 파일 만든 때→시작)·줄별 요청 사이 빈 시간), 요청\기록\<일감>.txt(모델 올리기 초·장당 초),
       판정 파일(잘림검사·구도대조·눈검수_감독·등신 선별판정·SDK작업 판정.jsonl), 최근 이슈(CLAUDE.md 「이슈」 줄·이슈대장 새 줄).
  2단(추론) 숫자 + 여섯 물음 + 공정 단계 목록을 에이전트(페이블, 실패하면 오퍼스)에 넘겨 「단계 × 물음」 후보를 JSON 으로 받음.
  3단 기록\여섯물음\후보_<때>.json · 대장.json(이미 한 것·기각·보류·진행 중·새 후보 — 같은 후보를 다시 올리지 않음) ·
       감독용.json(새 후보 수·상위 3개) → 자원순찰 감독요약이 읽어 감독요약.json 「여섯물음」·판단필요에 올림(이 도구도 바로 한 번 덧붙임).
자동 실행은 하지 않는다(후보만 냄, 실행 여부는 감독). 텔레그램 안 보냄. 3060 안 씀. 창 없음.

돌리는 때(자원순찰 감시가 바퀴마다 「때되면」으로 창 없이 부름 — 따로 예약 작업 없음):
  · 아침 09:30~11:30 · 밤 21:30~23:30 에 그 날 그 칸을 아직 안 했으면 한 번
  · 공정 단계가 끝날 때(본편 단계(4_본편_*) 성공 또는 장면 흐름표 「끝」 칸이 늘면) 한 번 — 하루 최대 4번, 점검 사이 20분 이상
  · 에이전트가 실패하면 조용히 그 때를 쓴 것으로 치고 다음 때로(다시 부르지 않음, 알림 없음)

쓰기:
  python 여섯물음.py 때되면        ← 때가 됐을 때만 점검(순찰이 부름)
  python 여섯물음.py 지금 [--부터 "2026-12-03 00:00:00"]   ← 바로 한 번(첫 실행·감독 손)
  python 여섯물음.py 숫자만 [--부터 ...]   ← 1단만, 화면에 숫자
  python 여섯물음.py 대장 <번호> <이미 한 것|기각|보류|진행 중> [메모]   ← 감독이 후보 상태 바꿈
  python 여섯물음.py 자체검사
"""
import glob, io, json, os, re, statistics, sys, time

ART = r"D:\art_train"
HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = ("fable", "opus")          # 페이블 우선(문제 발견·추론 등급), 못 쓰면 오퍼스
SLOTS = {"아침": ("09:30", "11:30"), "밤": ("21:30", "23:30")}
STAGE_PER_DAY, GAP_S, LIMIT_S = 4, 1200, 1500
TF = "%Y-%m-%d %H:%M:%S"
STAGES = ["각본", "콘티", "세트·인형·깊이", "그리기", "자동 검수", "눈검사", "합성·조립", "소리", "최종"]
QUESTIONS = {"①": "왜 놀고 있나(자원)", "②": "검수는 하나(검사 사각지대)", "③": "더 작게는 안 되나(크기·비트·캔버스)",
             "④": "묶어서는 안 되나(한 번에 여러 개)", "⑤": "동시에는 안 되나(겹쳐 돌리기)", "⑥": "왜 아직 안 했나(이미 가능한데 안 쓰는 것)"}
LEDGER_STATES = ("새 후보", "진행 중", "보류", "진행 중·보류", "이미 한 것", "기각")
# 감독이 12-03 저녁 이미 낸 것 — 첫 실행 전에 「진행 중·보류」로 넣어 후보에서 뺌. 낱말: 모두 들어 있으면 같은 후보로 봄
PRELOAD = [("인물 둘레만 그리기(인형 둘레 가면 안만 다시 그림)", ["둘레"], "그리기", "③"),
           ("1050 실행 방식(보조 카드에 깊이·선별·확대 일 싣기)", ["1050"], "세트·인형·깊이", "①"),
           ("모델 디스크(모델 파일 자리·읽기 속도)", ["디스크"], "그리기", "⑥"),
           ("우선순위(공정 우선순위대로 줄 채우기)", ["우선순위"], "그리기", "①"),
           ("깊이 사전 검사(그리기 전에 깊이 지도 검사)", ["깊이", "사전"], "자동 검수", "②"),
           ("전용 인형(인물마다 4.5등신 전용 인형)", ["전용", "인형"], "세트·인형·깊이", "⑥"),
           ("같은 인물 점수(같은 인물인지 점수로 검사)", ["같은", "인물", "점수"], "자동 검수", "②"),
           ("색 지정표 맞춤(설정 색과 그림 색 대조)", ["색", "지정표"], "자동 검수", "②"),
           ("통과 그림 물려주기(통과한 그림을 다음 컷 참고로)", ["통과", "물려"], "그리기", "⑥"),
           ("콘티 규칙(콘티 메뉴얼 규칙 맞춤)", ["콘티", "규칙"], "콘티", "⑥")]


def P(art=None):
    a = art or ART; d = os.path.join(a, "기록", "여섯물음")
    return {"art": a, "dir": d, "상태": os.path.join(d, "상태.json"), "대장": os.path.join(d, "대장.json"), "감독용": os.path.join(d, "감독용.json"),
            "잠금": os.path.join(d, "점검.lock"), "답": os.path.join(d, "에이전트답"),
            "순찰": os.path.join(a, "기록", "자원순찰.jsonl"), "끝난작업": os.path.join(a, "요청", "기록", "끝난작업.jsonl"),
            "요청기록": os.path.join(a, "요청", "기록"), "요청끝": os.path.join(a, "요청", "끝"), "결과": os.path.join(a, "결과"),
            "선별": os.path.join(a, "기록", "SDK작업", "곁자원채우기", "선별판정.jsonl"), "SDK": os.path.join(a, "기록", "SDK작업"),
            "CLAUDE": os.path.join(a, "CLAUDE.md"), "이슈대장": os.path.join(a, "기록", "이슈대장.md"), "감독요약": os.path.join(a, "기록", "감독요약.json")}


def _load(p, d=None):
    try:
        with io.open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return d


def _dump(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True); t = p + ".tmp"
    with io.open(t, "w", encoding="utf-8") as f: json.dump(o, f, ensure_ascii=False, indent=1)
    os.replace(t, p)


def _t(s):
    try: return time.mktime(time.strptime(str(s)[:19], TF))
    except Exception: return None


def _lines(p):
    try:
        with io.open(p, encoding="utf-8", errors="ignore") as f: return f.read().splitlines()
    except OSError: return []


def _med(x): return round(statistics.median(x), 1) if x else None
def _avg(x): return round(sum(x) / len(x), 1) if x else None


# ───────────── 1단: 숫자 모으기(토큰 0) ─────────────
def 자원(p, since):
    rows = []
    for l in _lines(p["순찰"]):
        try: j = json.loads(l)
        except Exception: continue
        t = _t(j.get("때"))
        if t and t >= since: rows.append(j)
    if not rows: return {"표본": 0}
    def card(j, big):
        g = [x for x in j.get("그래픽") or [] if ((x.get("전체MB") or 0) >= 8000) == big] or ([] if not big else (j.get("그래픽") or [])[:1])
        return g[0] if g else None
    u3, m3, u1, cpu, mem, st = [], [], [], [], [], []
    for j in rows:
        a = card(j, True); b = card(j, False)
        if a: u3.append(a.get("평균") or 0); a.get("메모리%") is not None and m3.append(a["메모리%"])
        if b: u1.append(b.get("평균") or 0)
        j.get("CPU평균") is not None and cpu.append(j["CPU평균"]); j.get("메모리%") is not None and mem.append(j["메모리%"])
        st.append(((j.get("3060판정") or {}).get("상태")) or ("놀고 있음" if "그래픽카드" in (j.get("놀고있음") or []) else "바쁨"))
    run = best = 0
    for s in st:
        run = run + 1 if s == "놀고 있음" else 0; best = max(best, run)
    n = len(rows)
    원인 = {}
    for j in rows:
        for w in ((j.get("3060판정") or {}).get("원인") or []): k = w.split("(")[0][:20]; 원인[k] = 원인.get(k, 0) + 1
    return {"표본": n, "구간": [rows[0]["때"], rows[-1]["때"]],
            "3060": {"평균%": _avg(u3), "놀고있음비율": round(st.count("놀고 있음") / n, 2), "덜씀비율": round(st.count("덜 쓰는 중") / n, 2),
                     "가장긴놀음_분": best * 5, "메모리평균%": _avg(m3), "놀음원인": dict(sorted(원인.items(), key=lambda x: -x[1])[:5])},
            "1050": {"평균%": _avg(u1), "25미만비율": round(sum(1 for x in u1 if x < 25) / len(u1), 2) if u1 else None},
            "처리장치": {"평균%": _avg(cpu), "50미만비율": round(sum(1 for x in cpu if x < 50) / len(cpu), 2) if cpu else None},
            "메모리": {"평균%": _avg(mem), "최대%": max(mem) if mem else None}}


def _종류(j):
    r = j.get("요청") or {}; w = r.get("작업") or "?"
    x = r.get("파일") or r.get("단계") or ""
    return f"{w}:{x}" if x else w


def 작업(p, since):
    rows = []
    for l in _lines(p["끝난작업"]):
        try: j = json.loads(l)
        except Exception: continue
        t1 = _t(j.get("끝난때"))
        if t1 and t1 >= since: j["_끝"] = t1; j["_시작"] = j.get("시작초") or _t(j.get("시작")) or t1; rows.append(j)
    kinds, lanes, waits = {}, {}, []
    for j in rows:
        k = kinds.setdefault(_종류(j), {"건": 0, "성공": 0, "걸린초": []})
        k["건"] += 1; k["성공"] += (j.get("결과") == "성공"); k["걸린초"].append(j["_끝"] - j["_시작"])
        lanes.setdefault(j.get("줄") or "그림", []).append(j)
        f = os.path.join(p["요청끝"], (j.get("이름") or "") + ".json")
        try:
            st = os.stat(f); made = getattr(st, "st_birthtime", None) or st.st_ctime   # 같은 드라이브 안 옮김은 만든 때가 남음 ≈ 넣은 때
            if made <= j["_시작"] and j["_시작"] - made < 86400: waits.append((j["_시작"] - made, j.get("이름")))
        except OSError: pass
    빈틈 = {}
    for ln, js in lanes.items():
        js.sort(key=lambda x: x["_시작"]); g = []
        for a, b in zip(js, js[1:]):
            d = b["_시작"] - a["_끝"]
            if d > 0: g.append((d, a.get("이름"), b.get("이름")))
        빈틈[ln] = {"건": len(js), "빈틈합_분": round(sum(x[0] for x in g) / 60, 1), "60초넘는빈틈": sum(1 for x in g if x[0] > 60),
                   "큰빈틈": [f"{round(d / 60, 1)}분 {a}→{b}" for d, a, b in sorted(g, reverse=True)[:3]]}
    return {"끝난일": len(rows), "실패": sum(1 for j in rows if j.get("결과") != "성공"),
            "종류별": {k: {"건": v["건"], "성공": v["성공"], "중앙초": _med(v["걸린초"]), "합_분": round(sum(v["걸린초"]) / 60, 1)}
                    for k, v in sorted(kinds.items(), key=lambda x: -sum(x[1]["걸린초"]))[:12]},
            "줄별빈틈": 빈틈,
            "대기": {"잰건": len(waits), "중앙초": _med([w for w, _ in waits]), "긴대기": [f"{round(w / 60)}분 {n}" for w, n in sorted(waits, reverse=True)[:3]]},
            "_이름": [j.get("이름") for j in rows],
            "_본편끝": sorted({str(j.get("끝난때"))[:10] + " " + "_".join((j.get("이름") or "").split("_")[:3]) for j in rows if (j.get("이름") or "").startswith("4_본편") and j.get("결과") == "성공"})}


RE_LOAD = re.compile(r"(\S+) 모델 올리기 (\d+(?:\.\d+)?)초")
RE_IMG = re.compile(r"^\s*(그리기|읽기|덧칠) (\S+) (\d+(?:\.\d+)?)초")


def 기록시간(p, names):
    loads, imgs = {}, {}
    for n in names[-60:]:
        for l in _lines(os.path.join(p["요청기록"], (n or "") + ".txt")):
            m = RE_LOAD.search(l)
            if m: loads.setdefault(m.group(1), []).append(float(m.group(2))); continue
            m = RE_IMG.match(l)
            if m and "모델" not in m.group(2): imgs.setdefault(m.group(1), []).append(float(m.group(3)))
    return {"모델올리기": {k: {"번": len(v), "중앙초": _med(v), "합초": round(sum(v))} for k, v in loads.items()},
            "장당": {k: {"장": len(v), "중앙초": _med(v), "합초": round(sum(v))} for k, v in imgs.items()}}


def 판정(p, since):
    r = {"잘림": {"검사": 0, "탈락": 0, "폴더": 0}, "구도": {}, "눈검수": {}, "등신": {}, "일꾼판정": {}}
    for f in glob.glob(os.path.join(p["결과"], "*", "*.json")):
        b = os.path.basename(f)
        if b not in ("잘림검사.json", "구도대조.json", "눈검수_감독.json"): continue
        try:
            if os.path.getmtime(f) < since: continue
        except OSError: continue
        j = _load(f, {}) or {}
        if b == "잘림검사.json":
            r["잘림"]["폴더"] += 1; r["잘림"]["검사"] += int(j.get("검사") or 0); r["잘림"]["탈락"] += len(j.get("탈락") or [])
        elif b == "구도대조.json":
            for k, v in (j.get("셈") or {}).items(): r["구도"][k] = r["구도"].get(k, 0) + int(v or 0)
        else:
            for v in (j.get("판정") or {}).values():
                k = v[0] if isinstance(v, list) and v else str(v)[:6]; r["눈검수"][k] = r["눈검수"].get(k, 0) + 1
    for l in _lines(p["선별"]):
        try: j = json.loads(l)
        except Exception: continue
        if (j.get("mtime") or _t(j.get("때")) or 0) >= since: k = j.get("판정") or "?"; r["등신"][k] = r["등신"].get(k, 0) + 1
    for f in glob.glob(os.path.join(p["SDK"], "*", "판정.jsonl")):
        try:
            if os.path.getmtime(f) < since: continue
        except OSError: continue
        c = {}
        for l in _lines(f)[-300:]:
            try: j = json.loads(l)
            except Exception: continue
            t = _t(j.get("때")) if j.get("때") else None
            if t is not None and t < since: continue
            v = j.get("판정") or j.get("결과")
            if isinstance(v, str): c[v[:8]] = c.get(v[:8], 0) + 1
        if c: r["일꾼판정"][os.path.basename(os.path.dirname(f))] = c
    return r


def 이슈(p, seen):
    new = []
    for l in _lines(p["CLAUDE"]):
        if "이슈" in l and l.strip() and l.strip() not in seen: new.append(l.strip())
    for l in _lines(p["이슈대장"]):
        if l.startswith("| ") and not l.startswith("| 번") and "---" not in l[:8] and l.strip() not in seen: new.append(l.strip())
    return new


def 흐름표끝(p):
    n = 0
    for f in glob.glob(os.path.join(p["art"], "기록", "**", "*_요약.json"), recursive=True)[:50]:
        j = _load(f, {}) or {}
        if isinstance(j, dict) and isinstance(j.get("단계별"), dict):
            n += sum(int((v or {}).get("끝") or 0) for v in j["단계별"].values() if isinstance(v, dict))
    return n


def 일꾼(p):
    n, names = 0, []
    for f in glob.glob(os.path.join(p["SDK"], "*", "상태.json")):
        j = _load(f, {}) or {}
        if j.get("상태") == "도는 중": n += 1; names.append(os.path.basename(os.path.dirname(f)))
    return {"도는중": n, "이름": names}


def 숫자(p, since, seen=()):
    w = 작업(p, since); names = w.pop("_이름"); w.pop("_본편끝")
    iss = 이슈(p, set(seen))
    return {"부터": time.strftime(TF, time.localtime(since)), "까지": time.strftime(TF), "자원": 자원(p, since), "작업": w,
            "기록시간": 기록시간(p, names), "판정": 판정(p, since), "일꾼": 일꾼(p),
            "새이슈": [x[:220] for x in iss[-15:]], "_이슈전부": iss}


# ───────────── 대장 ─────────────
def _norm(s): return re.sub(r"[^0-9A-Za-z가-힣]", "", str(s or "")).lower()


def _bi(s):
    s = _norm(s); return {s[i:i + 2] for i in range(len(s) - 1)} or ({s} if s else set())


def 같은후보(c, led):
    """대장에서 같은 후보를 찾음 → 항목 또는 None. ① 에이전트가 적은 겹치는대장 번호 ② 대장 낱말이 모두 들어 있음 ③ 제목 두 글자 묶음 겹침 0.6 이상."""
    text = _norm(" ".join(str(c.get(k) or "") for k in ("제목", "내용")))
    ref = str(c.get("겹치는대장") or "").strip()
    a = _bi(c.get("제목"))
    for e in led.get("항목", []):
        if ref and ref == str(e["번호"]): return e
        if e.get("낱말") and all(_norm(w) in text for w in e["낱말"]): return e
        b = _bi(e.get("제목"))
        if a and b and len(a & b) / min(len(a), len(b)) >= 0.6: return e
    return None


def 대장(p):
    led = _load(p["대장"], None)
    if led is None:
        led = {"설명": "여섯물음 후보 대장 — 같은 후보를 다시 올리지 않게. 상태: " + "·".join(LEDGER_STATES), "항목": []}
        for t, w, s, q in PRELOAD:
            led["항목"].append({"번호": len(led["항목"]) + 1, "제목": t, "낱말": w, "단계": s, "물음": q, "상태": "진행 중·보류",
                              "때": "2026-12-03 20:26", "출처": "감독 12-03 저녁(이미 냄)"})
        _dump(p["대장"], led)
    return led


def 상태바꿈(p, num, st, memo=""):
    led = 대장(p)
    for e in led["항목"]:
        if str(e["번호"]) == str(num):
            e["상태"] = st; e["바뀐때"] = time.strftime(TF); memo and e.update(메모=memo); _dump(p["대장"], led); return e
    return None


# ───────────── 2단: 에이전트 ─────────────
PROMPT = r"""너는 집지니 애니 미술팀 공정의 「여섯 물음」 점검관이다. 아래 숫자(지난 점검 뒤 바뀐 것만, 코드가 모은 것)를 보고
공정 「단계 × 물음」 칸마다 개선 후보를 뽑아라. 도구는 쓰지 말고 아래 숫자만으로 추론한다. 모든 글은 한국어로.

[여섯 물음] {questions}
[공정 단계] {stages}
[자원] 3060(12GB, 그림 전용) · 1050(2GB, 깊이 지도·선별·확대·얼굴·영상 압축) · 처리 장치(소리·판정·조립·블렌더) · 본체 메모리 40GB(모델 미리 읽기·층 합성). 시험 그림은 한 묶음 5장 이내.

[숫자]
{numbers}

[이미 대장에 있는 것 — 다시 내지 말 것(같은 뜻이면 빼라)]
{ledger}

[규칙]
- 숫자에 근거가 있는 후보만. 근거 숫자를 「근거」에 그대로 적는다(예: 「3060 놀고있음비율 0.42 · 그림 줄 빈틈합 37분」). 추측 후보 금지.
- 같은 후보를 표현만 바꿔 여러 칸에 내지 말 것. 후보는 많아야 12개, 가치 높은 순.
- 「예상이득」은 하루(또는 한 화) 기준 초·장수로 숫자를 적는다. 모르면 범위로.
- 「3060안씀_되돌림」: 3060 을 쓰지 않고 시험할 수 있고 되돌릴 수 있으면 true.
- 「우선점수」 1~10(이득·확실성·쉬움). 「겹치는대장」: 대장 번호와 비슷하면 그 번호(그러면 낼 필요 없음), 아니면 null.

[답 형식] 설명 없이 JSON 하나만 ```json 블록으로:
{{"후보": [{{"단계": "그리기", "물음": "④", "제목": "짧게", "내용": "무엇을 어떻게", "근거": "숫자", "예상이득": {{"초": 1200, "장": 0, "설명": "하루 기준"}},
 "위험": "…", "시험안": "그림 5장 이내 시험 방법", "그림장수": 3, "3060안씀_되돌림": true, "우선점수": 7, "겹치는대장": null}}]}}"""


def _show(n):
    n = {k: v for k, v in n.items() if not k.startswith("_")}
    return json.dumps(n, ensure_ascii=False, indent=0)[:14000]


def 부르기(prompt, runner=None):
    """→ (후보 목록 또는 None, 쓴 모델, 글, 비용). 페이블 → 안 되면 오퍼스. 답이 JSON 이 아니면 실패로 봄."""
    log = []
    for m in MODELS:
        if runner: txt, cost, rc = runner(prompt, m)
        else:
            sys.path.insert(0, HERE); import 에이전트호출 as AG
            txt, cost, rc = AG.run(prompt, model=m, allowed=(), disallowed=("Bash", "Edit", "Write", "WebFetch", "WebSearch"),
                                   timeout=LIMIT_S, max_turns=2, permission_mode="default")
        log.append(f"[{m}] 종료 {rc} · ${cost:.3f}\n{txt}")
        if rc == 0:
            c = 뽑기(txt)
            if c is not None: return c, m, "\n\n".join(log), cost
    return None, None, "\n\n".join(log), 0.0


def 뽑기(txt):
    m = re.search(r"```json\s*(\{.*?\})\s*```", txt or "", re.S) or re.search(r"(\{.*\})", txt or "", re.S)
    if not m: return None
    try: j = json.loads(m.group(1))
    except Exception: return None
    c = j.get("후보") if isinstance(j, dict) else None
    return [x for x in c if isinstance(x, dict) and x.get("제목")] if isinstance(c, list) else None


# ───────────── 3단: 남기기 ─────────────
def 남기기(p, cand, model, why, numbers, now):
    led = 대장(p); stamp = time.strftime("%m%d_%H%M", time.localtime(now)); new, dup = [], []
    for c in cand:
        try: c["그림장수"] = min(int(c.get("그림장수") or 0), 5)
        except Exception: c["그림장수"] = 0
        e = 같은후보(c, led)
        if e: dup.append({"제목": c.get("제목"), "대장번호": e["번호"], "대장상태": e["상태"]}); continue
        c["번호"] = max([x["번호"] for x in led["항목"]] or [0]) + 1; c["상태"] = "새 후보"; c["때"] = time.strftime(TF, time.localtime(now))
        led["항목"].append(dict(c, 출처=f"여섯물음 {stamp}")); new.append(c)
    _dump(p["대장"], led)
    def score(c):
        try: s = float(c.get("우선점수") or 0)
        except Exception: s = 0.0
        try: g = float((c.get("예상이득") or {}).get("초") or 0)
        except Exception: g = 0.0
        return (-s, -g)
    new.sort(key=score)
    out = {"때": time.strftime(TF, time.localtime(now)), "까닭": why, "모델": model, "새후보": new, "겹쳐뺀것": dup,
           "숫자": {k: v for k, v in numbers.items() if not k.startswith("_")}}
    f = os.path.join(p["dir"], f"후보_{stamp}.json"); _dump(f, out)
    top = [f"#{c['번호']} [{c.get('단계')}·{c.get('물음')}] {c.get('제목')} — 이득 {((c.get('예상이득') or {}).get('초'))}초 · 점수 {c.get('우선점수')}" for c in new[:3]]
    sup = {"때": out["때"], "새후보수": len(new), "상위3": top, "파일": f, "겹쳐뺀수": len(dup)}
    _dump(p["감독용"], sup); 감독요약에(p, sup)
    return f, new, dup


def 감독요약줄(sup, now=None):
    """자원순찰 감독요약이 부르는 것도 이것 — 12시간 안의 새 후보가 있으면 판단필요 한 줄."""
    now = now or time.time(); t = _t((sup or {}).get("때"))
    if not sup or not t or now - t > 43200 or not sup.get("새후보수"): return None
    return f"여섯물음 새 후보 {sup['새후보수']}개({sup['때'][5:16]}) — " + " / ".join(x.split(" — ")[0] for x in sup.get("상위3") or [])


def 감독요약에(p, sup):
    s = _load(p["감독요약"], None)
    if not isinstance(s, dict): return
    s["여섯물음"] = sup; line = 감독요약줄(sup)
    if line:
        s["판단필요"] = [x for x in (s.get("판단필요") or []) if not str(x).startswith("여섯물음")] + [line]
        s["한줄"] = f"판단 필요 {len(s['판단필요'])}건"
    _dump(p["감독요약"], s)


# ───────────── 돌리는 때 ─────────────
def 때(p, st, now, stage_done):
    """→ (까닭 또는 None). st = 상태.json."""
    day = time.strftime("%Y-%m-%d", time.localtime(now)); hm = time.strftime("%H:%M", time.localtime(now))
    if now - float(st.get("마지막점검초") or 0) < GAP_S: return None
    done = (st.get("칸") or {}).get(day) or []
    for k, (a, b) in SLOTS.items():
        if a <= hm < b and k not in done: return k
    if stage_done and int((st.get("단계점검") or {}).get(day) or 0) < STAGE_PER_DAY: return "단계끝: " + ", ".join(stage_done)[:120]
    return None


def 단계끝(p, st, since):
    """지난번 뒤 새로 끝난 공정 단계 이름들(본편 단계 성공 — 날마다 단계 종류별 한 번 · 흐름표 끝 칸 증가)."""
    w = 작업(p, since); r = [x for x in w["_본편끝"] if x not in (st.get("본단계") or [])]
    f = 흐름표끝(p)
    if f > int(st.get("흐름표끝") or 0): r.append(f"흐름표 끝 {int(st.get('흐름표끝') or 0)}→{f}")
    return r, f, w["_본편끝"]


def 점검(p, why, now, since=None, runner=None):
    st = _load(p["상태"], {}) or {}
    since = since if since is not None else float(st.get("마지막점검초") or (now - 12 * 3600))
    num = 숫자(p, since, st.get("본이슈") or [])
    led = 대장(p)
    prompt = PROMPT.format(questions=" ".join(f"{k} {v}" for k, v in QUESTIONS.items()), stages=" → ".join(STAGES), numbers=_show(num),
                           ledger="\n".join(f"#{e['번호']} [{e.get('단계')}·{e.get('물음')}] {e['제목']} ({e['상태']})" for e in led["항목"])[:6000])
    cand, model, log, cost = 부르기(prompt, runner)
    os.makedirs(p["답"], exist_ok=True); stamp = time.strftime("%m%d_%H%M%S", time.localtime(now))
    with io.open(os.path.join(p["답"], stamp + ".txt"), "w", encoding="utf-8") as f: f.write(f"까닭: {why}\n\n{log}")
    st = _load(p["상태"], {}) or {}
    st["마지막점검초"] = now; st["마지막점검"] = time.strftime(TF, time.localtime(now)); st["본이슈"] = ((st.get("본이슈") or []) + num["_이슈전부"])[-400:]
    if cand is None:   # 조용히 다음 때로 — 알림 없음, 다시 부르지 않음
        st["마지막결과"] = "에이전트 실패 — 다음 때로"; _dump(p["상태"], st); return {"결과": "실패", "까닭": why}
    f, new, dup = 남기기(p, cand, model, why, num, now)
    st["마지막결과"] = f"새 후보 {len(new)} · 겹쳐 뺌 {len(dup)} · {model} ${cost:.2f}"; _dump(p["상태"], st)
    return {"결과": "성공", "파일": f, "새후보": len(new), "겹쳐뺌": len(dup), "모델": model}


def 잠금(p):
    os.makedirs(p["dir"], exist_ok=True)
    old = _load(p["잠금"], {}) or {}
    if old.get("pid") and int(old["pid"]) != os.getpid() and _alive(old["pid"]) and time.time() - float(old.get("초") or 0) < 3600: return False
    _dump(p["잠금"], {"pid": os.getpid(), "초": time.time(), "때": time.strftime(TF)}); return True


def _alive(pid):
    try:
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
        if not h: return False
        code = ctypes.c_ulong(); ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code)); ctypes.windll.kernel32.CloseHandle(h)
        return code.value == 259
    except Exception: return False


def 때되면(art=None, runner=None, now=None):
    p = P(art); now = now or time.time(); st = _load(p["상태"], {}) or {}
    since = float(st.get("단계본초") or st.get("마지막점검초") or (now - 3600))
    stage, fl, seen = 단계끝(p, st, since)
    why = 때(p, st, now, stage)
    if not why:   # 단계 완료는 쌓아 둠(하루 한도·간격 때문에 못 돈 것도 다음에 잡히게) — 본 것으로 치지 않음
        return {"점검": False}
    if not 잠금(p): return {"점검": False, "까닭": "다른 점검이 도는 중"}
    try:
        day = time.strftime("%Y-%m-%d", time.localtime(now))
        st = _load(p["상태"], {}) or {}
        if why in SLOTS: st.setdefault("칸", {}).setdefault(day, []).append(why)
        else: sd = st.setdefault("단계점검", {}); sd[day] = int(sd.get(day) or 0) + 1
        st["본단계"] = sorted(set((st.get("본단계") or []) + seen))[-200:]; st["흐름표끝"] = fl; st["단계본초"] = now
        st["칸"] = {k: v for k, v in st.get("칸", {}).items() if k >= time.strftime("%Y-%m-%d", time.localtime(now - 7 * 86400))}
        _dump(p["상태"], st)   # 부르기 전에 적음 — 도중에 죽어도 같은 때로 연달아 부르지 않게
        r = 점검(p, why, now, runner=runner); r["점검"] = True; return r
    finally:
        try: os.remove(p["잠금"])
        except OSError: pass


# ───────────── 자체검사(가짜 숫자·가짜 에이전트) ─────────────
def 자체검사():
    import tempfile, shutil
    bad = []
    def must(c, m): print(("통과 " if c else "실패 ") + m, flush=True); c or bad.append(m)
    d = tempfile.mkdtemp(prefix="여섯물음_"); p = P(d)
    for k in ("요청기록", "요청끝", "결과"): os.makedirs(p[k], exist_ok=True)
    os.makedirs(os.path.dirname(p["순찰"]), exist_ok=True)
    t0 = time.mktime(time.strptime("2026-12-04 08:00:00", TF))
    def ts(x): return time.strftime(TF, time.localtime(x))
    with io.open(p["순찰"], "w", encoding="utf-8") as f:
        for i in range(6):
            f.write(json.dumps({"때": ts(t0 + i * 300), "그래픽": [{"평균": 5.0 if i < 4 else 90.0, "메모리%": 75, "전체MB": 12288}, {"평균": 0.0, "전체MB": 2048}],
                                "CPU평균": 30, "메모리%": 60, "3060판정": {"상태": "놀고 있음" if i < 4 else "바쁨", "원인": ["일감 없음(x)"]}}, ensure_ascii=False) + "\n")
    def job(name, a, b, res="성공"):
        with io.open(p["끝난작업"], "a", encoding="utf-8") as f:
            f.write(json.dumps({"이름": name, "요청": {"작업": "큐원", "단계": "완성"}, "시작": ts(a), "시작초": a, "줄": "그림", "끝난때": ts(b), "결과": res}, ensure_ascii=False) + "\n")
    job("9_시험a", t0, t0 + 600); job("9_시험b", t0 + 1500, t0 + 1800)
    with io.open(os.path.join(p["요청기록"], "9_시험a.txt"), "w", encoding="utf-8") as f:
        f.write("  읽기 모델 올리기 61초 (실행 60초)\n  그리기 모델 올리기 76초\n  그리기 k03a_배우 122초\n  그리기 k08b_배우 233초\n")
    jf = os.path.join(p["결과"], "x_평가용", "잘림검사.json"); _dump(jf, {"검사": 3, "탈락": [{"id": 1}]}); os.utime(jf, (t0 + 60, t0 + 60))
    n = 숫자(p, t0 - 1)
    must(n["자원"]["표본"] == 6 and n["자원"]["3060"]["놀고있음비율"] == 0.67 and n["자원"]["3060"]["가장긴놀음_분"] == 20, "1단: 자원 놀음 비율·가장 긴 놀음")
    must(n["작업"]["줄별빈틈"]["그림"]["빈틈합_분"] == 15.0 and n["기록시간"]["모델올리기"]["그리기"]["중앙초"] == 76 and n["기록시간"]["장당"]["그리기"]["장"] == 2, "1단: 줄 빈틈 15분·모델 올리기·장당 초")
    must(n["판정"]["잘림"] == {"검사": 3, "탈락": 1, "폴더": 1}, "1단: 잘림 통과율")
    calls = []
    def fake(prompt, m):
        calls.append(m)
        return ('```json\n{"후보":[{"단계":"그리기","물음":"④","제목":"모델 올리기 묶어 한 번","내용":"묶음","근거":"그리기 올리기 76초","예상이득":{"초":900},"우선점수":8},'
                '{"단계":"그리기","물음":"③","제목":"인형 둘레 안만 다시 그리기","내용":"둘레 가면","우선점수":9}]}\n```', 0.1, 0)
    t9 = time.mktime(time.strptime("2026-12-04 09:40:00", TF))
    r = 때되면(d, fake, t9)
    must(r.get("점검") and r.get("새후보") == 1 and r.get("겹쳐뺌") == 1, "아침 칸 점검 — 미리 넣은 「둘레」 후보는 겹쳐 뺌")
    must(calls == ["fable"], "페이블 먼저")
    r = 때되면(d, fake, t9 + 1800)
    must(not r.get("점검"), "같은 날 같은 칸은 다시 안 돎")
    p2 = P(d); st = _load(p2["상태"]); st["마지막점검초"] = 0; _dump(p2["상태"], st)
    r = 점검(p2, "시험", t9 + 2000, since=t0 - 1, runner=fake)
    must(r["새후보"] == 0 and r["겹쳐뺌"] == 2, "같은 후보를 다시 올리지 않음(대장 대조)")
    # 단계 끝 → 하루 4번 한도
    calls.clear(); n4 = 0; t = time.mktime(time.strptime("2026-12-04 13:00:00", TF))
    for i in range(6):
        job(f"4_본편_단계{i}_x", t + i * 1300 - 200, t + i * 1300 - 100)
        if 때되면(d, fake, t + i * 1300).get("점검"): n4 += 1
    must(n4 == 4, f"공정 단계 끝 점검은 하루 4번까지(실제 {n4})")
    # 에이전트 실패 → 조용히 다음 때로
    def bad_runner(prompt, m): calls.append("x" + m); return "과부하", 0.0, 1
    calls.clear(); tn = time.mktime(time.strptime("2026-12-04 21:35:00", TF))
    sup0 = _load(p["감독용"]); r = 때되면(d, bad_runner, tn)
    must(r.get("결과") == "실패" and calls == ["xfable", "xopus"] and _load(p["감독용"]) == sup0, "에이전트 실패 → 오퍼스로 한 번 더, 그래도 실패면 알림 없이 끝")
    must(not 때되면(d, fake, tn + 1300).get("점검"), "실패한 칸도 쓴 것으로 침(같은 칸 다시 안 부름)")
    def opus_only(prompt, m): return (("x", 0, 1) if m == "fable" else ('```json\n{"후보":[{"제목":"1050 으로 압축 옮기기 새것","단계":"합성·조립","물음":"①","우선점수":5}]}\n```', 0.1, 0))
    st = _load(p["상태"]); st["마지막점검초"] = 0; _dump(p["상태"], st)
    r = 점검(p, "시험", tn + 5000, since=t0 - 1, runner=opus_only)
    must(r.get("모델") == "opus" and r["겹쳐뺌"] == 1, "페이블 못 쓰면 오퍼스 · 「1050」 낱말 후보는 대장과 겹침")
    must(감독요약줄({"때": ts(t9), "새후보수": 2, "상위3": ["#11 a — x"]}, t9 + 60).startswith("여섯물음 새 후보 2개"), "감독요약 판단필요 줄")
    shutil.rmtree(d, ignore_errors=True)
    print("시험 전부 통과" if not bad else f"시험 실패 {len(bad)}: {bad}"); return 1 if bad else 0


def main(a):
    c = a[0] if a else "때되면"
    since = None
    if "--부터" in a: since = _t(a[a.index("--부터") + 1])
    if c == "자체검사": return 자체검사()
    p = P()
    if c == "숫자만":
        n = 숫자(p, since or time.time() - 12 * 3600); n.pop("_이슈전부", None); print(json.dumps(n, ensure_ascii=False, indent=1)); return 0
    if c == "대장":
        e = 상태바꿈(p, a[1], a[2], a[3] if len(a) > 3 else ""); print(json.dumps(e, ensure_ascii=False)); return 0 if e else 1
    if c == "지금":
        if not 잠금(p): print("다른 점검이 도는 중"); return 1
        try:
            st = _load(p["상태"], {}) or {}
            _, fl, seen = 단계끝(p, st, since or 0)
            st["본단계"] = sorted(set((st.get("본단계") or []) + seen))[-200:]; st["흐름표끝"] = fl; st["단계본초"] = time.time(); _dump(p["상태"], st)
            r = 점검(p, "손으로", time.time(), since=since)
        finally:
            try: os.remove(p["잠금"])
            except OSError: pass
        print(json.dumps(r, ensure_ascii=False)); return 0 if r["결과"] == "성공" else 1
    print(json.dumps(때되면(), ensure_ascii=False)); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
