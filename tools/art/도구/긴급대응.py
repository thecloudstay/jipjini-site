# -*- coding: utf-8 -*-
r"""긴급 대응 — 실패가 접수되면 이 컴퓨터 안의 클로드(명령줄)를 바로 불러 원인 분석 → 수정 → 자체검사 → 다시 넣기 → 표 닫기를 시킨다(2026-12-02 감독).

구조(3단):
  1단 긴급접수.py 가 실패를 표로 묶음(토큰 0) — 3060 놀음·요청 사라짐·엉뚱한 그림·30분 안 풀림은 문제 글(기록\알림대기\문제_*.json)도 남김
  2단 이 도구가 열린 표를 클로드에게 넘김 — 같은 표는 횟수가 늘 때만, 표마다 최대 2번, 부름이 끝난 뒤 2분 쉼(부르는 동안에도 접수는 계속), 하루 최대 30번
  3단 2번 넘겨도 안 닫힌 표는 「감독에게」로 표시 — 대화창의 감독이 이어받음

쓰기:
  pythonw 긴급대응.py 지킴        30초마다 접수 → 필요하면 부름(창 없음, 한 개만 돎)
  python 긴급대응.py 한번         한 번만 접수·부름
  python 긴급대응.py 자체검사
기록: 기록\긴급\대응기록\<때>.txt (클로드의 답) · 기록\긴급\대응상태.json · 고치기 전 파일은 기록\긴급\고침전\<때>\
"""
import glob, json, os, shutil, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 긴급접수 as E

CODE = r"D:\croll\코드"
GAP, PER_TICKET, PER_DAY, LIMIT_S = 120, 2, 30, 1500   # 부름이 끝난 뒤 2분 쉼 · 한 번에 25분까지
MODEL = "opus"   # 2026-12-02 02:16 페이블 사용량 소진 — 오퍼스로 전환(대표 지시)


def api_env():
    """2026-12-02 대표 「200달러 토큰」: 구독 주간 한도 대신 개발용 크레딧(API)으로 돌리게.
    D:\\art_train\\규격서\\비밀\\api키.txt 가 있으면 그 키를 이 작업의 클로드에만 넘김(컴퓨터 전체 설정은 건드리지 않음). 없으면 예전처럼 구독."""
    e = dict(os.environ, PYTHONUTF8="1")
    try:
        k = open(r"D:\art_train\규격서\비밀\api키.txt", encoding="utf-8").read().strip()
        if k.startswith("sk-ant-"): e["ANTHROPIC_API_KEY"] = k
    except OSError: pass
    return e


def claude_exe():
    c = shutil.which("claude")
    if c: return c
    g = glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Anthropic.ClaudeCode_*\claude.exe"))
    return g[0] if g else None


def paths(art=None):
    p = E.P(art); root = os.path.dirname(p["열림"])
    p.update(상태=os.path.join(root, "대응상태.json"), 대응=os.path.join(root, "대응기록"), 잠금=os.path.join(root, "대응.lock"), 고침전=os.path.join(root, "고침전"))
    return p


PROMPT = r"""너는 집지니 애니 1화 미술팀의 긴급 대응 당번이다. 이 컴퓨터에서 도는 제작 공정에 실패가 접수됐다. 원인을 찾아 고치고 다시 돌게 한 뒤 표를 닫아라. 사람에게 묻지 말고 끝까지 처리한다. 모든 글은 한국어로만.

[열린 표] {tickets}
표 파일: D:\art_train\기록\긴급\열림\<표>.json — 증거(요청·기록 끝·컷 그리기 요약)가 들어 있다. 먼저 읽어라.

[환경]
- 코드: D:\croll\코드 (도구는 D:\croll\코드\도구). 작업 자료: D:\art_train. 파이썬: C:\Users\thecl\AppData\Local\Python\pythoncore-3.15-64\python.exe (환경 변수 PYTHONUTF8=1 을 주고 돌릴 것).
- 요청은 D:\art_train\요청\ 바로 아래에 json 으로 넣는다(요청\줄 은 줄 상태 표시 폴더 — 넣지 말 것). 기록은 요청\기록\<일감>.txt, 끝난 요청은 요청\끝.
- 컷 그리기 실패는 「도구\컷그리기요청.py 계획」을 돌려 D:\art_train\기록\컷그리기\계획_최근.md 의 건너뜀 까닭을 본다.
- 알려진 것: 종료 값 1 이 고장이 아닌 경우가 있다 — 컷그리기요청 「그릴 것 없음」, 뼈대시험 「일부 컷 불합격」. 그래도 왜 그릴 것이 없는지(막힌 컷의 까닭)는 끝까지 본다.

[차례]
1. 증상이 아니라 실패가 생기는 뿌리 자리를 찾는다. 기록이 비어 있으면 같은 명령을 손으로 돌려 출력을 본다.
2. 코드를 고치기 전에 그 파일을 {backup} 폴더에 그대로 복사해 둔다. 고친 뒤 그 도구의 「자체검사」를 돌려 통과를 확인한다. 통과 못 하면 복사해 둔 파일로 되돌린다.
3. 막혔던 일감을 다시 넣고 실제로 종료 값 0 과 결과물이 나오는지 확인한다.
4. 고친 표는 닫는다: python D:\croll\코드\도구\긴급접수.py 닫기 "<표>" "<원인>" "<고친것>"
   못 고친 표는 닫지 말고, 표 파일에 「조사」 칸으로 알아낸 것을 덧붙인다.
5. 고친 파일 목록을 D:\art_train\기록\긴급\고친파일.json 에 덧붙인다(때·파일·까닭) — 감독이 저장소에 반영한다.
6. 마지막에 짧게 적는다: 원인, 고친 것, 남은 것.

[3060 놀고 있음 표] 표 이름이 3060_놀고_있음 이면 고장이 아니라 일감 부족·막힘이다. 증거의 감독요약·줄 막힘·요청 거부 표를 읽어 까닭을 가르고, 막힌 요청을 풀거나 상비 줄(D:\art_train\상비요청)을 공정 우선순위(도구\공정우선순위.py)대로 채워 3060 이 실제로 바빠지는지(자원순찰 다음 갱신) 확인한 뒤 닫아라. 곁가지 일감으로 채우지 말고 목표 공정(큐원 소품 → 인물 → 배경) 순서로.

[요청_사라짐 표] 요청 파일이 옮겨 간 곳도 실행 기록도 없이 없어졌다. 증거의 「사라진것」 이름으로 같은 때의 감시·상비 공급(상비요청\기록.txt)·곁줄·본편공급 기록을 뒤져 누가 지웠는지 찾고, 그 자리에서 막은 뒤 요청을 다시 넣어라.
[엉뚱한그림_<회차> 표] 결과 그림 이름이 주문 그림 id 와 다르다(큐원이 다른 갈래로 빠짐). 요청\기록\<요청>.txt 로 qwen_edit 가 어느 갈래로 갔는지 보고, 주문·요청 이름(끝에 「_화그림」)을 고쳐 다시 넣어라. 엉뚱한 그림은 지우지 않는다.

[금지] 원인을 모른 채 다시 돌리기만 하는 것. 합격선(검사 기준)을 낮추는 것. 파일·폴더 지우기. D:\croll\코드 와 D:\art_train 밖을 고치는 것. 프로그램 설치. 깃 명령."""


def pick(opened, st, now):
    """넘길 표 고르기 → (넘길 표들, 감독에게 넘어간 표들)."""
    go, up = [], []
    for t in opened:
        s = (st.get("표") or {}).get(t["표"]) or {}
        if int(s.get("부름") or 0) >= PER_TICKET: up.append(t["표"]); continue
        if int(s.get("횟수") or 0) >= int(t["횟수"]): continue   # 지난번 부른 뒤 새 실패가 없음
        go.append(t["표"])
    day = time.strftime("%Y-%m-%d", time.localtime(now))
    used = int((st.get("하루") or {}).get(day) or 0)
    if not go: return [], up, "넘길 표 없음"
    if now - float(st.get("마지막부름초") or 0) < GAP: return [], up, "부름 간격 안"
    if used >= PER_DAY: return [], up, "하루 한도"
    return go, up, None


def call(tickets, p, runner=None):
    stamp = time.strftime("%m%d_%H%M%S"); backup = os.path.join(p["고침전"], stamp); os.makedirs(backup, exist_ok=True); os.makedirs(p["대응"], exist_ok=True)
    prompt = PROMPT.format(tickets=", ".join(tickets), backup=backup)
    out = os.path.join(p["대응"], stamp + ".txt")
    if runner: txt, rc = runner(prompt)
    else:
        exe = claude_exe()
        if not exe: txt, rc = "클로드 명령줄 없음", 127
        else:
            cmd = [exe, "-p", prompt, "--model", MODEL, "--permission-mode", "acceptEdits", "--add-dir", os.path.dirname(os.path.dirname(os.path.dirname(p["열림"]))),
                   "--allowedTools", "Read", "Edit", "Write", "Glob", "Grep", "Bash",
                   "--disallowedTools", "Bash(rm *)", "Bash(del *)", "Bash(rmdir *)", "Bash(Remove-Item *)", "Bash(git *)", "Bash(winget *)", "Bash(npm *)", "Bash(pip *)", "WebFetch", "WebSearch"]
            try:
                r = subprocess.run(cmd, cwd=CODE, stdin=subprocess.DEVNULL, capture_output=True, timeout=LIMIT_S,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), env=api_env())
                txt, rc = r.stdout.decode("utf-8", "replace") + "\n" + r.stderr.decode("utf-8", "replace")[-2000:], r.returncode
            except subprocess.TimeoutExpired: txt, rc = f"시간 넘음({LIMIT_S}초)", 124
            except Exception as e: txt, rc = f"{type(e).__name__} {e}", 1
    with open(out, "w", encoding="utf-8") as f: f.write(f"표: {tickets}\n종료 값 {rc}\n\n{txt}")
    return rc, out


def once(art=None, runner=None, now=None):
    p = paths(art); now = now or time.time()
    s = E.collect(art); st = E._load(p["상태"], {}) or {}
    opened = s["목록"]; go, up, why = pick(opened, st, now)
    st["감독에게"] = up; st["본때"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)); st["열린표"] = len(opened)
    if not go: st["마지막결과"] = why; E._dump(p["상태"], st); return {"부름": False, "까닭": why, "감독에게": up}
    cnt = {t["표"]: t["횟수"] for t in opened}; tb = st.setdefault("표", {})
    for n in go: tb[n] = {"부름": int((tb.get(n) or {}).get("부름") or 0) + 1, "횟수": cnt[n], "때": st["본때"]}
    day = time.strftime("%Y-%m-%d", time.localtime(now)); hd = st.setdefault("하루", {}); hd[day] = int(hd.get(day) or 0) + 1
    st["마지막부름초"] = now; st["마지막결과"] = "부르는 중: " + ", ".join(go); E._dump(p["상태"], st)   # 부르기 전에 적음 — 도중에 죽어도 같은 표를 연달아 부르지 않게
    rc, out = call(go, p, runner)
    st = E._load(p["상태"], {}) or st; st["마지막결과"] = f"불렀음(종료 값 {rc}) — {out}"; st["마지막부름초"] = now if runner else time.time(); E._dump(p["상태"], st)
    E.collect(art)
    return {"부름": True, "표": go, "종료값": rc, "기록": out, "감독에게": up}


def alive(pid):
    try:
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
        if not h: return False
        code = ctypes.c_ulong(); ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code)); ctypes.windll.kernel32.CloseHandle(h)
        return code.value == 259
    except Exception: return False


def watch():
    p = paths(); os.makedirs(os.path.dirname(p["잠금"]), exist_ok=True)
    old = E._load(p["잠금"], {}) or {}
    if old.get("pid") and int(old["pid"]) != os.getpid() and alive(old["pid"]): return 0   # 이미 하나 돎
    E._dump(p["잠금"], {"pid": os.getpid(), "시작": time.strftime("%Y-%m-%d %H:%M:%S")})
    import threading
    def safe(fn):
        try: fn()
        except Exception as e:
            try:
                with open(os.path.join(os.path.dirname(p["잠금"]), "대응_오류.txt"), "a", encoding="utf-8") as f: f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {type(e).__name__} {e}\n")
            except Exception: pass
    worker = None; proxy = None
    while True:   # 고침 2026-12-02: 부르는 동안에도 접수는 30초마다 계속(예전엔 부름이 끝날 때까지 새 실패를 못 받았다) · 부름은 한 번에 하나
        if worker is not None and worker.is_alive(): safe(E.collect)
        else: worker = threading.Thread(target=safe, args=(once,), daemon=True); worker.start()
        if proxy is None or not proxy.is_alive():   # 2026-12-02 대리 감독: 감독이 한도로 30분 넘게 조용하면 200달러 키로 이어받음
            import 대리감독 as P
            proxy = threading.Thread(target=safe, args=(P.tick,), daemon=True); proxy.start()
        time.sleep(30)


def selftest():
    import tempfile
    bad = []
    def must(c, m): print(("통과 " if c else "실패 ") + m, flush=True); c or bad.append(m)
    d = tempfile.mkdtemp(prefix="긴급대응_"); p = paths(d); os.makedirs(p["기록"]); os.makedirs(p["끝"])
    def add(line):
        with open(p["감시"], "a", encoding="utf-8") as f: f.write(line + "\n")
    calls = []
    def fake(prompt): calls.append(prompt); return "원인: 시험", 0
    t0 = 1_800_000_000
    must(once(d, fake, t0)["부름"] is False, "열린 표가 없으면 부르지 않음")
    add("2026-12-02 02:00:00 판단필요: 4_본편_그리기_x_실패재시도: 다시 돌려도 실패(종료 값 1)")
    r = once(d, fake, t0 + 1); must(r["부름"] and r["표"] == ["4_본편_그리기_x"] and "4_본편_그리기_x" in calls[0] and "고침전" in calls[0], "새 실패 → 바로 부름(표 이름·고치기 전 복사 폴더가 지시문에)")
    must(once(d, fake, t0 + 100)["부름"] is False, "새 실패가 없으면 같은 표로 다시 부르지 않음")
    add("2026-12-02 02:01:00 판단필요: 4_본편_그리기_x_실패재시도: 다시 돌려도 실패(종료 값 1)")
    must(once(d, fake, t0 + 60)["부름"] is False, "부름 사이 쉼을 지킴")
    must(once(d, fake, t0 + 1400)["부름"] is True, "쉼이 지나고 실패가 늘었으면 다시 부름")
    add("2026-12-02 02:30:00 판단필요: 4_본편_그리기_x_실패재시도: 다시 돌려도 실패(종료 값 1)")
    r = once(d, fake, t0 + 9000); must(r["부름"] is False and r["감독에게"] == ["4_본편_그리기_x"], "표마다 2번까지 — 그 뒤는 감독에게")
    must(len(calls) == 2 and len(glob.glob(os.path.join(p["대응"], "*.txt"))) >= 1, "부름 기록이 남음")
    shutil.rmtree(d, ignore_errors=True)
    print("시험 전부 통과" if not bad else f"시험 실패 {len(bad)}: {bad}"); return 1 if bad else 0


def main(a):
    c = a[0] if a else "한번"
    if c == "자체검사": return selftest()
    if c == "지킴": return watch()
    r = once(); print(json.dumps(r, ensure_ascii=False)); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
