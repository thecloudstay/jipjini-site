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

문제 알림(2026-12-02 대표 「텔레그램은 문제가 생길 때만, 바로 직관적으로」):
  12-02 14:12~15:08 에 3060 30분 놀음·엉뚱한 그림 10장·상비 요청 사라짐이 있었는데 텔레그램이 한 건도 안 갔다(알림 글을 쓰는 곳이
  세트일괄·컷그리기·시사조립뿐). 이제 접수할 때 아래 넷을 보면 기록\알림대기\문제_*.json 에 문제 글을 남긴다
  (미술알림배달이 5분마다 올리고 콘솔이 텔레그램으로 보냄 — 글에 「문제」: 참).
    ① 3060 10분 넘게 놀음(자원순찰 두 번 연속 「놀고 있음」)
    ② 요청이 사라짐(요청\·상비요청\·둘째요청\ 에 있던 요청 파일이 옮겨 간 곳도, 어느 기록에도 이름이 없이 없어짐)
    ③ 엉뚱한 그림(결과\<회차>_평가용\완성\ 그림 이름이 주문\<회차>.json 의 그림 id 로 시작하지 않음)
    ④ 같은 문제가 30분 안에 안 풀림(열린 긴급 표가 처음 접수 뒤 30분 넘게 열려 있음)
  글은 두 줄(한 줄 요약 + 「조치: …」 한 줄). 같은 문제는 1시간에 한 번만. 「보낼때이후」는 세트일괄.not_before(아침 8시 전이면 그날 08:00).
  정상 완료 글은 여기서 쓰지 않는다. 자원순찰도 한 바퀴마다 이 접수를 부른다(긴급대응 지킴이 멈춰도 알림이 끊기지 않게) — 접수.lock 으로 겹침 막음.
"""
import glob, json, os, re, shutil, sys, time

ART = os.environ.get("ART_TRAIN") or r"D:\art_train"
알림간격 = 3600          # 같은 문제 글은 1시간에 한 번
안풀림초 = 1800          # 열린 표가 이만큼 넘게 안 닫히면 「안 풀림」
잠금묵음 = 120           # 접수 잠금이 이보다 오래되면 죽은 잠금
결과창 = 3 * 3600        # 최근 3시간 안에 바뀐 결과 폴더만 대조


def P(art=None):
    a = art or ART
    k = os.path.join(a, "기록", "긴급")
    return {"감시": os.path.join(a, "요청", "기록", "감시_기록.txt"), "기록": os.path.join(a, "요청", "기록"), "끝": os.path.join(a, "요청", "끝"),
            "열림": os.path.join(k, "열림"), "닫힘": os.path.join(k, "닫힘"), "자리": os.path.join(k, "읽은자리.json"),
            "요약": os.path.join(k, "요약.json"), "컷": os.path.join(a, "기록", "컷그리기"), "판단": os.path.join(a, "기록", "공정_판단필요.json"),
            "art": a, "알림": os.path.join(a, "기록", "알림대기"), "알림때": os.path.join(k, "알림보낸때.json"), "잠금": os.path.join(k, "접수.lock"),
            "요청목록": os.path.join(k, "요청목록.json"), "결과대조": os.path.join(k, "결과대조.json")}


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


def not_before(t=None):
    """텔레그램은 아침 8시 이후만 — 규칙은 세트일괄.not_before 한 곳(못 읽으면 같은 규칙)."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import 세트일괄 as SI
        return SI.not_before(t)
    except Exception:
        lt = time.localtime(t or time.time())
        return time.strftime("%Y-%m-%d 08:00:00", lt) if lt.tm_hour < 8 else time.strftime("%Y-%m-%d %H:%M:%S", lt)


def 알림(p, 열쇠, 요약, 조치, now=None):
    """문제 글 하나 → 기록\\알림대기\\문제_<열쇠>_<때>.json (같은 열쇠는 1시간에 한 번). 쓴 파일 이름 또는 None."""
    now = now or time.time(); sent = _load(p["알림때"], {}) or {}
    if now - float(sent.get(열쇠) or 0) < 알림간격: return None
    sent = {k: v for k, v in sent.items() if now - float(v) < 86400}; sent[열쇠] = now; _dump(p["알림때"], sent)
    name = f"문제_{safe(열쇠)[:60]}_{time.strftime('%m%d_%H%M%S', time.localtime(now))}.json"
    _dump(os.path.join(p["알림"], name), {"종류": "문제", "문제": True, "열쇠": 열쇠, "보낼때이후": not_before(now),
                                          "만든때": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)), "글": f"{요약}\n조치: {조치}"})
    return name


def _표열기(p, 이름, 줄, 증거, when):
    """사라짐·엉뚱한 그림 같은 문제를 긴급 표로(긴급대응이 원인을 캠). 같은 표면 횟수만 +1."""
    tp = os.path.join(p["열림"], safe(이름) + ".json"); t = _load(tp) or {"표": safe(이름), "일감": 이름, "처음": when, "횟수": 0, "판단필요": True, "줄": []}
    t["횟수"] += 1; t["마지막"] = when; t["줄"] = (t["줄"] + [f"{when} {줄}"])[-8:]; t["증거"] = 증거
    _dump(tp, t); return t["표"]


요청제외 = ("진행중.json", "감시중.json", "상태.json", "우선순위.json", "곁줄.json", "곁줄표본.json")


def _요청파일들(a):
    """지켜볼 요청 파일(폴더 기준 상대 이름) — 요청\\·상비요청\\·둘째요청\\ 바로 아래 json."""
    out = []
    for d in ("요청", "상비요청", "둘째요청"):
        try: names = os.listdir(os.path.join(a, d))
        except OSError: continue
        out += [f"{d}/{f}" for f in names if f.endswith(".json") and f not in 요청제외 and not f.startswith("막힘_")]
    return sorted(out)


def _흔적(a, stem, since):
    """이 요청 이름이 어딘가로 옮겨졌거나 기록에 남았나(끝·줄·불량·곁줄·둘째 줄 폴더의 파일 이름, 또는 최근 기록 글)."""
    core = re.sub(r"^(상비_|0_)+", "", stem); names = {stem, core, "상비_" + core, "0_" + core, "상비_0_" + core}
    for d in ("요청", "상비요청", "둘째요청"):
        for root, _, files in os.walk(os.path.join(a, d)):
            if any(os.path.splitext(f)[0] in names for f in files): return True
    logs = [os.path.join(a, "요청", "기록", x) for x in ("감시_기록.txt", "끝난작업.jsonl")] + glob.glob(os.path.join(a, "상비요청", "*.txt")) \
        + glob.glob(os.path.join(a, "둘째요청", "*.txt")) + glob.glob(os.path.join(a, "둘째요청", "*.jsonl")) + glob.glob(os.path.join(a, "기록", "*.txt"))
    for f in logs:
        try:
            if os.path.getmtime(f) < since - 60: continue
        except OSError: continue
        if core in (_tail(f, 200000) or ""): return True
    return False


def 사라짐점검(p, now=None):
    """② 지난번에 있던 요청 파일이 흔적 없이 없어졌으면 → [이름]. 처음 보는 때(앞 목록 없음)는 목록만 적음."""
    now = now or time.time(); a = p["art"]; prev = _load(p["요청목록"]); cur = _요청파일들(a)
    _dump(p["요청목록"], {"때": now, "목록": cur})
    if not prev: return []
    gone = [x for x in prev.get("목록") or [] if x not in cur]
    lost = [x for x in gone if not _흔적(a, os.path.splitext(x.split("/", 1)[1])[0], float(prev.get("때") or now))]
    for x in lost:
        when = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now))
        _표열기(p, "요청_사라짐", f"{x} 가 옮겨 간 곳·실행 기록 없이 없어짐", {"사라진것": x, "앞목록때": prev.get("때"),
                "해야할일": "누가 이 파일을 지웠는지(같은 때의 감시·상비 공급·곁줄·본편공급·자체검사 기록) 찾아 뿌리에서 막고, 요청을 다시 넣어라."}, when)
        알림(p, "사라짐:" + x, f"요청이 사라짐: {x.replace('/', chr(92))} (실행 기록 없음)", "긴급 대응이 지운 곳을 찾는 중 — 같은 요청을 다시 넣어야 함", now)
    return lost


def 결과대조(p, now=None):
    """③ 결과\\<회차>_평가용\\완성\\ 의 그림 이름이 주문\\<회차>.json 의 그림·풍경 id 로 시작하지 않으면 엉뚱한 그림 → [회차]."""
    now = now or time.time(); a = p["art"]; seen = _load(p["결과대조"], {}) or {}; out = []
    for d in glob.glob(os.path.join(a, "결과", "*_평가용", "완성")):
        try:
            if os.path.getmtime(d) < now - 결과창: continue
        except OSError: continue
        rn = os.path.basename(os.path.dirname(d))[:-len("_평가용")]; od = _load(os.path.join(a, "주문", rn + ".json"))
        if not (isinstance(od, dict) and isinstance(od.get("그림"), list)): continue   # 큐원 화그림 모양 주문만(그림 id 로 이름이 정해짐)
        ids = [str(g.get("id")) for g in (od.get("그림") or []) + (od.get("풍경") or []) if isinstance(g, dict) and g.get("id")]
        if not ids: continue
        pngs = [os.path.splitext(f)[0] for f in os.listdir(d) if f.lower().endswith(".png")]
        bad = sorted(s for s in pngs if not s.startswith("비교표") and not any(s.startswith(i) for i in ids))
        if len(bad) <= int(seen.get(rn) or 0): continue
        seen[rn] = len(bad); out.append(rn); when = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now))
        표정 = any("-새댁-" in s for s in bad)
        _표열기(p, "엉뚱한그림_" + rn, f"{rn}: 주문 id 와 다른 그림 {len(bad)}장(예: {bad[0]})",
              {"회차": rn, "주문id": ids[:10], "엉뚱한그림": bad[:20], "폴더": d,
               "해야할일": "요청 이름이 qwen_edit 의 어느 갈래로 갔는지 기록(요청\\기록\\<요청>.txt)으로 확인하고, 주문 이름·갈래를 고쳐 다시 그려라. 엉뚱한 그림은 지우지 말고 둔다."}, when)
        알림(p, "엉뚱:" + rn, f"엉뚱한 그림 {len(bad)}장: {rn} — 주문과 다른 그림" + ("(새댁 표정 시험으로 빠짐)" if 표정 else ""),
             ("주문 이름에 「화그림」이 없어 큐원 기본 갈래로 감 — 이름 끝에 「_화그림」 붙여 다시 넣기" if 표정 else "긴급 대응이 갈래를 확인 중 — 주문·요청 이름 고쳐 다시 그리기"), now)
    _dump(p["결과대조"], seen); return out


def 안풀림점검(p, opened, now=None):
    """④ 열린 표가 처음 접수 뒤 30분 넘게 안 닫힘 → [표]."""
    now = now or time.time(); out = []
    for t in opened:
        try: t0 = time.mktime(time.strptime(str(t.get("처음"))[:19], "%Y-%m-%d %H:%M:%S"))
        except Exception: continue
        if now - t0 < 안풀림초: continue
        mins = int((now - t0) // 60)
        if 알림(p, "안풀림:" + t["표"], f"{t['표']} {mins}분째 안 풀림({t.get('횟수', 1)}회, 처음 {str(t.get('처음'))[11:16]})",
               "긴급 대응이 못 고침 — 감독이 이어받아 원인을 봐야 함", now): out.append(t["표"])
    return out


def idle_ticket(art, p, now=None):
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
    판 = ((st.get("지금") or {}).get("3060판정") or {})
    if 판.get("상태", "놀고 있음") == "놀고 있음":   # ① 두 번 연속(약 10분) — 「덜 쓰는 중」(15~50%)은 알림 안 함(감독 표만)
        why = ((판.get("원인") or ["일감 없음"])[0]).split(" — ")[0].split("(")[0]
        알림(p, "3060놀음", f"3060 {n * 5}분째 놀음(평균 {판.get('평균', '?')}%) — {why}",
             "긴급 대응이 상비 줄을 공정 순서대로 채우는 중. 30분 넘게 그대로면 감독 확인", now)
    if t.get("지킴") != 갱신 or t["횟수"] == 0:
        t["횟수"] += 1; t["지킴"] = 갱신; t["마지막"] = 갱신
        t["줄"] = (t["줄"] + [f"{갱신} 3060 놀고 있음 연속 {n}회: " + "; ".join((st.get('지금') or {}).get('남는자리') or [])[:200]])[-8:]
    sb = os.path.join(a, "상비요청"); 상비 = len([f for f in os.listdir(sb) if f.endswith(".json") and f != "상태.json"]) if os.path.isdir(sb) else 0
    t["증거"] = {"놀고있음": st, "상비줄": 상비, "감독요약": _load(os.path.join(a, "기록", "감독요약.json")),
               "해야할일": "상비 줄을 공정 우선순위(공정우선순위.py 구성)대로 채우고, 줄이 비어 있는 까닭(막힌 요청·거부)을 풀어라. 일감을 넣어 3060 이 실제로 바빠지는 것을 확인한 뒤 닫는다."}
    _dump(tp, t); return [IDLE_NAME]


def collect(art=None, now=None):
    """접수 한 번(긴급대응 지킴 30초마다 · 자원순찰 한 바퀴마다). 두 곳이 겹치면 늦은 쪽은 지난 요약만 돌려줌(접수.lock)."""
    p = P(art); os.makedirs(os.path.dirname(p["잠금"]), exist_ok=True)
    try:
        if os.path.exists(p["잠금"]) and time.time() - os.path.getmtime(p["잠금"]) > 잠금묵음: os.remove(p["잠금"])
        fd = os.open(p["잠금"], os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, str(os.getpid()).encode()); os.close(fd)
    except OSError:
        return _load(p["요약"]) or {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "새로접수": [], "열린표": 0, "급한것": [], "목록": [], "겹침": True}
    try: return _collect(art, p, now)
    finally:
        try: os.remove(p["잠금"])
        except OSError: pass


def _collect(art, p, now=None):
    pos = _load(p["자리"], {}) or {}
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
        if "거부" in f"{name} {msg}":   # 고침 2026-12-02(1화 소품 8장 거부가 32분 뒤에야 알려짐): 거부는 곧바로 문제 글
            알림(p, "거부:" + base(name), f"요청 거부: {base(name)} — {str(msg)[:90]}", "긴급 대응이 거부 까닭을 고치는 중. 같은 거부가 다시 나면 감독 확인", now)
    _dump(p["자리"], {"자리": len(text), "때": time.strftime("%Y-%m-%d %H:%M:%S")})
    try: made += idle_ticket(art, p, now)
    except Exception as e: print("놀고 있음 접수 오류", e, flush=True)
    try:
        if 사라짐점검(p, now): made.append("요청_사라짐")
    except Exception as e: print("요청 사라짐 점검 오류", e, flush=True)
    try: made += [safe("엉뚱한그림_" + r) for r in 결과대조(p, now)]
    except Exception as e: print("결과 대조 오류", e, flush=True)
    opened = [_load(f) for f in sorted(glob.glob(os.path.join(p["열림"], "*.json")))]
    opened = [t for t in opened if t]
    try: 안풀림점검(p, opened, now)
    except Exception as e: print("안 풀림 점검 오류", e, flush=True)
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
    # ── 문제 알림(대표 「텔레그램은 문제가 생길 때만, 바로 직관적으로」)
    글들 = lambda key="": [_load(f) for f in sorted(glob.glob(os.path.join(p["알림"], f"문제_{key}*.json")))]
    idle = 글들("3060놀음")
    must(len(idle) == 1 and len(idle[0]["글"].splitlines()) == 2 and idle[0]["글"].splitlines()[1].startswith("조치: ") and idle[0]["문제"] is True
         and "3060 10분째 놀음" in idle[0]["글"], f"① 3060 두 번 연속 놀음 → 문제 글 하나(요약 한 줄 + 조치 한 줄) {idle}")
    must(not_before(time.mktime(time.strptime("2026-12-02 03:10", "%Y-%m-%d %H:%M"))) == "2026-12-02 08:00:00"
         and not_before(time.mktime(time.strptime("2026-12-02 14:20", "%Y-%m-%d %H:%M"))) == "2026-12-02 14:20:00", "보낼때이후: 새벽 3시 → 08:00, 오후 2시 20분 → 그대로")
    T = time.mktime(time.strptime("2026-12-02 14:12:00", "%Y-%m-%d %H:%M:%S"))
    _dump(ip, {"갱신": "2026-12-02 14:17:00", "횟수": {"그래픽카드": 2}, "지금": {"3060판정": {"상태": "덜 쓰는 중", "평균": 30}}})
    for f in glob.glob(os.path.join(p["알림"], "*.json")): os.remove(f)
    _dump(p["알림때"], {}); collect(d, T)
    must(글들("3060놀음") == [], "「덜 쓰는 중」(15~50%)은 텔레그램 글 안 씀(감독 표만)")
    _dump(ip, {"갱신": "2026-12-02 14:22:00", "횟수": {"그래픽카드": 3}, "지금": {"3060판정": {"상태": "놀고 있음", "평균": 2.0, "원인": ["일감 없음(메모리·CPU 모두 여유)"]}}})
    collect(d, T + 600); collect(d, T + 900)
    g1 = 글들("3060놀음")
    must(len(g1) == 1 and g1[0]["보낼때이후"] == "2026-12-02 14:22:00" and "일감 없음" in g1[0]["글"], f"놀고 있음 → 글 하나, 15분 뒤 또 접수해도 1시간 안이면 다시 안 씀 {g1}")
    collect(d, T + 600 + 3700); must(len(글들("3060놀음")) == 2, "1시간 지나도 그대로면 한 번 더")
    _dump(ip, {"갱신": "2026-12-02 16:00:00", "횟수": {"그래픽카드": 0}}); collect(d, T + 600 + 3800)
    # ② 요청 사라짐 — 옮겨진 것(상비 → 본 줄 → 끝)은 조용히, 흔적 없이 없어진 것만
    sb = os.path.join(d, "상비요청"); os.makedirs(sb, exist_ok=True)
    for n in ("P3_01_소품_1", "P3_02_소품_2"): _dump(os.path.join(sb, n + ".json"), {"작업": "큐원", "회차": n + "_화그림"})
    collect(d, T + 5000)
    shutil.move(os.path.join(sb, "P3_01_소품_1.json"), os.path.join(p["끝"], "상비_P3_01_소품_1.json"))   # 상비 공급 → 처리기가 끝으로
    os.remove(os.path.join(sb, "P3_02_소품_2.json"))                                                      # 흔적 없이 지워짐
    s5 = collect(d, T + 5030); g2 = 글들("사라짐")
    must(len(g2) == 1 and "P3_02_소품_2" in g2[0]["글"] and "P3_01" not in json.dumps(g2, ensure_ascii=False) and "요청_사라짐" in s5["새로접수"],
         f"사라진 요청만 글·긴급 표(옮겨 간 요청은 조용히) {g2}")
    # ③ 엉뚱한 그림 — 주문 id 와 다른 이름(새댁 표정 시험으로 빠짐)
    rn = "큐원소품_시험_첫장"; os.makedirs(os.path.join(d, "주문"), exist_ok=True)
    _dump(os.path.join(d, "주문", rn + ".json"), {"걸음": 4, "그림": [{"id": "s01_tape_measure_정면", "인물": "소품"}]})
    od = os.path.join(d, "결과", rn + "_평가용", "완성"); os.makedirs(od)
    from PIL import Image as _I
    for n in ("s01_tape_measure_정면", "s01_tape_measure_정면_세기45", "비교표_배경판방식"): _I.new("RGB", (4, 4)).save(os.path.join(od, n + ".png"))
    collect(d, T + 5100); must(글들("엉뚱") == [], "주문 id 로 시작하는 그림·비교표는 정상")
    for k in ("화남-일관성", "놀람-일관성"): _I.new("RGB", (4, 4)).save(os.path.join(od, f"{rn}-새댁-{k}.png"))
    s6 = collect(d, T + 5130); g3 = 글들("엉뚱")
    must(len(g3) == 1 and "엉뚱한 그림 2장" in g3[0]["글"] and "화그림" in g3[0]["글"] and safe("엉뚱한그림_" + rn) in s6["새로접수"],
         f"새댁 표정 시험 그림 → 엉뚱한 그림 글(「화그림」 조치) + 긴급 표 {g3}")
    collect(d, T + 5160); must(len(글들("엉뚱")) == 1, "같은 엉뚱한 그림은 다시 접수·알림 안 함")
    # ④ 30분 안에 안 풀림
    for f in glob.glob(os.path.join(p["열림"], "*.json")): os.remove(f)
    _표열기(p, "5_컷그리기_x", "종료 값 1", {}, "2026-12-02 14:12:00")
    collect(d, T + 1700); must(글들("안풀림_5_컷") == [], "28분째는 아직 안 씀")
    collect(d, T + 1900); g4 = 글들("안풀림_5_컷")
    must(len(g4) == 1 and "5_컷그리기_x 31분째 안 풀림" in g4[0]["글"], f"30분 넘게 열린 표 → 「안 풀림」 글 {g4}")
    collect(d, T + 2500); must(len(글들("안풀림_5_컷")) == 1, "안 풀림도 1시간에 한 번")
    # 새벽 문제는 그날 08:00 이후에 보냄 · 정상 완료 글은 쓰지 않음
    _표열기(p, "새벽표", "종료 값 1", {}, "2026-12-02 02:00:00")
    collect(d, time.mktime(time.strptime("2026-12-02 03:10:00", "%Y-%m-%d %H:%M:%S")))
    g5 = 글들("안풀림_새벽표"); must(len(g5) == 1 and g5[0]["보낼때이후"] == "2026-12-02 08:00:00", f"새벽 3시 문제 → 보낼때이후 08:00 {g5}")
    must(all((_load(f) or {}).get("문제") is True for f in glob.glob(os.path.join(p["알림"], "*.json"))), "알림 대기에는 문제 글만(정상 완료 글 없음)")
    # 겹침 막기: 잠금이 살아 있으면 두 번째 접수는 지난 요약만
    open(p["잠금"], "w").write("1"); s7 = collect(d, T + 9000); os.remove(p["잠금"])
    must("목록" in s7 and not os.path.exists(p["잠금"]), "접수 잠금이 있으면 겹쳐 돌지 않고 지난 요약을 돌려줌")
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
