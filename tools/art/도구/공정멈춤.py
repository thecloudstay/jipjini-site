# -*- coding: utf-8 -*-
r"""공정 멈춤 (2026-12-03, 디스크 두 개를 달기 전 안전 종료).

쓰기:
  python 공정멈춤.py 멈춤 [--뿌리 D:\art_train] [--기다림 300]
  python 공정멈춤.py 재개 [--뿌리 D:\art_train]
  python 공정멈춤.py 상태 [--뿌리 D:\art_train]      (아무것도 바꾸지 않고 지금 모습만)
  python 공정멈춤.py 자체검사                         (임시 폴더·가짜 프로세스로만 — 진짜 요청·일꾼을 건드리지 않음)

멈춤
  ① 요청\공정멈춤.txt 를 둔다 — 줄 처리기(art_jobs.py 의 STOP_NAME·_stopped)가 이 표시를 보면 새 요청을 집지 않는다(끼어들기·선점도 안 함).
     줄 잠금(요청\기록\잠금.lock)은 쥐지 않는다.
  ② 도는 일(그림 줄 진행중.json · 요청\줄\계산.json·가벼운.json · 상비요청\곁줄.json)이 끝나길 기다린다(기본 300초). 넘기면 끊지 않고 「남음」으로 적는다.
  ③ SDK 일꾼(기록\SDK작업\*\상태.json 의 「도는 중」·pid, 그리고 SDK작업띄우기.py 명령줄로 뜬 프로세스)을 하위 프로그램까지 끈다
     — 일꾼재시작.py 와 같은 방식(taskkill /PID <pid> /T /F). 이 도구를 부른 쪽(조상 프로세스)은 끄지 않는다.
  ④ 잠금·진행 표시가 남았는지 확인만 한다(지우지 않음 — 남은 것은 art_jobs 가 다음 바퀴에 정리).
  ⑤ 끈 일꾼·대기 요청 목록을 기록\공정멈춤_상태.json 에 적는다.
재개
  멈춤 표시를 치우고, 적어 둔 일꾼 가운데 안 끝난 것(상태.json 이 「끝」이 아님)을 다시 띄울 명령을 보여 준다(자동으로 띄우지 않음).
  주의: 다시 띄우면 일꾼은 지시.md 를 처음부터 다시 읽고 돈다. 일꾼재시작.py 는 지시.md 가 10분 안에 고쳐진 것만 띄우므로
        지시를 고치지 않았다면 SDK작업띄우기.py 를 바로 부르는 명령(아래 「명령」)을 쓴다.
둘째 줄(second_lane.py, 1050·처리 장치)은 이 표시를 보지 않는다 — 멈춤 상태에 대기·진행만 적는다.
"""
import glob, json, os, subprocess, sys, tempfile, time

ART0 = r"D:\art_train"
PYW = r"C:\Users\thecl\AppData\Local\Programs\Python\Python313\pythonw.exe"
STOP_NAME = "공정멈춤.txt"          # art_jobs.STOP_NAME 과 같아야 함(자체검사에서 대조)
NOWIN = 0x08000000


def paths(art):
    req = os.path.join(art, "요청")
    return {
        "요청": req, "표시": os.path.join(req, STOP_NAME), "잠금": os.path.join(req, "기록", "잠금.lock"),
        "상태": os.path.join(art, "기록", "공정멈춤_상태.json"), "SDK": os.path.join(art, "기록", "SDK작업"),
        "진행": {"그림": os.path.join(req, "진행중.json"), "계산": os.path.join(req, "줄", "계산.json"),
                 "가벼운": os.path.join(req, "줄", "가벼운.json"), "곁줄": os.path.join(art, "상비요청", "곁줄.json")},
        "둘째": os.path.join(art, "둘째요청"), "상비": os.path.join(art, "상비요청"),
    }


def _jl(p):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return None


def alive(pid):
    """art_jobs._alive 와 같은 방식(OpenProcess — 바깥 프로그램을 부르지 않음)."""
    try: pid = int(pid)
    except Exception: return False
    if pid <= 0: return False
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, pid)
        if not h: return False
        c = ctypes.c_ulong(); ok = k.GetExitCodeProcess(h, ctypes.byref(c)); k.CloseHandle(h)
        return bool(ok) and c.value == 259
    try: os.kill(pid, 0); return True
    except Exception: return False


def kill_tree(pid):
    """일꾼재시작.py 와 같은 끄기(하위 프로그램까지)."""
    r = subprocess.run(["taskkill", "/PID", str(int(pid)), "/T", "/F"], capture_output=True, timeout=30, creationflags=NOWIN,
                       encoding="cp949", errors="replace")
    return (r.stdout or r.stderr or "").strip()[:200]


def procs():
    """[{pid, ppid, 명령}] 모든 프로세스(창 없이 PowerShell CIM — wmic 는 없어지는 중). 실패하면 []."""
    ps = ("Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,CommandLine | ConvertTo-Json -Compress")
    try:
        t = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                            "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + ps],
                           capture_output=True, timeout=60, creationflags=NOWIN).stdout.decode("utf-8", "replace")
        return [{"pid": int(x["ProcessId"]), "ppid": int(x["ParentProcessId"] or 0), "명령": x.get("CommandLine") or ""} for x in json.loads(t)]
    except Exception:
        return []


def ancestors(plist, me=None):
    me = os.getpid() if me is None else me
    par = {p["pid"]: p["ppid"] for p in plist}; out = {me}; cur = me
    for _ in range(64):
        cur = par.get(cur)
        if not cur or cur in out: break
        out.add(cur)
    return out


def _running(P, alive_=alive):
    out = {}
    for lane, f in P["진행"].items():
        if os.path.exists(f):
            r = _jl(f) or {}; out[lane] = {"이름": r.get("이름"), "pid": r.get("pid"), "살아있음": alive_(r.get("pid", 0))}
    return out


def _pending(P):
    q = sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(P["요청"], "*.json"))
               if os.path.basename(p) not in ("진행중.json", "감시중.json"))
    second = sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(P["둘째"], "*.json")) if os.path.basename(p) != "진행중.json")
    sb = sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(P["상비"], "*.json"))
                if not os.path.basename(p).startswith("곁줄"))
    return {"요청": q, "둘째요청": second, "상비요청": sb}


def _workers(P, plist, alive_=alive):
    """도는 일꾼 [{이름, pid, 모델, 시작}] — 상태.json(「도는 중」·살아 있는 pid) + 명령줄에 SDK작업띄우기.py 가 있는 프로세스."""
    ws = {}
    for st in glob.glob(os.path.join(P["SDK"], "*", "상태.json")):
        s = _jl(st) or {}; name = os.path.basename(os.path.dirname(st))
        if s.get("상태") == "도는 중" and alive_(s.get("pid", 0)):
            ws[name] = {"이름": name, "pid": int(s["pid"]), "모델": s.get("모델", "opus"), "시작": s.get("시작"), "찾은곳": "상태.json"}
    names = {os.path.basename(os.path.dirname(x)) for x in glob.glob(os.path.join(P["SDK"], "*", "지시.md"))}
    for p in plist:
        c = p["명령"]
        if "SDK작업띄우기.py" not in c: continue
        tail = c.split("SDK작업띄우기.py", 1)[1].replace('"', " ").split()
        if not tail or tail[0] not in names or tail[0] in ws: continue   # 이 뿌리의 일꾼만(자체검사 뿌리에서는 진짜 일꾼 이름이 없음)
        ws[tail[0]] = {"이름": tail[0], "pid": p["pid"], "모델": tail[1] if len(tail) > 1 else "opus", "시작": None, "찾은곳": "명령줄"}
    return list(ws.values())


def stop(art=ART0, wait=300, poll=5, alive_=alive, kill_=kill_tree, plist_=procs, me=None, log=print):
    P = paths(art); t0 = time.time()
    rec = {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "뿌리": art, "동작": "멈춤"}
    os.makedirs(P["요청"], exist_ok=True)
    with open(P["표시"] + ".쓰는중", "w", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + "공정멈춤.py 멈춤 — 새 요청 시작 막음(재개: 공정멈춤.py 재개)\n")
    os.replace(P["표시"] + ".쓰는중", P["표시"]); rec["멈춤표시"] = P["표시"]
    log("멈춤 표시 둠: " + P["표시"])
    # ② 도는 일 끝나길 기다림
    first = _running(P, alive_); rec["멈춤때_도는일"] = first
    while True:
        live = {k: v for k, v in _running(P, alive_).items() if v["살아있음"]}
        if not live or time.time() - t0 >= wait: break
        time.sleep(poll)
    rec["기다린초"] = round(time.time() - t0, 1)
    rec["기다림후_남은일"] = live
    rec["기다림결과"] = "모두 끝남" if not live else f"{wait}초 안에 안 끝남 — 끊지 않고 둠(art_jobs 는 새 요청을 안 집음)"
    log(rec["기다림결과"])
    # ③ 일꾼 끄기
    plist = plist_(); mine = ancestors(plist, me)
    ws = _workers(P, plist, alive_); killed, skipped = [], []
    for w in ws:
        if w["pid"] in mine: skipped.append(dict(w, 까닭="이 도구를 부른 쪽(조상 프로세스) — 끄지 않음")); continue
        w["끄기결과"] = kill_(w["pid"]); killed.append(w)
    time.sleep(2 if killed else 0)
    for w in killed: w["끈뒤살아있음"] = alive_(w["pid"])
    rec["끈일꾼"] = killed; rec["건너뛴일꾼"] = skipped
    log(f"일꾼 끔 {len(killed)} · 건너뜀 {len(skipped)}")
    # ④ 잠금·진행 표시 확인(지우지 않음)
    lk = None
    if os.path.exists(P["잠금"]):
        try: lk = open(P["잠금"], encoding="utf-8", errors="replace").read()[:60]
        except Exception: lk = "(못 읽음)"
    rec["잠금"] = {"남음": lk is not None, "내용": lk, "비고": "줄 잠금은 art_jobs 가 쥐고 바로 푼다 — 남았으면 art_jobs._clear_bad_lock 이 다음 바퀴에 치움(이 도구는 지우지 않음)"}
    rec["진행표시남음"] = _running(P, alive_)
    둘 = _jl(os.path.join(P["둘째"], "진행중.json"))
    rec["둘째줄진행"] = {"이름": (둘 or {}).get("이름"), "비고": "둘째 줄(1050·처리 장치)은 공정멈춤 표시를 보지 않음"} if 둘 else None
    rec["대기요청"] = _pending(P)
    rec["안전"] = (not rec["기다림후_남은일"]) and not lk and all(not w["끈뒤살아있음"] for w in killed)
    os.makedirs(os.path.dirname(P["상태"]), exist_ok=True)
    json.dump(rec, open(P["상태"], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("적음: " + P["상태"])
    return rec


def resume(art=ART0, log=print):
    P = paths(art); rec = _jl(P["상태"]) or {}
    had = os.path.exists(P["표시"])
    if had: os.replace(P["표시"], P["표시"] + ".치움")   # 이름만 바꿔 치움(art_jobs 는 「공정멈춤.txt」만 봄)
    cmds = []
    for w in (rec.get("끈일꾼") or []):
        s = _jl(os.path.join(P["SDK"], w["이름"], "상태.json")) or {}
        if s.get("상태") == "끝": continue
        m = w.get("모델") or s.get("모델") or "opus"
        cmds.append({"이름": w["이름"], "모델": m, "상태json": s.get("상태"),
                     "명령": (f"Start-Process \"{PYW}\" -ArgumentList '\"{art}\\코드\\도구\\SDK작업띄우기.py\"','{w['이름']}','{m}' "
                              f"-WorkingDirectory {art} -WindowStyle Hidden"),
                     "지시를_고친_뒤라면": f"python \"{art}\\코드\\도구\\일꾼재시작.py\" {w['이름']} {m}"})
    out = {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "멈춤표시치움": had, "다시띄울일꾼": cmds,
           "비고": "자동으로 띄우지 않음. 다시 띄우면 일꾼은 지시.md 를 처음부터 다시 수행."}
    rec["재개"] = out
    os.makedirs(os.path.dirname(P["상태"]), exist_ok=True)
    json.dump(rec, open(P["상태"], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(("멈춤 표시 치움" if had else "멈춤 표시 없음") + f" · 다시 띄울 일꾼 {len(cmds)}")
    for c in cmds: log("  " + c["명령"])
    return out


def status(art=ART0):
    P = paths(art)
    return {"멈춤표시": os.path.exists(P["표시"]), "도는일": _running(P), "잠금": os.path.exists(P["잠금"]),
            "일꾼": _workers(P, procs()), "대기요청": _pending(P)}


def self_test():
    """임시 뿌리에서만. 진짜 D:\\art_train\\요청 · 진짜 일꾼을 건드리지 않음(프로세스 목록은 가짜 일꾼만 돌려줌)."""
    ok = True; py = sys.executable.replace("pythonw.exe", "python.exe"); spawned = []
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    root = tempfile.mkdtemp(prefix="공정멈춤검사_")
    must(os.path.normcase(os.path.abspath(root)) != os.path.normcase(ART0) and not os.path.abspath(root).lower().startswith(ART0.lower()),
         f"검사 뿌리는 진짜 art 밖 임시 폴더({root})")
    P = paths(root)
    for d in (P["요청"], os.path.join(P["요청"], "줄"), os.path.join(P["요청"], "기록"), P["둘째"], P["상비"]): os.makedirs(d, exist_ok=True)
    def sp(code):
        p = subprocess.Popen([py, "-c", code], creationflags=NOWIN, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); spawned.append(p); return p
    try:
        # 가짜 그리는 일(4초 뒤 끝남) · 가짜 계산 일(끝난 pid) · 가짜 일꾼(손주 프로세스까지) · 끝난 일꾼 · 자기 자신
        draw = sp("import time; time.sleep(4)")
        json.dump({"이름": "가짜그림", "pid": draw.pid}, open(P["진행"]["그림"], "w", encoding="utf-8"), ensure_ascii=False)
        json.dump({"이름": "가짜계산", "pid": 99999999}, open(P["진행"]["계산"], "w", encoding="utf-8"), ensure_ascii=False)
        gfile = os.path.join(root, "손주pid.txt")
        wk = sp("import subprocess,sys,time; c=subprocess.Popen([sys.executable,'-c','import time; time.sleep(300)'], creationflags=0x08000000); "
                f"open(r'{gfile}','w').write(str(c.pid)); time.sleep(300)")
        for _ in range(50):
            if os.path.exists(gfile) and open(gfile).read().strip(): break
            time.sleep(0.2)
        gpid = int(open(gfile).read().strip())
        for n, s in (("가짜일꾼", {"상태": "도는 중", "pid": wk.pid, "모델": "opus", "시작": "x"}),
                     ("끝난일꾼", {"상태": "끝", "pid": 99999998, "모델": "opus"}),
                     ("나자신", {"상태": "도는 중", "pid": os.getpid(), "모델": "fable"})):
            os.makedirs(os.path.join(P["SDK"], n), exist_ok=True)
            json.dump(s, open(os.path.join(P["SDK"], n, "상태.json"), "w", encoding="utf-8"), ensure_ascii=False)
            open(os.path.join(P["SDK"], n, "지시.md"), "w", encoding="utf-8").write("가짜")
        json.dump({"작업": "큐원"}, open(os.path.join(P["요청"], "a_대기.json"), "w", encoding="utf-8"), ensure_ascii=False)
        fake_plist = lambda: [{"pid": wk.pid, "ppid": 1, "명령": f"pythonw SDK작업띄우기.py 가짜일꾼 opus"},
                              {"pid": 4242, "ppid": 1, "명령": "pythonw SDK작업띄우기.py 경량판시험 opus"},   # 진짜 일꾼 이름 — 뿌리에 없으므로 무시돼야 함
                              {"pid": os.getpid(), "ppid": 1, "명령": "python 공정멈춤.py 자체검사"}]
        killed_ids = []
        def kill_guard(pid):
            if pid not in (wk.pid,): raise RuntimeError(f"가짜 아닌 pid {pid} 를 끄려 함")
            killed_ids.append(pid); return kill_tree(pid)
        # 줄 처리기와 같은 표시 이름인지
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import art_jobs as AJ
        must(AJ.STOP_NAME == STOP_NAME, "멈춤 표시 이름이 art_jobs.STOP_NAME 과 같음")
        r = stop(root, wait=30, poll=0.5, kill_=kill_guard, plist_=fake_plist, me=os.getpid(), log=lambda *_: None)
        req0 = AJ.REQ
        try:
            AJ.REQ = P["요청"]; must(AJ._stopped(), "멈춤 뒤 art_jobs._stopped() 참(새 요청 안 집음)")
        finally: AJ.REQ = req0
        must(os.path.exists(P["표시"]) and not os.path.exists(P["잠금"]), "멈춤 표시 있음 · 줄 잠금은 쥐지 않음")
        must(r["기다림결과"] == "모두 끝남" and 3 <= r["기다린초"] < 30, f"그리는 일이 끝날 때까지 기다림({r['기다린초']}초)")
        must([w["이름"] for w in r["끈일꾼"]] == ["가짜일꾼"] and killed_ids == [wk.pid], "도는 일꾼만 끔(끝난 일꾼·진짜 이름 일꾼 무시)")
        must(not alive(wk.pid) and not alive(gpid), "일꾼과 그 하위 프로그램(손주)까지 꺼짐")
        must([w["이름"] for w in r["건너뛴일꾼"]] == ["나자신"], "이 도구를 부른 쪽(조상)은 끄지 않음")
        must(r["대기요청"]["요청"] == ["a_대기"] and os.path.exists(P["상태"]), "대기 요청 목록·상태 파일 남김")
        must(r["안전"], "남은 도는 일·잠금·살아남은 일꾼 없음")
        # 기다림 한도 넘김: 오래 도는 그림 일은 끊지 않고 「남음」으로
        long_ = sp("import time; time.sleep(60)")
        json.dump({"이름": "긴그림", "pid": long_.pid}, open(P["진행"]["그림"], "w", encoding="utf-8"), ensure_ascii=False)
        r2 = stop(root, wait=1.5, poll=0.5, kill_=kill_guard, plist_=lambda: [], me=os.getpid(), log=lambda *_: None)
        must("그림" in r2["기다림후_남은일"] and alive(long_.pid) and not r2["안전"], "한도 안에 안 끝난 그림 일은 끊지 않고 남음으로 적음")
        long_.kill()
        # 재개
        json.dump(r, open(P["상태"], "w", encoding="utf-8"), ensure_ascii=False)
        out = resume(root, log=lambda *_: None)
        must(not os.path.exists(P["표시"]) and out["멈춤표시치움"], "재개: 멈춤 표시 치움")
        req0 = AJ.REQ
        try:
            AJ.REQ = P["요청"]; must(not AJ._stopped(), "재개 뒤 art_jobs._stopped() 거짓")
        finally: AJ.REQ = req0
        must([c["이름"] for c in out["다시띄울일꾼"]] == ["가짜일꾼"] and "SDK작업띄우기.py" in out["다시띄울일꾼"][0]["명령"]
             and alive(wk.pid) is False, "재개: 안 끝난 일꾼의 다시 띄울 명령만 보여 줌(자동으로 안 띄움)")
        json.dump({"상태": "끝"}, open(os.path.join(P["SDK"], "가짜일꾼", "상태.json"), "w", encoding="utf-8"))
        must(resume(root, log=lambda *_: None)["다시띄울일꾼"] == [], "끝난 일꾼은 다시 띄울 목록에서 뺌")
    finally:
        for p in spawned:
            try: p.kill()
            except Exception: pass
        try:
            g = int(open(os.path.join(root, "손주pid.txt")).read().strip())
            if alive(g): kill_tree(g)
        except Exception: pass
    print("공정멈춤 자체검사", "통과" if ok else "실패", "· 임시 뿌리", root)
    return ok, root


if __name__ == "__main__":
    a = sys.argv[1:]
    def opt(k, d):
        if k in a: i = a.index(k); v = a[i + 1]; del a[i:i + 2]; return v
        return d
    art = opt("--뿌리", ART0); wait = float(opt("--기다림", "300"))
    cmd = a[0] if a else "상태"
    if cmd == "멈춤": r = stop(art, wait=wait); sys.exit(0 if r["안전"] else 2)
    elif cmd == "재개": resume(art)
    elif cmd == "자체검사": sys.exit(0 if self_test()[0] else 1)
    else: print(json.dumps(status(art), ensure_ascii=False, indent=1))
