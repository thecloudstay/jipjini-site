# -*- coding: utf-8 -*-
r"""곁줄 — 본 그림 줄이 그래픽 카드를 안 쓰는 일(처리 장치 위주의 「실행」)을 돌리는 동안 노는 3060 으로 상비 그리기를 하나 곁들인다.

왜: 요청 처리기(art_jobs.py)의 그림 줄은 하나씩만 돌려서, 처리 장치만 쓰는 일이 그림 줄을 잡고 있으면 3060 이 10~14% 로 논다(2026-12-01 실측).

2026-12-01 22:05 사고(대표 컴퓨터): 그림 줄 painter(상비1201_표정_eomma)와 곁줄 painter(상비1201_표정_rang)가 한 그림 프로그램(3060)에서
  동시에 돌아 둘 다 장당 약 114초(혼자면 34초). 혼자 2장 = 68초, 겹쳐 2장 = 114초 → 합계 처리량이 0.60배(40% 손해).
  → 「겹쳐 그리기는 이득이 없다」. 곁줄은 3060 이 확실히 놀 때만 띄운다.
  원인(옛 코드): ① 띄우는 순간 한 번만, 표본 1개(순간값)로 판정 ② 3060 을 0번 카드로 가정(1050 이 0번이면 엉뚱한 카드를 잼)
  ③ 줄 나눔(lanes.py) 뒤 블렌더 일은 요청\줄\계산.json 에 표시되는데 곁줄은 진행중.json 만 봄(블렌더 EEVEE 가 3060 을 쓰는 것을 못 봄)
  ④ 곁줄은 처리기·상비 공급이 모르는 자리(상비요청\곁줄.json)에 표시 → 그림 줄의 실행 일이 끝나면 상비 공급이 그리기를 올리고
     처리기가 곁줄을 모른 채 painter 를 띄움 ⑤ 잠금이 없어 두 번 겹쳐 불릴 수 있음.

띄우는 조건(모두 만족해야 띄움 — 하나라도 아니면 「안 함」과 까닭을 기록)
  ① 그림 줄(진행중.json)이 살아 있는 「실행」 일을 돌리는 중이고 그 도구가 3060 쓰는 도구(블렌더·그리기)가 아님(그리기·학습·채점 등 3060 일이면 안 함,
     그림 줄이 비어 있으면 상비 공급이 그림 줄로 올리는 것이 낫다 → 안 함)
  ② 그림 줄에 기다리는 다른 요청이 없음(실행이 끝나자마자 그리기가 시작돼 겹치는 것을 줄임)
  ③ 계산 줄(요청\줄\계산.json)이 비어 있고 블렌더(blender.exe)가 떠 있지 않음
  ④ 3060(이름으로 찾음) 표본이 최근 150초 안에 3개 이상, 첫 표본~마지막 표본 40초 이상, 모든 표본이 사용률 40% 미만·메모리 8000MB 미만
     표본은 부를 때마다 하나씩(순찰이 30초마다 부름 → 약 60초에 3개) 상비요청\곁줄표본.json 에 쌓는다(순찰의 40초 한도 안에서 끝남).
     문턱 근거: 처리 장치 일만 돌 때 3060 사용률 10~14%(2026-12-01 실측 두 번), 그릴 때는 거의 가득. 40% 는 그 사이.
                표본 폭 40초 이상 > 한 장 34초 → 다른 그리기가 있으면 표본 하나는 반드시 높게 잡힘(장과 장 사이 틈에 속지 않음).
                메모리 8000MB 는 예전 값 그대로(그림 프로그램에 모델이 올라가 있어도 곁줄은 같은 그림 프로그램을 쓰므로 추가 적재 없음).
  ⑤ 그림 프로그램이 떠 있음  ⑥ 곁줄은 한 번에 하나, 상비요청\ 의 주문서 있는 그리기 요청만
게임 실행 여부는 보지 않는다(대표 규칙: 게임 중에도 그리기는 계속). 게임이 3060 을 쓰면 ④ 의 표본에 그대로 드러난다.
이미 떠 있는 곁줄 일감은 건드리지 않는다(끝날 때까지 두고, 끝나면 정리만).
잠금: 상비요청\곁줄.lock(동시에 두 번 안 돎, 120초 지나면 죽은 잠금으로 치움). 기록: 곁줄기록.txt(시작·끝) · 곁줄실행기록.txt(부를 때마다 한 줄, 2000줄).
창 없이 돈다(nvidia-smi·painter 모두 창 없음 깃발). 인증 키·비밀값은 다루지 않는다.
표시(상비요청\곁줄.json, 2026-12-01 곁줄 인지): painter 를 띄울 때 쓰고(시작초 포함), 순찰이 부를 때마다 곁줄이 살아 있으면 수정 시각을 고친다(갱신).
  처리기(art_jobs.py)·상비 공급(standby_feed.py)은 lanes.side_lane() 으로 이 표시를 읽어, 곁줄이 도는 동안 그림 줄에 새 일을 올리지 않는다
  (④ 결함의 근본 자리). 120초 넘게 갱신이 없거나 pid 가 끝났으면 두 쪽 모두 없는 것으로 본다(곁줄이 죽어도 줄이 갇히지 않음).
쓰는 법: 곁줄.py          (한 번 보고 끝남 — 순찰이 30초마다 부름)
        곁줄.py 상태
        곁줄.py 자체검사
"""
import glob, json, os, re, shutil, subprocess, sys, time

ART = os.environ.get("JJ_ART", r"D:\art_train")
REQ = os.path.join(ART, "요청"); SB = os.path.join(ART, "상비요청")
CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EPY = r"C:\comfy\ComfyUI_windows_portable\python_embeded\python.exe"
RUN = os.path.join(REQ, "진행중.json"); CALC = os.path.join(REQ, "줄", "계산.json"); ST = os.path.join(SB, "곁줄.json")
ING = os.path.join(SB, "곁줄중"); END = os.path.join(SB, "곁줄끝"); LOG = os.path.join(SB, "곁줄기록.txt")
RLOG = os.path.join(SB, "곁줄실행기록.txt"); SMP = os.path.join(SB, "곁줄표본.json"); LOCK = os.path.join(SB, "곁줄.lock")
SAFE = re.compile(r"^[0-9A-Za-z가-힣_\-]{1,40}$")
NOWIN = 0x08000000 if os.name == "nt" else 0
FLAGS = (0x00000008 | 0x00000200 | 0x08000000) if os.name == "nt" else 0
계산일 = ("실행",)                          # 그림 줄이 이 종류를 돌릴 때만 곁줄을 연다(그래픽 카드를 안 쓰는 일)
삼공육공도구 = ("뼈대시험", "세트찍기", "인피니젠방", "집그리기", "세트일괄")   # 「실행」이어도 3060 을 쓰는 도구(앞 셋 블렌더, 뒤 둘 그리기 포함)
블렌더이름 = ("blender.exe",)
GPU_MAX_USE = 40.0; GPU_MAX_MB = 8000.0
표본수 = 3; 표본폭초 = 40.0; 표본창초 = 150.0     # 150초 안 3개 이상, 폭 40초 이상(한 장 34초보다 김)
잠금초 = 120.0


def _log(m, p=None):
    try:
        os.makedirs(SB, exist_ok=True)
        with open(p or LOG, "a", encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + m + "\n")
    except Exception: pass


def _rlog(m):
    """부를 때마다 한 줄 — 2000줄만 남김."""
    _log(m, RLOG)
    try:
        with open(RLOG, encoding="utf-8") as f: ls = f.readlines()
        if len(ls) > 2200:
            with open(RLOG, "w", encoding="utf-8") as f: f.writelines(ls[-2000:])
    except Exception: pass


def _jl(p, d=None):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return d


def _alive(pid):
    try: pid = int(pid)
    except Exception: return False
    if pid <= 0: return False
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, pid)
            if not h: return False
            c = ctypes.c_ulong(); ok = k.GetExitCodeProcess(h, ctypes.byref(c)); k.CloseHandle(h)
            return bool(ok) and c.value == 259
        except Exception: return False
    try: os.kill(pid, 0); return True
    except Exception: return False


def _pick3060(text):
    """nvidia-smi 「이름, 사용률, 쓴MB」 줄들 → 3060 의 (사용률, 쓴MB). 번호 순서는 믿지 않는다(1050 이 0번일 수 있음)."""
    for ln in (text or "").splitlines():
        a = [x.strip() for x in ln.split(",")]
        if len(a) >= 3 and "3060" in a[0]:
            try: return float(a[1]), float(a[2])
            except ValueError: return None
    return None


def _gpu0():
    """3060 의 (사용률%, 쓴MB). 못 읽으면 None. 창 없이 15초 한도."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=15, creationflags=NOWIN).stdout
        return _pick3060(r)
    except Exception: return None


def _procs():
    """떠 있는 프로그램 이름(소문자) 모음. 윈도 API(스냅숏)로 — tasklist 매달림(2026-12-01 27분 멈춤) 자리를 피함. 못 읽으면 None."""
    if os.name != "nt": return None
    try:
        import ctypes
        from ctypes import wintypes
        class PE(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("pid", wintypes.DWORD), ("heap", ctypes.c_size_t),
                        ("mod", wintypes.DWORD), ("thr", wintypes.DWORD), ("ppid", wintypes.DWORD), ("pri", ctypes.c_long),
                        ("flags", wintypes.DWORD), ("exe", ctypes.c_wchar * 260)]
        k = ctypes.windll.kernel32
        k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        h = k.CreateToolhelp32Snapshot(0x2, 0)
        if not h or h == ctypes.c_void_p(-1).value: return None
        out = set(); e = PE(); e.dwSize = ctypes.sizeof(PE)
        try:
            ok = k.Process32FirstW(ctypes.c_void_p(h), ctypes.byref(e))
            while ok:
                out.add(e.exe.lower()); ok = k.Process32NextW(ctypes.c_void_p(h), ctypes.byref(e))
        finally: k.CloseHandle(ctypes.c_void_p(h))
        return out
    except Exception: return None


def _comfy_up():
    try:
        import urllib.request
        urllib.request.urlopen("http://127.0.0.1:8188/system_stats", timeout=3).read(); return True
    except Exception: return False


def _곁줄허용():
    """규격서\큐원제작_허용목록.json 「곁줄_단독그리기」(없거나 못 읽으면 거짓 — 자체 모델 단독 그리기는 받지 않음)."""
    try: return bool(json.load(open(os.path.join(ART, "규격서", "큐원제작_허용목록.json"), encoding="utf-8")).get("곁줄_단독그리기"))
    except Exception: return False


def _spawn(rn, st, lf):
    return subprocess.Popen([EPY, "-u", os.path.join(CODE, "painter.py"), rn, st], cwd=CODE, stdout=lf, stderr=subprocess.STDOUT,
                            creationflags=FLAGS, close_fds=True, env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1"))


def _표본(now):
    """3060 표본 하나를 더해 쌓고(150초 넘은 것은 버림) → (통과?, 설명). 못 읽은 표본은 「여유 없음」으로 친다."""
    g = _gpu0()
    s = [x for x in (_jl(SMP, []) or []) if isinstance(x, dict) and now - float(x.get("t", 0)) <= 표본창초 and float(x.get("t", 0)) <= now]
    s.append({"t": now, "use": None if g is None else g[0], "mb": None if g is None else g[1]})
    s = s[-12:]
    try:
        with open(SMP, "w", encoding="utf-8") as f: json.dump(s, f, ensure_ascii=False)
    except Exception: pass
    if any(x.get("use") is None for x in s): return False, "3060 을 못 읽은 표본이 있음"
    hi_u = max(float(x["use"]) for x in s); hi_m = max(float(x["mb"]) for x in s)
    span = s[-1]["t"] - s[0]["t"]
    desc = f"표본 {len(s)}개·폭 {span:.0f}초·최고 {hi_u:.0f}%·{hi_m:.0f}MB"
    if hi_u >= GPU_MAX_USE or hi_m >= GPU_MAX_MB: return False, "3060 여유 없음(" + desc + ")"
    if len(s) < 표본수 or span < 표본폭초: return False, "표본 모으는 중(" + desc + ")"
    return True, desc


def _그림줄대기():
    """요청 폴더에 그림 줄로 갈 기다리는 요청이 있나(실행 끝나자마자 그리기가 시작돼 겹치는 것을 줄임)."""
    if CODE not in sys.path: sys.path.insert(0, CODE)
    try: import lanes as LN
    except Exception: LN = None
    ps = [p for p in glob.glob(os.path.join(REQ, "*.json")) if os.path.basename(p) not in ("진행중.json", "감시중.json")]
    names = {os.path.basename(p)[:-5] for p in ps}
    for p in ps:
        j = _jl(p, {}) or {}
        lane = LN.lane_of(j)[0] if LN else ("그림" if j.get("작업") != "실행" else "계산")
        if lane != "그림": continue
        # 2026-12-02 효4: 「준비됨」을 기다리는 공정표 요청·「뒤에」로 기다리는 요청은 지금 그림 줄에 못 올라옴 → 곁줄을 막지 않음
        # (예전엔 공정표가 미리 세운 요청이 늘 있어 공정표가 서 있는 동안 곁줄이 한 번도 안 돎)
        if LN and isinstance(j, dict) and (not LN.prereq(j, ART)[0] or LN.deps_waiting(j, names - {os.path.basename(p)[:-5]}, set())): continue
        return os.path.basename(p)[:-5]
    return None


def 판정(now):
    """띄워도 되나 → (참/거짓, 까닭). 놀이 프로그램 실행 여부는 일부러 보지 않는다(3060 표본에 드러남)."""
    r = _jl(RUN)
    if not r: return False, "그림 줄이 비어 있음 — 상비 공급이 그림 줄로 올림"
    if not _alive(r.get("pid")): return False, "그림 줄 표시의 일이 끝남(정리 전)"
    rq = r.get("요청") or {}
    if rq.get("작업") not in 계산일: return False, f"그림 줄이 3060 일 중({rq.get('작업')} · {r.get('이름')})"
    if str(rq.get("파일") or "") in 삼공육공도구: return False, f"그림 줄이 3060 쓰는 도구 중({rq.get('파일')})"
    w = _그림줄대기()
    if w: return False, f"그림 줄에 기다리는 요청 있음({w})"
    c = _jl(CALC)
    if c is not None or os.path.exists(CALC): return False, f"계산 줄(블렌더) 도는 중({(c or {}).get('이름')})"
    ps = _procs()
    if ps and any(b in ps for b in 블렌더이름): return False, "블렌더가 떠 있음"
    ok, why = _표본(now)
    if not ok: return False, why
    if not _comfy_up(): return False, "그림 프로그램이 안 떠 있음"
    return True, why


def _잠금(now):
    os.makedirs(SB, exist_ok=True)
    try:
        if os.path.exists(LOCK) and now - os.path.getmtime(LOCK) > 잠금초: os.remove(LOCK)
    except OSError: pass
    try:
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, str(os.getpid()).encode()); os.close(fd); return True
    except OSError: return False


def 한번(now=None):
    now = time.time() if now is None else now
    if not _잠금(now): return "곁줄 안 함: 다른 곁줄 판정이 도는 중(잠금)"
    try:
        m = _한번(now)
    finally:
        try: os.remove(LOCK)
        except OSError: pass
    _rlog(m); return m


def _한번(now):
    s = _jl(ST)
    if s:
        if _alive(s.get("pid")):     # 떠 있는 곁줄은 건드리지 않음 — 표시 수정 시각만 고침(처리기·상비 공급이 「살아 있음」으로 읽는 갱신)
            try: os.utime(ST, None)
            except OSError: pass
            return "곁줄 도는 중: " + str(s.get("이름"))
        os.makedirs(END, exist_ok=True)
        src = os.path.join(ING, str(s.get("이름")) + ".json")
        if os.path.exists(src): shutil.move(src, os.path.join(END, str(s.get("이름")) + ".json"))
        _log(f"끝 {s.get('이름')} ({s.get('시작')} → {time.strftime('%H:%M:%S')})")
        try: os.remove(ST)
        except OSError: pass
    ok, why = 판정(now)
    if not ok: return "곁줄 안 함: " + why
    r = _jl(RUN) or {}
    for p in sorted(glob.glob(os.path.join(SB, "*.json"))):
        n = os.path.basename(p)[:-5]
        j = _jl(p, {}) or {}
        if not isinstance(j, dict) or j.get("작업") != "그리기": continue
        if not _곁줄허용():   # 2026-12-02 뿌리 고침: 곁줄은 painter 단독 그리기라 규격서\큐원제작_허용목록.json 「곁줄_단독그리기」가 참일 때만
            보 = os.path.join(SB, "보류_큐원전환"); os.makedirs(보, exist_ok=True); shutil.move(p, os.path.join(보, os.path.basename(p)))
            _log(f"단독 그리기 거절 {n} → 보류_큐원전환(큐원 4걸음 + 덧칠로 다시 주문할 것)"); continue
        rn, st = str(j.get("회차", "")), str(j.get("단계", "완성"))
        if not (SAFE.match(rn) and SAFE.match(st)): continue
        if not os.path.exists(os.path.join(ART, "주문", rn + ".json")): continue
        os.makedirs(ING, exist_ok=True); shutil.move(p, os.path.join(ING, n + ".json"))
        lf = open(os.path.join(SB, "곁줄_" + n + ".log"), "a", encoding="utf-8")
        lf.write(f"=== {time.strftime('%Y-%m-%d %H:%M:%S')} 곁줄 시작 {j}\n"); lf.flush()
        pr = _spawn(rn, st, lf)
        with open(ST, "w", encoding="utf-8") as f:
            json.dump({"이름": n, "pid": pr.pid, "시작": time.strftime("%H:%M:%S"), "시작초": time.time(), "본줄": r.get("이름"), "판정": why}, f, ensure_ascii=False)
        _log(f"시작 {n} (본 줄: {r.get('이름')}, {why})")
        return "곁줄 시작: " + n
    return "곁줄 안 함: 상비 그리기 요청이 없음"


def 자체검사():
    import inspect, tempfile
    global ART, REQ, SB, RUN, CALC, ST, ING, END, LOG, RLOG, SMP, LOCK, _gpu0, _procs, _comfy_up, _spawn, _alive
    t = tempfile.mkdtemp()
    ART = t; REQ = os.path.join(t, "요청"); SB = os.path.join(t, "상비요청"); os.makedirs(os.path.join(REQ, "줄")); os.makedirs(SB)
    os.makedirs(os.path.join(t, "주문"))
    os.makedirs(os.path.join(t, "규격서")); json.dump({"곁줄_단독그리기": True}, open(os.path.join(t, "규격서", "큐원제작_허용목록.json"), "w", encoding="utf-8"))   # 옛 흐름 흉내용(실제 목록은 거짓)
    RUN = os.path.join(REQ, "진행중.json"); CALC = os.path.join(REQ, "줄", "계산.json"); ST = os.path.join(SB, "곁줄.json")
    ING = os.path.join(SB, "곁줄중"); END = os.path.join(SB, "곁줄끝"); LOG = os.path.join(SB, "곁줄기록.txt")
    RLOG = os.path.join(SB, "곁줄실행기록.txt"); SMP = os.path.join(SB, "곁줄표본.json"); LOCK = os.path.join(SB, "곁줄.lock")
    gpu = {"v": (10.0, 3000.0)}; procs = {"v": set()}; spawned = []
    class P: pid = 424242
    _gpu0 = lambda: gpu["v"]; _procs = lambda: procs["v"]; _comfy_up = lambda: True
    _spawn = lambda rn, st, lf: (spawned.append(rn), P)[1]
    alive = {os.getpid(), 4242}; _alive = lambda pid: pid in alive
    bad = []
    def chk(c, m):
        if not c: bad.append(m)
    def put(p, j):
        with open(p, "w", encoding="utf-8") as f: json.dump(j, f, ensure_ascii=False)
    def clear():
        for p in (RUN, CALC, SMP):
            if os.path.exists(p): os.remove(p)
    T = 1_000_000.0
    # 상비 그리기 요청 하나 + 주문서
    put(os.path.join(SB, "상비_a.json"), {"작업": "그리기", "회차": "시험회차", "단계": "초안"}); put(os.path.join(t, "주문", "시험회차.json"), {})
    chk(한번(T).startswith("곁줄 안 함: 그림 줄이 비어"), "그림 줄이 비면 안 함")
    put(RUN, {"이름": "eomma", "pid": 4242, "요청": {"작업": "그리기"}})
    chk("3060 일 중" in 한번(T), "그림 줄이 그리는 중이면 안 함(22:05 사고 모양)")
    put(RUN, {"이름": "cpu", "pid": 4242, "요청": {"작업": "실행", "파일": "뼈대시험"}})
    chk("3060 쓰는 도구" in 한번(T), "그림 줄의 블렌더·그리기 실행 도구면 안 함")
    put(RUN, {"이름": "cpu", "pid": 4242, "요청": {"작업": "실행", "파일": "소품오려내기"}})
    put(CALC, {"이름": "뼈대", "pid": 1})
    chk("계산 줄" in 한번(T), "계산 줄(블렌더)이 돌면 안 함")
    os.remove(CALC); procs["v"] = {"blender.exe"}
    chk("블렌더가 떠" in 한번(T), "블렌더 프로그램이 떠 있으면 안 함")
    procs["v"] = set()
    put(os.path.join(REQ, "대기그림.json"), {"작업": "그리기", "회차": "x"})
    chk("기다리는 요청" in 한번(T), "그림 줄에 기다리는 그리기가 있으면 안 함")
    os.remove(os.path.join(REQ, "대기그림.json"))
    put(os.path.join(REQ, "5_공정03_3그리기.json"), {"작업": "실행", "파일": "컷그리기요청", "준비됨": [{"파일": "입체/없음.json", "칸": "전체"}]})
    chk(_그림줄대기() is None, "효4: 준비 안 된 공정표 요청은 곁줄을 막지 않음")
    os.remove(os.path.join(REQ, "5_공정03_3그리기.json"))
    # 표본: 하나·둘로는 안 띄움, 하나라도 문턱 넘으면 안 띄움(순간값 하나로 뚫리던 옛 결함)
    if os.path.exists(SMP): os.remove(SMP)
    chk("표본 모으는 중" in 한번(T), "표본 1개로는 안 띄움")
    chk("표본 모으는 중" in 한번(T + 30), "표본 2개로는 안 띄움")
    gpu["v"] = (95.0, 9000.0)
    chk("여유 없음" in 한번(T + 60), "그리는 중(95%) 표본이 섞이면 안 띄움")
    gpu["v"] = (10.0, 3000.0)
    chk("여유 없음" in 한번(T + 90), "높은 표본이 150초 창 안에 남아 있으면 계속 안 띄움")
    chk(not spawned, "여기까지 하나도 안 띄움")
    gpu["v"] = (None, None); _gpu0 = lambda: None
    chk("못 읽은" in 한번(T + 300), "3060 을 못 읽으면 안 띄움")
    _gpu0 = lambda: gpu["v"]; gpu["v"] = (12.0, 3000.0)
    os.remove(SMP); 한번(T + 500); 한번(T + 520)
    chk("표본 모으는 중" in 한번(T + 530), "폭 30초(<40초)면 아직 안 띄움")
    r = 한번(T + 545)
    chk(r == "곁줄 시작: 상비_a" and spawned == ["시험회차"], "조건 다 맞으면 하나 띄움: " + r)
    chk(os.path.exists(os.path.join(ING, "상비_a.json")), "곁줄중 으로 옮김")
    # 떠 있는 곁줄은 건드리지 않음 — 그림 줄이 그리기로 바뀌어도
    alive.add(424242); put(RUN, {"이름": "eomma", "pid": 4242, "요청": {"작업": "그리기"}})
    r = 한번(T + 600)
    chk(r.startswith("곁줄 도는 중") and os.path.exists(ST) and os.path.exists(os.path.join(ING, "상비_a.json")), "떠 있는 곁줄 유지")
    os.utime(ST, (time.time() - 100, time.time() - 100)); 한번(T + 630)
    chk(time.time() - os.path.getmtime(ST) < 5, "떠 있는 곁줄은 부를 때마다 표시 수정 시각을 고침(처리기·상비 공급이 읽는 갱신)")
    chk(isinstance((_jl(ST) or {}).get("시작초"), float), "표시에 시작초를 남김(처리기 예산 계산용)")
    alive.discard(424242)
    한번(T + 700)
    chk(not os.path.exists(ST) and os.path.exists(os.path.join(END, "상비_a.json")), "끝난 곁줄 정리")
    # 잠금: 살아 있는 잠금이면 물러남, 오래된 잠금은 치움
    open(LOCK, "w").write("1")
    chk("잠금" in 한번(time.time()), "잠금이 있으면 두 번 안 돎")
    os.utime(LOCK, (time.time() - 600, time.time() - 600))
    chk("잠금" not in 한번(time.time()), "오래된 잠금은 치움")
    chk(not os.path.exists(LOCK), "끝나면 잠금 지움")
    # 3060 은 이름으로 찾음(0번이 1050 이어도)
    chk(_pick3060("NVIDIA GeForce GTX 1050, 2, 300\nNVIDIA GeForce RTX 3060, 97, 9100") == (97.0, 9100.0), "3060 을 이름으로 찾음")
    chk(_pick3060("NVIDIA GeForce GTX 1050, 2, 300") is None, "3060 이 없으면 None")
    # 게임 여부는 판정에 쓰지 않음
    srcs = "".join(inspect.getsource(f) for f in (판정, _한번, _표본, _그림줄대기)).lower()
    chk(not any(w in srcs for w in ("league", "riot", "게임", "game_check")), "게임 검사를 판정에 쓰지 않음")
    chk(os.path.exists(RLOG) and len(open(RLOG, encoding="utf-8").read().splitlines()) >= 10, "실행 기록이 남음")
    shutil.rmtree(t, ignore_errors=True)
    for m in bad: print("실패:", m)
    print("자체검사", "통과" if not bad else "실패"); return 0 if not bad else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "자체검사": sys.exit(자체검사())
    if a and a[0] == "상태":
        print(json.dumps({"곁줄": _jl(ST, "없음"), "표본": _jl(SMP, [])}, ensure_ascii=False)); sys.exit(0)
    print(한번())
