# -*- coding: utf-8 -*-
r"""관제창 — 미술팀 작업 전체를 한 창에서 본다(읽기 전용, 5초마다 새로 그림). 2026-12-01.

  python 관제창.py            ← 계속 갱신
  python 관제창.py 한번       ← 한 번만 찍고 끝(시험용)
  python 관제창.py 자체검사   ← 임시 폴더·가짜 카드 출력으로 새 칸을 시험(대표 컴퓨터·그래픽 카드 없이)

보는 것: 감시(줄 처리기) 살아 있음 · 카드별 지금 하는 일 · 줄별 지금 일(경과·평균) · 다음에 할 일 3건 · 메모리를 누가 쓰나
        · 그래픽 카드·CPU·메모리 · 놀고 있는 자원 · 배달부 · 방금 끝난 일(걸린 시간) · 감시 기록의 최근 오류.
읽기만 하고 아무것도 멈추거나 지우지 않는다. 일은 모두 창 없이 돌고, 이 창 하나만 보인다.

2026-12-01 「지금 하는 일」 칸(대표: 방금 끝난 일만 보여서 그래픽 카드가 지금 무엇을 하는지 모름)
  · 카드별: nvidia-smi 계산 프로그램 목록(--query-compute-apps) + 프로세스 표(그래픽용 G·C+G 포함)로 카드에 올라간 프로그램을 찾고,
    프로세스 명령줄(파워셸 Get-CimInstance Win32_Process)로 한글 이름을 붙이고, 줄 진행 표시(요청\진행중.json·요청\줄\*.json·
    상비요청\곁줄.json·둘째요청\진행중.json)와 부모 프로세스를 따라 일 이름을 잇는다.
  · 컴퓨터 메모리 상위 5개(한글 이름으로 묶음, 못 바꾸는 이름은 파일 이름 그대로 + 「모름」). 프로세스 목록은 15초마다 뒤에서 읽는다(화면은 5초마다).
2026-12-02(대표 지시: 「그래픽 카드관련 다 모른다고 하니까 삭제하고 딱 현재 지금 애니 관련하여 그래픽카드가 무슨작업을 하는중인지 알려주도록」)
  · 「그래픽 메모리(프로그램별, 기가)」 칸을 뺐다 — 윈도 드라이버가 양을 안 주는 프로그램이 많아 「양 모름」·「나머지 N(누가 쓰는지 모름)」 투성이였음.
    카드별 지금 하는 일(줄 진행 표시로 잇는 애니 작업 이름)만 남긴다. 「어느 요청인지 모름」 줄도 화면에서 뺌(우리 작업이 아닌 걸로 보고 숨김).
  · 「멈춘 듯」: ① 돌리는 프로그램(pid)이 이미 꺼졌는데 진행 표시가 남음 ② 진행 표시가 10분 넘게 안 바뀌었고 작업 기록도 10분 넘게 한 글자도 안 늚
    ③ 평균 걸리는 시간의 3배를 넘김(「멈춘 듯?」 — 확인 필요). 진행 표시는 학습 말고는 돌면서 다시 쓰지 않으므로 갱신 시각만으로는 판정하지 않는다.
모든 바깥 명령은 새 창을 만들지 않는 옵션(CREATE_NO_WINDOW)과 시간 한도로 돈다.
"""
import glob, json, os, re, subprocess, sys, threading, time, unicodedata

ART = os.environ.get("JJ_ART", r"D:\art_train")
REQ = os.path.join(ART, "요청"); REC = os.path.join(ART, "기록")
SB = os.path.join(ART, "상비요청"); L2 = os.path.join(ART, "둘째요청")
WIN = os.name == "nt"
NOWIN = 0x08000000 if WIN else 0          # CREATE_NO_WINDOW — 명령창이 떴다 사라지는 일도 없게
폭한도 = 100
멈춤초 = 600                              # 진행 표시·작업 기록이 이만큼 안 바뀌면 「멈춘 듯」
프로세스주기 = 15                         # 프로세스 목록(명령줄·메모리) 다시 읽는 간격(초)
표주기 = 15                               # nvidia-smi 프로세스 표(그래픽용 포함) 다시 읽는 간격(초)
GB = 1024.0


def _paths(art):
    """시험에서 작업 폴더를 바꿔 끼울 때 쓴다."""
    global ART, REQ, REC, SB, L2
    ART = art; REQ = os.path.join(art, "요청"); REC = os.path.join(art, "기록"); SB = os.path.join(art, "상비요청"); L2 = os.path.join(art, "둘째요청")


def jl(p, d=None):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return d


def tail(p, n):
    try:
        with open(p, encoding="utf-8", errors="ignore") as f: return f.read().splitlines()[-n:]
    except Exception: return []


def 막대(v, w=20):
    v = max(0.0, min(100.0, v or 0.0)); k = int(round(v / 100 * w)); return "█" * k + "░" * (w - k)


# ── 글자 폭(한글은 두 칸) ─────────────────────────────────────────
def 폭(s):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in str(s))


def 자름(s, w=폭한도):
    s = str(s)
    if 폭(s) <= w: return s
    out, n = "", 0
    for c in s:
        k = 2 if unicodedata.east_asian_width(c) in "WF" else 1
        if n + k > w - 1: break
        out += c; n += k
    return out + "…"


def 맞춤(s, w):
    s = 자름(s, w); return s + " " * (w - 폭(s))


def 나눠싣기(머리, 조각들, w=폭한도, 이음=" + "):
    """조각들을 한 줄에 넘치지 않게 여러 줄로."""
    L, cur = [], 머리
    들여 = " " * min(폭(머리), 12)
    for i, x in enumerate(조각들):
        add = x if i == 0 else 이음 + x
        if 폭(cur + add) > w and cur.strip():
            L.append(cur); cur = 들여 + "+ " + x if 이음 == " + " else 들여 + x
        else: cur += add
    L.append(cur); return L


def 시간글(s):
    if s is None: return "모름"
    s = int(max(0, s))
    if s < 60: return f"{s}초"
    if s < 3600: return f"{s // 60}분 {s % 60:02d}초"
    return f"{s // 3600}시간 {(s % 3600) // 60}분"


def 기가(mb):
    return "모름" if mb is None else f"{mb / GB:.1f}"


# ── 바깥 명령(창 없음·시간 한도) ──────────────────────────────────
def 명령(args, t=10):
    """창 없이 실행하고 표준 출력 글을 돌려줌. 못 돌리면 None."""
    try:
        r = subprocess.run(args, capture_output=True, stdin=subprocess.DEVNULL, timeout=t, creationflags=NOWIN)
        b = r.stdout or b""
        for enc in ("utf-8", "cp949"):
            try: return b.decode(enc)
            except UnicodeDecodeError: pass
        return b.decode("utf-8", "replace")
    except Exception: return None


def 카드읽기():
    """[{번호, uuid, 이름, 쓴MB, 전체MB, 사용률}] — 못 읽으면 None."""
    t = 명령(["nvidia-smi", "--query-gpu=index,uuid,name,memory.used,memory.total,utilization.gpu", "--format=csv,noheader,nounits"])
    return 카드풀기(t)


def 카드풀기(t):
    if not t or not t.strip(): return None
    out = []
    for ln in t.strip().splitlines():
        c = [x.strip() for x in ln.split(",")]
        if len(c) < 6: continue
        try: out.append({"번호": int(c[0]), "uuid": c[1], "이름": c[2], "쓴MB": _수(c[3]), "전체MB": _수(c[4]), "사용률": _수(c[5])})
        except ValueError: continue
    return out or None


def _수(x):
    x = str(x).replace("MiB", "").strip()
    try: return float(x)
    except ValueError: return None        # 「[N/A]」 등 — 모름


def 계산앱읽기():
    """--query-compute-apps → [{pid, 프로그램, MB(모르면 None), uuid}] · 못 읽으면 None."""
    t = 명령(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory,gpu_uuid", "--format=csv,noheader,nounits"])
    return 계산앱풀기(t)


def 계산앱풀기(t):
    if t is None: return None
    out = []
    for ln in t.strip().splitlines():
        c = [x.strip() for x in ln.split(",")]
        if len(c) < 4 or not c[0].isdigit(): continue
        out.append({"pid": int(c[0]), "프로그램": c[1], "MB": _수(c[2]), "uuid": c[3], "종류": "C"})
    return out


_표RE = re.compile(r"^\|\s+(\d+)\s+\S+\s+\S+\s+(\d+)\s+(C\+G|C|G)\s+(.+?)\s+(\d+MiB|N/A)\s+\|\s*$")


def 표풀기(t):
    """nvidia-smi 기본 화면의 프로세스 표 → [{번호(카드), pid, 종류, 프로그램, MB}] — 블렌더처럼 그래픽(G)으로만 잡히는 것까지."""
    out = []
    for ln in (t or "").splitlines():
        m = _표RE.match(ln)
        if m: out.append({"번호": int(m.group(1)), "pid": int(m.group(2)), "종류": m.group(3), "프로그램": m.group(4).strip(), "MB": _수(m.group(5))})
    return out


_PS = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
       "Get-CimInstance Win32_Process|Select-Object ProcessId,ParentProcessId,Name,CommandLine,WorkingSetSize|ConvertTo-Json -Compress")


def 프로세스읽기():
    """{pid: {부모, 파일, 명령줄, MB}} — 파워셸(창 없음) 한 번으로 전체. 윈도가 아니면 /proc 에서. 못 읽으면 None."""
    if WIN:
        t = 명령(["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS], t=20)
        return 프로세스풀기(t)
    out = {}
    for d in glob.glob("/proc/[0-9]*"):
        try:
            pid = int(os.path.basename(d)); st = open(d + "/stat").read()
            ppid = int(st.rsplit(")", 1)[1].split()[1]); cmd = open(d + "/cmdline", "rb").read().replace(b"\0", b" ").decode("utf-8", "replace").strip()
            rss = 0
            for l in open(d + "/status"):
                if l.startswith("VmRSS:"): rss = int(l.split()[1]) / 1024
            out[pid] = {"부모": ppid, "파일": st.split("(", 1)[1].rsplit(")", 1)[0], "명령줄": cmd, "MB": rss}
        except Exception: continue
    return out or None


def 프로세스풀기(t):
    if not t or not t.strip(): return None
    try: a = json.loads(t)
    except ValueError: return None
    if isinstance(a, dict): a = [a]
    out = {}
    for p in a:
        try: out[int(p.get("ProcessId"))] = {"부모": int(p.get("ParentProcessId") or 0), "파일": str(p.get("Name") or ""),
                                              "명령줄": str(p.get("CommandLine") or ""), "MB": (p.get("WorkingSetSize") or 0) / 1048576.0}
        except (TypeError, ValueError): continue
    return out


# ── 이름 붙이기 ──────────────────────────────────────────────────
# (명령줄에 들어 있는 글자(소문자), 한글 이름, 하는 일 동사) — 위에서부터 먼저 맞는 것
_이름표 = [
    ("second_lane.py", "1050 줄 처리기", "1050 줄"),
    ("painter.py", "그리기 주문", "그림 그리는 중"),
    ("wan_flf.py", "영상 잇기", "영상 잇는 중"),
    ("qwen_edit.py", "큐원 그림 고치기", "큐원 그림 고치는 중"),
    ("train_style.py", "학습", "학습 중"), ("char_lora.py", "인물 학습", "인물 학습 중"), ("char_night.py", "인물 학습(밤)", "인물 학습 중"),
    ("train_network", "학습", "학습 중"), ("sdxl_train", "학습", "학습 중"), ("accelerate", "학습", "학습 중"),
    ("scorer.py", "채점", "채점 중"), ("tagger.py", "꼬리표 채점", "채점 중"),
    ("make_dataset.py", "학습 자료 만들기", "학습 자료 만드는 중"), ("library.py", "묶음 그리기", "묶음 그리는 중"),
    ("loop.py", "회차 돌리기", "회차 도는 중"), ("art_jobs.py", "요청 처리기", "요청 처리기"),
    ("관제창", "관제창", "관제창"), ("gwanje", "관제창", "관제창"), ("자원순찰", "자원 순찰", "순찰"),
    ("standby_feed.py", "상비 일감 공급", "상비 공급"), ("pose_import.py", "자세 모으기", "자세 모으는 중"),
    ("comfy_check.py", "그림 프로그램 점검", "점검 중"), ("art_setup.py", "받기·설치", "받는 중"),
]
# 그림 서버는 맨 끝에서: 우리 작업도 모두 그림 프로그램의 파이썬(…\ComfyUI_windows_portable\python_embeded\python.exe)으로 돌아
# 경로에 「comfyui」가 들어 있으므로, 위 작업 이름이 하나도 안 맞고 서버 본체(main.py)가 있을 때만 그림 서버로 본다.
_서버RE = re.compile(r"comfyui[\\/]main\.py|\smain\.py\b.*(--listen|--port|--windows-standalone-build)|comfyui.*\smain\.py", re.I)
_파일표 = {
    "blender.exe": ("블렌더", "블렌더 계산 중"), "blender": ("블렌더", "블렌더 계산 중"),
    "dwm.exe": ("화면 그리기(윈도)", None), "explorer.exe": ("탐색기(윈도)", None), "chrome.exe": ("크롬", None),
    "msedge.exe": ("엣지", None), "msedgewebview2.exe": ("엣지 내장 화면", None), "claude.exe": ("클로드", None),
    "memory compression": ("메모리 압축(윈도)", None), "msmpeng.exe": ("백신(윈도)", None), "svchost.exe": ("윈도 서비스", None),
    "searchhost.exe": ("윈도 검색", None), "textinputhost.exe": ("글자 입력(윈도)", None), "nvcontainer.exe": ("엔비디아 도우미", None),
    "league of legends.exe": ("게임", "게임 중"), "leagueclient.exe": ("게임", "게임 중"), "leagueclientux.exe": ("게임", "게임 중"),
    "leagueclientuxrender.exe": ("게임", "게임 중"), "riotclientservices.exe": ("게임", "게임 중"),
}
_곁가지 = {"화면 그리기(윈도)", "탐색기(윈도)", "크롬", "엣지", "엣지 내장 화면", "클로드", "글자 입력(윈도)", "윈도 검색", "엔비디아 도우미"}


def 이름붙이기(파일, 명령줄=""):
    """→ (한글 이름, 동사 또는 None, 알았나). 못 바꾸면 파일 이름 그대로 · 알았나=False."""
    c = (명령줄 or "").lower(); f = os.path.basename((파일 or "").replace("\\", "/")).lower()
    for k, n, v in _이름표:
        if k in c: return n, v, True
    if _서버RE.search(명령줄 or ""): return "그림 서버", "그림 서버", True
    m = re.search(r"[\\/]도구[\\/]([0-9A-Za-z가-힣_\-]+)\.py", 명령줄 or "")
    if m: return "도구 " + m.group(1), "실행 중: 도구 " + m.group(1), True
    if f in _파일표: n, v = _파일표[f]; return n, v, True
    if f.startswith("blender"): return "블렌더", "블렌더 계산 중", True
    if f in ("python.exe", "pythonw.exe", "python", "python3"): return "파이썬 작업", "파이썬 작업", True
    return (os.path.basename((파일 or "").replace("\\", "/")) or "알 수 없음"), None, False


# ── 줄 진행 표시 ─────────────────────────────────────────────────
그림서버일 = {"그리기", "첫시험", "회차", "묶음", "묶음다시", "묶음주문", "큐원", "영상", "인물비교밤", "그림프로그램점검", "상비 그리기"}
_동사 = {"그리기": "그림 그리는 중", "첫시험": "그림 그리는 중", "회차": "회차 도는 중", "묶음": "묶음 그리는 중", "묶음다시": "묶음 그리는 중",
        "묶음주문": "묶음 주문 중", "상비 그리기": "그림 그리는 중(곁줄)", "학습": "학습 중", "인물학습": "인물 학습 중", "인물학습밤": "인물 학습 중",
        "인물비교밤": "인물 비교 그리는 중", "큐원": "큐원 그림 고치는 중", "영상": "영상 잇는 중", "채점": "채점 중", "학습자료": "학습 자료 만드는 중",
        "깊이": "깊이 재는 중", "확대": "확대 중", "얼굴": "얼굴 찾는 중"}


def 종류키(j):
    j = j or {}
    w = str(j.get("작업") or "모름")
    return ("실행:" + str(j.get("파일"))) if w == "실행" and j.get("파일") else w


def _초(글):
    try: return time.mktime(time.strptime(str(글)[:19], "%Y-%m-%d %H:%M:%S"))
    except Exception: return None


def _살아있나(pid):
    try: pid = int(pid)
    except Exception: return None
    if pid <= 0: return None                 # 아직 pid 를 안 적음 — 모름
    if WIN:
        try:
            import ctypes
            k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, pid)
            if not h: return False
            c = ctypes.c_ulong(); ok = k.GetExitCodeProcess(h, ctypes.byref(c)); k.CloseHandle(h)
            return bool(ok) and c.value == 259
        except Exception: return None
    try: os.kill(pid, 0); return True
    except ProcessLookupError: return False
    except Exception: return None


def 줄표시들():
    """[{줄, 이름, 종류, 요청, pid, 시작초, 표시파일, 기록파일}] — 지금 진행 표시가 있는 줄만."""
    out = []
    for 줄, p in (("그림", os.path.join(REQ, "진행중.json")), ("계산", os.path.join(REQ, "줄", "계산.json")), ("가벼운", os.path.join(REQ, "줄", "가벼운.json"))):
        r = jl(p) if os.path.exists(p) else None
        if r is None and not os.path.exists(p): continue
        r = r if isinstance(r, dict) else {}
        out.append({"줄": 줄, "이름": str(r.get("이름") or "이름 모름"), "종류": 종류키(r.get("요청")), "요청": r.get("요청") or {}, "pid": r.get("pid"),
                    "시작초": r.get("시작초") or _초(r.get("시작")), "표시파일": p, "기록파일": os.path.join(REQ, "기록", str(r.get("이름")) + ".txt")})
    p = os.path.join(L2, "진행중.json")
    if os.path.exists(p):
        r = jl(p, {}) or {}
        out.append({"줄": "1050", "이름": str(r.get("이름") or "이름 모름"), "종류": 종류키(r.get("요청")), "요청": r.get("요청") or {}, "pid": r.get("pid"),
                    "시작초": r.get("시작초") or _초(r.get("시작")), "표시파일": p, "기록파일": os.path.join(L2, "기록", str(r.get("이름")) + ".txt"),
                    "장치": r.get("장치")})
    p = os.path.join(SB, "곁줄.json")
    if os.path.exists(p):
        r = jl(p, {}) or {}
        try: t0 = os.path.getmtime(p)          # 곁줄은 시작을 「시:분:초」로만 적음 → 표시 파일을 쓴 시각이 시작
        except OSError: t0 = None
        out.append({"줄": "곁줄", "이름": str(r.get("이름") or "이름 모름"), "종류": "상비 그리기", "요청": {"작업": "그리기"}, "pid": r.get("pid"),
                    "시작초": t0, "표시파일": p, "기록파일": os.path.join(SB, "곁줄_" + str(r.get("이름")) + ".log")})
    return out


_크기기억 = {}   # 기록 파일 → (크기, 그 크기를 처음 본 때) — 계속 갱신 모드에서만 쌓임


def 멈춤판정(x, 지금, 평균=None):
    """→ 「」(정상) 또는 「멈춘 듯: …」 / 「멈춘 듯?: …」."""
    살 = _살아있나(x.get("pid"))
    if 살 is False: return "멈춘 듯: 돌리는 프로그램이 이미 꺼짐(진행 표시만 남음)"
    try: 표시나이 = 지금 - os.path.getmtime(x["표시파일"])
    except OSError: 표시나이 = None
    lp = x.get("기록파일"); 기록멈춤 = None
    try:
        n = os.path.getsize(lp); 앞 = _크기기억.get(lp)
        if not 앞 or 앞[0] != n: _크기기억[lp] = (n, 지금)
        else: 기록멈춤 = 지금 - 앞[1]
    except OSError: pass
    if 표시나이 is not None and 표시나이 > 멈춤초 and 기록멈춤 is not None and 기록멈춤 > 멈춤초:
        return f"멈춘 듯: 진행 표시 {시간글(표시나이)} 전 그대로 · 작업 기록 {시간글(기록멈춤)}째 안 늚"
    경과 = (지금 - x["시작초"]) if x.get("시작초") else None
    if 평균 and 경과 and 경과 > 3 * 평균 and 경과 > 멈춤초: return f"멈춘 듯?: 평균의 {경과 / 평균:.0f}배째(확인 필요)"
    return ""


# ── 평균 걸리는 시간 ─────────────────────────────────────────────
def 끝난기록(n=400):
    """[{줄, 이름, 종류, 걸린초, 끝난때}] — 요청\기록\끝난작업.jsonl + 둘째요청\끝난작업.jsonl + 상비요청\곁줄기록.txt."""
    out = []
    for x in tail(os.path.join(REQ, "기록", "끝난작업.jsonl"), n):
        try: j = json.loads(x)
        except ValueError: continue
        if not isinstance(j, dict): continue
        끝 = j.get("끝난때") or next((v for k, v in j.items() if str(k).startswith("끝")), None)
        a, b = _초(j.get("시작")), _초(끝)
        out.append({"줄": j.get("줄") or "그림", "이름": str(j.get("이름")), "종류": 종류키(j.get("요청")), "끝난때": str(끝 or ""),
                    "걸린초": (b - a) if (a and b and b >= a) else None, "정상": not j.get("정리")})
    for x in tail(os.path.join(L2, "끝난작업.jsonl"), n):
        try: j = json.loads(x)
        except ValueError: continue
        if not isinstance(j, dict): continue
        out.append({"줄": "1050", "이름": str(j.get("이름")), "종류": 종류키(j.get("요청")), "끝난때": str(j.get("끝난때") or ""),
                    "걸린초": j.get("걸린초"), "정상": j.get("판정") == "성공"})
    for x in tail(os.path.join(SB, "곁줄기록.txt"), n):
        m = re.match(r"^(\d{4}-\d\d-\d\d) \S+ 끝 (\S+) \((\d\d:\d\d:\d\d) → (\d\d:\d\d:\d\d)\)", x)
        if not m: continue
        a = _초(m.group(1) + " " + m.group(3)); b = _초(m.group(1) + " " + m.group(4))
        if a and b and b < a: a -= 86400            # 자정 넘김
        out.append({"줄": "곁줄", "이름": m.group(2), "종류": "상비 그리기", "끝난때": m.group(1) + " " + m.group(4), "걸린초": (b - a) if a and b else None, "정상": True})
    for r in (jl(os.path.join(REC, "새공정_상태.json"), {}) or {}).get("끝") or []:
        out.append({"줄": "새공정", "이름": str(r.get("이름")), "종류": "새 공정", "끝난때": str(r.get("때") or ""), "걸린초": r.get("초"), "정상": bool(r.get("정상", True))})
    return out


def 평균표(기록):
    """(줄, 종류) → (평균초, 건수) — 정상으로 끝난 것 최근 20건."""
    모 = {}
    for r in 기록:
        if r["걸린초"] is None or not r["정상"]: continue
        모.setdefault((r["줄"], r["종류"]), []).append(r["걸린초"])
    return {k: (sum(v[-20:]) / len(v[-20:]), len(v[-20:])) for k, v in 모.items()}


# ── 다음에 할 일 ─────────────────────────────────────────────────
def _줄이름(j):
    try:
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import lanes as LN
        return LN.lane_of(j)[0]
    except Exception: return "줄 모름"


def 다음일(n=3):
    """요청 폴더 대기열(art_jobs 와 같은 차례: 「먼저」 → 수정 시각) 앞쪽, 모자라면 상비요청 앞쪽(이름 차례 — standby_feed 와 같음)."""
    def 차례(p):
        j = jl(p, {}) or {}
        try: t = os.path.getmtime(p)
        except OSError: t = 0
        return (0 if isinstance(j, dict) and j.get("먼저") else 1, t)
    out = []
    for p in sorted((p for p in glob.glob(os.path.join(REQ, "*.json")) if os.path.basename(p) not in ("진행중.json", "감시중.json")), key=차례):
        j = jl(p, {}) or {}; j = j if isinstance(j, dict) else {}
        out.append(("요청", os.path.basename(p)[:-5], 종류키(j), _줄이름(j), bool(j.get("먼저"))))
    try: sb = sorted(f for f in os.listdir(SB) if f.endswith(".json") and f not in ("상태.json", "곁줄.json"))
    except OSError: sb = []
    요청수 = len(out)
    for f in sb[: max(0, n - len(out))]:
        j = jl(os.path.join(SB, f), {}) or {}; j = j if isinstance(j, dict) else {}
        out.append(("상비", f[:-5], 종류키(j), "그림", False))
    return out[:n], 요청수, len(sb)


# ── 카드에 올라간 프로그램 → 지금 하는 일 ────────────────────────
_캐시 = {"프로세스": (0.0, None), "표": (0.0, None)}
_잠금 = threading.Lock()


def 프로세스(지금=None, 기다림=True):
    """15초 묵은 목록이면 새로 읽음(계속 갱신 모드에서는 뒤 일꾼이 읽어 둠)."""
    지금 = 지금 or time.time()
    with _잠금: t, v = _캐시["프로세스"]
    if (v is None or 지금 - t > 프로세스주기) and 기다림:
        v = 프로세스읽기()
        with _잠금: _캐시["프로세스"] = (time.time(), v)
    return v


def 프로세스표(지금=None):
    지금 = 지금 or time.time()
    t, v = _캐시["표"]
    if v is None or 지금 - t > 표주기:
        v = 표풀기(명령(["nvidia-smi"]) or ""); _캐시["표"] = (지금, v)
    return v


def _조상(pid, ps, 깊이=8):
    out = []
    while ps and pid in ps and 깊이 > 0:
        pid = ps[pid]["부모"]; out.append(pid); 깊이 -= 1
    return out


def 카드별일(카드, 계산앱, 표, ps, 줄들, 지금):
    """카드 번호 → {"일": [글], "메모리": [(이름, MB 또는 None)], "곁가지": [이름]}."""
    결과 = {c["번호"]: {"일": [], "메모리": [], "곁가지": []} for c in 카드}
    uuid번호 = {c["uuid"]: c["번호"] for c in 카드}
    앱 = {}
    for a in 계산앱 or []:
        k = (uuid번호.get(a["uuid"]), a["pid"])
        if k[0] is not None: 앱[k] = dict(a, 번호=k[0])
    for a in 표 or []:                       # 표에만 있는 것(그래픽 G·C+G) 보탬. 양은 계산 목록이 더 정확하면 그쪽
        k = (a["번호"], a["pid"])
        if k not in 앱: 앱[k] = dict(a)
        elif 앱[k].get("MB") is None and a.get("MB") is not None: 앱[k]["MB"] = a["MB"]
    줄pid = {}
    for x in 줄들:
        try: 줄pid[int(x.get("pid") or 0)] = x
        except (TypeError, ValueError): pass
    for (번호, pid), a in sorted(앱.items()):
        if 번호 not in 결과: continue
        p = (ps or {}).get(pid)
        if p: 이름, 동사, 알았나 = 이름붙이기(p["파일"], p["명령줄"])
        else:
            이름, 동사, 알았나 = 이름붙이기(a.get("프로그램"), "")
            if not 알았나: 이름 = f"{이름}·{pid}번(명령줄 못 읽음)"
        결과[번호]["메모리"].append((이름 if 알았나 else 이름 + "(모름)", a.get("MB")))
        if 이름 in _곁가지: 결과[번호]["곁가지"].append(이름); continue
        # 일 이름 잇기: ① 이 프로세스나 조상이 줄의 pid ② 그림 서버면 서버를 쓰는 줄 일 ③ 그리기 주문 명령줄의 회차
        잇 = [줄pid[q] for q in [pid] + _조상(pid, ps) if q in 줄pid]
        if 이름 == "그림 서버":
            쓰는 = [x for x in 줄들 if x["종류"] in 그림서버일 or str(x.get("요청", {}).get("작업")) in 그림서버일]
            주문 = [q for q in (ps or {}).values() if "painter.py" in q["명령줄"].lower()]
            for x in 쓰는:
                경 = 시간글(지금 - x["시작초"]) + "째" if x.get("시작초") else "경과 모름"
                결과[번호]["일"].append(f"{_동사.get(x['종류'], x['종류'] + ' 중')}: {x['이름']} · {경}")
            if not 쓰는 and 주문:
                for q in 주문[:2]:
                    a2 = re.findall(r"painter\.py\S*\s+(\S+)(?:\s+(\S+))?", q["명령줄"], re.I)
                    글 = " ".join(v for v in (a2[0] if a2 else ()) if v) or "회차 모름"
                    결과[번호]["일"].append(f"그림 그리는 중: {글}(요청 기록 없이 띄운 것 · 경과 모름)")
            if not 쓰는 and not 주문: 결과[번호]["일"].append("그림 서버만 떠 있음 — 맡은 그리기 없음")
            continue
        if 잇:
            x = 잇[0]; 경 = 시간글(지금 - x["시작초"]) + "째" if x.get("시작초") else "경과 모름"
            결과[번호]["일"].append(f"{동사 or _동사.get(x['종류'], x['종류'] + ' 중')}: {x['이름']} · {경}")
        else:
            결과[번호]["일"].append(f"{동사 or 이름}: 어느 요청인지 모름(줄 진행 표시에 없음)")
    return 결과


def 카드칸(지금):
    """카드별로 「지금 애니 작업 중 무엇을 하는지」만 보여준다(2026-12-02, 대표 지시: 프로그램별 메모리 추측·「모름」 나열은 삭제 — 우리 줄 진행 표시만으로 답한다).
    프로세스별 메모리 쪼개기(그래픽 메모리(프로그램별, 기가))는 윈도 드라이버가 양을 안 주는 프로그램이 많아 「모름」투성이였으므로 뺀다."""
    L = []
    카드 = 카드읽기()
    if not 카드:
        return ["카드별 지금 하는 일", "  그래픽 카드를 읽지 못함(nvidia-smi 대답 없음)"], []
    계산앱 = 계산앱읽기(); 표 = 프로세스표(지금); ps = 프로세스(지금, 기다림=False) or 프로세스(지금)
    줄들 = 줄표시들()
    일 = 카드별일(카드, 계산앱, 표, ps, 줄들, 지금)
    L.append("카드별 지금 하는 일")
    for c in 카드:
        표시 = f"  카드 {c['번호']} {('3060' if '3060' in c['이름'] else '1050' if '1050' in c['이름'] else c['이름'][-8:]):<5}"
        g = 일.get(c["번호"], {}); 글 = [x for x in (g.get("일") or []) if "어느 요청인지 모름" not in x]
        if 글:
            L.append(표시 + " " + 글[0])
            for x in 글[1:]: L.append(" " * 13 + x)
        else:
            L.append(표시 + " 애니 일 없음(놀거나 다른 프로그램)")
    return L, []


# ── 컴퓨터 메모리 상위 5 ─────────────────────────────────────────
def 전체메모리():
    """(쓴MB, 전체MB) — 못 재면 (None, None)."""
    try:
        if WIN:
            import ctypes
            class M(ctypes.Structure):
                _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tot", ctypes.c_ulonglong), ("avail", ctypes.c_ulonglong),
                            ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("x", ctypes.c_ulonglong)]
            m = M(); m.l = ctypes.sizeof(M)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)): return (m.tot - m.avail) / 1048576.0, m.tot / 1048576.0
            return None, None
        d = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo")}
        return (d["MemTotal"] - d["MemAvailable"]) / 1024.0, d["MemTotal"] / 1024.0
    except Exception: return None, None


def 메모리상위(ps, n=5):
    """한글 이름으로 묶어 많이 쓰는 차례 [(이름, MB)]. 못 바꾼 이름은 「파일이름(모름)」."""
    모 = {}
    for p in (ps or {}).values():
        이름, _, 알았나 = 이름붙이기(p["파일"], p["명령줄"])
        if not 알았나: 이름 += "(모름)"
        모[이름] = 모.get(이름, 0.0) + (p.get("MB") or 0.0)
    return sorted(모.items(), key=lambda t: -t[1])[:n]


def 메모리칸(지금):
    프로세스(지금)
    with _잠금: t, ps = _캐시["프로세스"]
    쓴, 전 = 전체메모리()
    머리 = f"컴퓨터 메모리 {기가(쓴)}/{기가(전)}기가 쓰는 중 · 많이 쓰는 차례(프로그램 목록 {int(지금 - t) if ps else '-'}초 전, 15초마다)"
    if not ps: return [머리, "  프로그램별 양 모름(프로세스 목록을 못 읽음)"]
    return [머리] + 나눠싣기("  ", [f"{이름} {기가(mb)}" for 이름, mb in 메모리상위(ps)], 이음=" · ")


# ── 줄별 지금 일 · 다음 일 · 끝난 일 ─────────────────────────────
def 줄칸(지금, 기록):
    평 = 평균표(기록); 줄들 = {x["줄"]: x for x in 줄표시들()}
    L = ["줄별 지금 일   (줄 · 이름 · 종류 · 시작 · 경과 · 평균)"]
    for 줄 in ("그림", "계산", "가벼운", "1050", "곁줄"):
        x = 줄들.get(줄)
        if not x: L.append(f"  {맞춤(줄, 6)} 비어 있음"); continue
        a = 평.get((줄, x["종류"]))
        if not a and 줄 == "곁줄": a = 평.get(("그림", "그리기"))
        시작 = time.strftime("%H:%M:%S", time.localtime(x["시작초"])) if x.get("시작초") else "시작 모름"
        경 = 시간글(지금 - x["시작초"]) + "째" if x.get("시작초") else "경과 모름"
        평글 = f"평균 {시간글(a[0])}({a[1]}건)" if a else "평균 모름(기록 없음)"
        L.append(f"  {맞춤(줄, 6)} {맞춤(x['이름'], 30)} {맞춤(x['종류'], 14)} {시작}  {맞춤(경, 14)} {평글}")
        멈 = 멈춤판정(x, 지금, a[0] if a else None)
        if 멈: L.append("         !! " + 멈)
    return L


def 다음칸():
    nx, 요청수, 상비수 = 다음일(3)
    L = [f"다음에 할 일   (요청 대기 {요청수}건 · 상비 {상비수}건)"]
    if not nx: L.append("  기다리는 요청 없음 · 상비 일감도 없음")
    for i, (곳, 이름, 종류, 줄, 먼저) in enumerate(nx, 1):
        L.append(f"  {i}. {맞춤(이름, 34)} {맞춤(종류, 14)} {줄 if 줄 == '줄 모름' else 줄 + ' 줄'} · {'상비요청 앞쪽' if 곳 == '상비' else '요청 대기열'}{' · 먼저' if 먼저 else ''}")
    try: n2 = len([f for f in os.listdir(L2) if f.endswith(".json") and f not in ("진행중.json", "상태.json")])
    except OSError: n2 = None
    L.append(f"  1050 줄 대기 {n2}건" if n2 is not None else "  1050 줄 대기 모름(둘째요청 폴더 없음)")
    return L


def 끝칸(기록, n=5):
    L = ["방금 끝난 일   (끝난 때 · 줄 · 이름 · 걸린 시간)"]
    for r in [r for r in sorted(기록, key=lambda r: r["끝난때"]) if (_초(r["끝난때"]) or 0) > time.time() - 86400][-n:]:
        L.append(f"  {r['끝난때'][-8:]}  {맞춤(r['줄'], 6)} {맞춤(r['이름'], 40)} {시간글(r['걸린초']) if r['걸린초'] is not None else '걸린 시간 모름'}"
                 + ("" if r["정상"] else " · 정상 끝 아님"))
    if len(L) == 1: L.append("  최근 24시간 기록 없음")
    return L


def 새공정칸(지금):
    """12-10 개편 공정(애니마 기준판 → 큐원 장면 그림 → 완 영상)은 요청 줄 밖에서 돈다 — 새공정.py 가 남기는 상태 파일을 읽어 보여 준다."""
    L = ["새 공정 (12-10 개편: 애니마 기준판 → 큐원 장면 그림 → 완 영상)"]
    s = jl(os.path.join(REC, "새공정_상태.json"), {}) or {}
    일 = [x for x in (s.get("도는일") or []) if _살아있나(x.get("pid"))]
    for x in 일: L.append(f"  ▶ {맞춤(str(x.get('이름')), 44)} {시간글(지금 - (x.get('시작') or 지금))}째")
    if not 일: L.append("  지금 도는 일 없음")
    대 = s.get("다음") or []
    if 대: L.append("  다음: " + " → ".join(str(v) for v in 대[:4]))
    for r in (s.get("끝") or [])[-3:]:
        L.append(f"  끝 {str(r.get('때'))[-8:]}  {맞춤(str(r.get('이름')), 40)} {시간글(r.get('초') or 0)}" + ("" if r.get("정상", True) else " · 실패"))
    return L


def 화면():
    L = []; 지금 = time.time(); L.append("미술팀 관제창   " + time.strftime("%Y-%m-%d %H:%M:%S") + "   (5초마다 갱신 · 닫아도 일은 계속 돎)"); L.append("=" * 98)
    w = jl(os.path.join(REQ, "감시중.json"), {}) or {}; 나이 = 지금 - os.path.getmtime(os.path.join(REQ, "감시중.json")) if os.path.exists(os.path.join(REQ, "감시중.json")) else None
    상태 = "없음" if 나이 is None else ("정상" if 나이 < 120 else "멈춤 의심")
    L.append(f"감시(줄 처리기): {상태}" + (f" · 마지막 갱신 {int(나이)}초 전" if 나이 is not None else ""))
    L.append("")
    try: L += 새공정칸(지금)
    except Exception as e: L.append(f"새 공정: 읽다가 오류 {type(e).__name__}")
    L.append("")
    try: 카, 그메 = 카드칸(지금)
    except Exception as e: 카, 그메 = ["카드별 지금 하는 일", f"  읽다가 오류 {type(e).__name__} — 모름"], []
    L += 카; L.append("")
    기록 = 끝난기록()
    L += 줄칸(지금, 기록); L.append("")
    L += 다음칸(); L.append("")
    L += 그메
    try: L += 메모리칸(지금)
    except Exception as e: L.append(f"컴퓨터 메모리: 읽다가 오류 {type(e).__name__} — 모름")
    L.append("")
    놀 = jl(os.path.join(REC, "놀고있음.json"), {}) or {}; n = 놀.get("지금") or {}
    L.append("자원 (5분마다 잼, 마지막 " + str(놀.get("갱신", "-")) + ")")
    for g in n.get("그래픽", []): L.append(f"  그래픽 {g['번호']} {g['이름'][-8:]:<9} {막대(g['평균'])} {g['평균']:5.1f}%  메모리 {g['메모리%']}%")
    L.append(f"  CPU        {막대(n.get('CPU평균'))} {n.get('CPU평균', 0):5.1f}%"); L.append(f"  메모리     {막대(n.get('메모리%'))} {n.get('메모리%') or 0:5.1f}%")
    보 = 놀.get("보고") or []; L.append("  ▶ 놀고 있음(두 번 이어짐): " + ", ".join(보) if 보 else "  놀고 있는 자원 없음")
    새돎 = any(_살아있나(x.get("pid")) for x in ((jl(os.path.join(REC, "새공정_상태.json"), {}) or {}).get("도는일") or []))
    for x in n.get("남는자리") or []:
        if 새돎 and "3060" in x: continue   # 새 공정이 3060을 쓰는 중 — 옛 요청 줄 기준 「일감 없음」은 틀린 안내
        L.append("  + 더 얹을 수 있음: " + x[:62])
    for x in n.get("줄막힘") or []: L.append("  !! 줄 막힘: " + x[:64])
    b = jl(os.path.join(REC, "배포어긋남.json"), {}) or {}
    if b:
        남 = len(b.get('없음') or []) + len(b.get('다름') or []); 보 = len(b.get('보류') or [])
        L.append(""); L.append(f"배달부(저장소 → 이 컴퓨터): 전체 {b.get('전체')} · 남은 어긋남 {남} · 세트일괄 끝나길 기다리는 것 {보} · 이 컴퓨터가 먼저 고쳐진 것 {len(b.get('충돌') or [])} · 마지막 {str(b.get('잰때', '-'))[-8:]}" + ("  일치" if not 남 else ""))
        for x in (b.get('배달') or [])[-3:]: L.append("  방금 배달: " + os.path.basename(x))
        for x in (b.get('실패') or [])[-2:]: L.append("  !! 배달 실패: " + str(x)[:60])
    L.append("")
    L += 끝칸(기록)
    오 = [x for x in tail(os.path.join(REQ, "기록", "감시_기록.txt"), 3) if (_초(x) or 0) > 지금 - 86400]
    L.append(""); L.append("감시 기록(최근)" + (" — 오류 반복이면 줄이 막힌 것" if any("실패" in x or "Error" in x for x in 오) else ""))
    for x in 오: L.append("  " + x[:74])
    return "\n".join(자름(x) for x in L)


def _뒤일꾼():
    """프로세스 목록(파워셸 1~3초)을 화면 그리기와 따로 15초마다 읽어 둠 — 5초 갱신이 밀리지 않게."""
    while True:
        try:
            v = 프로세스읽기()
            with _잠금: _캐시["프로세스"] = (time.time(), v)
        except Exception: pass
        time.sleep(프로세스주기)


# ── 자체검사 ─────────────────────────────────────────────────────
def 자체검사():
    import tempfile, shutil
    global 명령, 프로세스읽기, _살아있나, 전체메모리
    원 = (명령, 프로세스읽기, _살아있나, 전체메모리, ART)
    d = tempfile.mkdtemp(); _paths(d); 실패 = []
    def must(c, m):
        print(("  통과 " if c else "  실패 ") + m)
        if not c: 실패.append(m)
    try:
        for p in (REQ, os.path.join(REQ, "줄"), os.path.join(REQ, "기록"), os.path.join(REQ, "끝"), SB, L2, os.path.join(L2, "기록"), REC): os.makedirs(p, exist_ok=True)
        지금 = time.time(); 시 = lambda s: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(지금 - s))
        wj = lambda p, j: json.dump(j, open(p, "w", encoding="utf-8"), ensure_ascii=False)
        # 카드: 0=3060 1=1050. 계산 목록은 윈도처럼 양이 N/A 인 것과 숫자인 것 섞음
        smi_q = "0, GPU-aaa, NVIDIA GeForce RTX 3060, 11571, 12288, 97\n1, GPU-bbb, NVIDIA GeForce GTX 1050, 800, 2048, 40\n"
        smi_c = "100, C:\\comfy\\python_embeded\\python.exe, 10035, GPU-aaa\n300, C:\\comfy\\python_embeded\\python.exe, [N/A], GPU-bbb\n"
        smi_t = ("| Processes:                                                                              |\n"
                 "|    0   N/A  N/A       200    C+G   ...ender Foundation\\blender.exe      1229MiB |\n"
                 "|    0   N/A  N/A       400    C+G   C:\\Windows\\dwm.exe                     N/A |\n"
                 "|    0   N/A  N/A       100      C   ...ui\\python_embeded\\python.exe        N/A |\n")
        E = "C:\\comfy\\ComfyUI_windows_portable\\python_embeded\\python.exe"
        ps = {100: {"부모": 1, "파일": "python.exe", "명령줄": E + " -s ComfyUI\\main.py --windows-standalone-build", "MB": 9300},
              110: {"부모": 1, "파일": "python.exe", "명령줄": E + " -u D:\\croll\\코드\\painter.py 상비_P1_01_표정_sae 완성", "MB": 300},
              200: {"부모": 210, "파일": "blender.exe", "명령줄": "blender.exe -b -P x.py", "MB": 4100},
              210: {"부모": 1, "파일": "python.exe", "명령줄": E + " -u D:\\croll\\코드\\도구\\세트찍기.py", "MB": 60},
              300: {"부모": 310, "파일": "python.exe", "명령줄": E + " -u D:\\croll\\코드\\tagger.py 설정_sae", "MB": 1500},
              310: {"부모": 1, "파일": "pythonw.exe", "명령줄": "pythonw.exe second_lane.py 돌기 채점_sae", "MB": 40},
              400: {"부모": 1, "파일": "dwm.exe", "명령줄": "", "MB": 120},
              500: {"부모": 1, "파일": "zzunknown.exe", "명령줄": "", "MB": 2600},
              501: {"부모": 1, "파일": "League of Legends.exe", "명령줄": "", "MB": 2000}}
        불린 = []
        def 가짜(args, t=10):
            불린.append(args)
            if args[0] != "nvidia-smi": return None
            if len(args) == 1: return smi_t
            return smi_q if args[1].startswith("--query-gpu") else smi_c
        명령 = 가짜; 프로세스읽기 = lambda: ps; 전체메모리 = lambda: (30000.0, 40960.0)
        _살아있나 = lambda pid: {111: True, 210: True, 310: True}.get(int(pid or 0), False) if pid else None
        _캐시["프로세스"] = (0.0, None); _캐시["표"] = (0.0, None)
        # 줄 진행 표시: 그림 줄(그리기, 3분 12초째) · 계산 줄(세트찍기) · 1050(채점) — 가벼운 줄은 pid 가 죽은 낡은 표시
        wj(os.path.join(REQ, "진행중.json"), {"이름": "상비_P1_01_표정_sae", "요청": {"작업": "그리기", "회차": "P1_01"}, "pid": 111, "시작": 시(192), "시작초": 지금 - 192, "줄": "그림"})
        wj(os.path.join(REQ, "줄", "계산.json"), {"이름": "세트_거실", "요청": {"작업": "실행", "파일": "세트찍기"}, "pid": 210, "시작": 시(60), "시작초": 지금 - 60})
        wj(os.path.join(REQ, "줄", "가벼운.json"), {"이름": "가구받기", "요청": {"작업": "실행", "파일": "가구자산받기"}, "pid": 999, "시작": 시(4000), "시작초": 지금 - 4000})
        wj(os.path.join(L2, "진행중.json"), {"이름": "채점_sae", "요청": {"작업": "채점"}, "pid": 310, "시작": 시(30), "시작초": 지금 - 30, "장치": "1050"})
        with open(os.path.join(REQ, "기록", "끝난작업.jsonl"), "w", encoding="utf-8") as f:
            for i, s in enumerate((200, 300, 250)):
                f.write(json.dumps({"이름": f"판{i}", "요청": {"작업": "그리기"}, "시작": 시(5000 + s), "끝난때": 시(5000), "줄": "그림"}, ensure_ascii=False) + "\n")
            f.write(json.dumps({"이름": "끊긴일", "요청": {"작업": "그리기"}, "시작": 시(9000), "끝난때": 시(100), "줄": "그림", "정리": "끼어들기 요청으로 끝냄"}, ensure_ascii=False) + "\n")
            f.write("부서진 줄\n")
        open(os.path.join(L2, "끝난작업.jsonl"), "w", encoding="utf-8").write(json.dumps({"이름": "채점_a", "요청": {"작업": "채점"}, "걸린초": 40, "판정": "성공", "끝난때": 시(50)}, ensure_ascii=False) + "\n")
        for k, (n, 먼저) in enumerate((("나중요청", False), ("급한요청", True))):
            p = os.path.join(REQ, n + ".json"); wj(p, {"작업": "그리기", "회차": "x", "먼저": 먼저}); os.utime(p, (지금 - 100 + k, 지금 - 100 + k))
        wj(os.path.join(REQ, "감시중.json"), {"pid": 1})
        for n in ("가_상비", "나_상비", "다_상비"): wj(os.path.join(SB, n + ".json"), {"작업": "그리기", "회차": n})
        wj(os.path.join(SB, "상태.json"), {})

        화 = 화면(); 줄들 = 화.split("\n")
        must(all(폭(x) <= 폭한도 for x in 줄들), f"모든 줄이 {폭한도}칸 안(가장 넓은 줄 {max(폭(x) for x in 줄들)}칸)")
        카0 = next((x for x in 줄들 if x.startswith("  카드 0 3060")), "")
        must("그림 그리는 중: 상비_P1_01_표정_sae · 3분 1" in 카0, "카드 0: 그림 서버 → 그림 줄 일 이름·경과 연결 — " + 카0.strip())
        must(any("블렌더 계산 중: 세트_거실 · 1분" in x for x in 줄들), "블렌더 → 부모(세트찍기)의 계산 줄 일로 연결")
        카1 = next((x for x in 줄들 if x.startswith("  카드 1 1050")), "")
        must("채점 중: 채점_sae" in 카1, "카드 1: 꼬리표 채점 → 1050 줄 일 연결 — " + 카1.strip())
        must(not any("그래픽 메모리(프로그램별" in x for x in 줄들), "2026-12-02: 프로그램별 메모리·「양 모름」 나열은 뺌(대표 지시) — 카드별 지금 하는 일만 남김"
             )
        그 = next((x for x in 줄들 if x.startswith("  그림 ")), "")
        must("평균 4분 10초(3건)" in 그 and "그리기" in 그, "그림 줄: 종류·평균(정상 끝 3건, 끊긴 일 뺌) — " + 그.strip())
        i가 = next(i for i, x in enumerate(줄들) if x.startswith("  가벼운"))
        must("멈춘 듯: 돌리는 프로그램이 이미 꺼짐" in 줄들[i가 + 1], "pid 가 죽은 낡은 진행 표시 → 「멈춘 듯」")
        must(any(x.startswith("  곁줄") and "비어 있음" in x for x in 줄들), "빈 줄은 「비어 있음」")
        i다 = next(i for i, x in enumerate(줄들) if x.startswith("다음에 할 일"))
        must("급한요청" in 줄들[i다 + 1] and "나중요청" in 줄들[i다 + 2] and "가_상비" in 줄들[i다 + 3] and "상비요청 앞쪽" in 줄들[i다 + 3],
             "다음 할 일 3건: 「먼저」 → 수정 시각 → 상비 앞쪽(상태.json 뺌)")
        i끝 = next(i for i, x in enumerate(줄들) if x.startswith("방금 끝난 일"))
        끝들 = 줄들[i끝 + 1:i끝 + 7]
        must(any("판0" in x and "3분 20초" in x for x in 끝들) and any("채점_a" in x and "40초" in x for x in 끝들), "끝난 일에 걸린 시간(본 줄·1050 줄 함께)")
        i메 = next(i for i, x in enumerate(줄들) if x.startswith("컴퓨터 메모리"))
        상 = " ".join(줄들[i메:i메 + 3])
        must("29.3/40.0기가" in 상 and "그림 서버 9.1" in 상 and "블렌더 4.0" in 상 and "zzunknown.exe(모름) 2.5" in 상 and "게임 2.0" in 상,
             "컴퓨터 메모리 상위 5: 한글 이름·기가, 못 바꾼 이름은 「(모름)」 — " + 상)
        # 카드에 아무것도 없을 때
        smi_c = ""; smi_t = "| Processes: |\n|    0   N/A  N/A       400    C+G   C:\\Windows\\dwm.exe     N/A |\n"; _캐시["표"] = (0.0, None)
        for p in ("진행중.json",): os.remove(os.path.join(REQ, p))
        화 = 화면()
        must(any(x.startswith("  카드 0 3060") and "애니 일 없음" in x for x in 화.split("\n")), "카드에 일이 없으면 「애니 일 없음」 분명히(2026-12-02 새 글)")
        must(any(x.startswith("  카드 1 1050") and "애니 일 없음" in x for x in 화.split("\n")), "1050 도 비면 같은 표시")
        # 카드를 못 읽을 때
        명령 = lambda args, t=10: None; _캐시["표"] = (0.0, None)
        화 = 화면()
        must("그래픽 카드를 읽지 못함" in 화, "nvidia-smi 가 없으면 못 읽는다고만(프로그램별 추측 없음)")
        # 진행 표시·기록 둘 다 10분 넘게 그대로 → 멈춘 듯
        x = {"pid": 210, "표시파일": os.path.join(REQ, "줄", "계산.json"), "기록파일": os.path.join(REQ, "기록", "세트_거실.txt"), "시작초": 지금 - 2000}
        open(x["기록파일"], "w").write("가")
        os.utime(x["표시파일"], (지금 - 1200, 지금 - 1200))
        must(멈춤판정(x, 지금) == "", "기록 크기를 처음 본 때는 판정 안 함")
        must(멈춤판정(x, 지금 + 700).startswith("멈춘 듯: 진행 표시"), "진행 표시·작업 기록이 10분 넘게 그대로면 「멈춘 듯」")
        open(x["기록파일"], "a").write("나")
        must(멈춤판정(x, 지금 + 710) == "", "기록이 늘면 정상")
        must(멈춤판정(dict(x, 기록파일="없음"), 지금, 평균=300).startswith("멈춘 듯?"), "평균의 3배를 넘기면 「멈춘 듯?」(확인 필요)")
        # 이름 붙이기
        must(이름붙이기("python.exe", "python main.py")[0] == "파이썬 작업" and 이름붙이기("abc.exe")[2] is False, "이름표: 파이썬·모르는 파일")
        # 창 없이: 이 파일의 바깥 명령은 모두 CREATE_NO_WINDOW 를 쓰는 「명령」 하나로만 돈다
        import ast
        나무 = ast.parse(open(os.path.abspath(__file__), encoding="utf-8").read())
        부름 = [n for n in ast.walk(나무) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)
               and n.func.value.id == "subprocess"]
        must(len(부름) == 1 and 부름[0].func.attr == "run" and any(k.arg == "creationflags" and getattr(k.value, "id", "") == "NOWIN" for k in 부름[0].keywords)
             and NOWIN == (0x08000000 if WIN else 0), "바깥 명령은 창 없는 한 곳(명령, CREATE_NO_WINDOW)으로만")
        must(폭("가a") == 3 and 폭(자름("가" * 80)) <= 폭한도, "한글 두 칸 폭 계산·자르기")
    finally:
        명령, 프로세스읽기, _살아있나, 전체메모리, a = 원; _paths(a)
        _캐시["프로세스"] = (0.0, None); _캐시["표"] = (0.0, None); _크기기억.clear()
        shutil.rmtree(d, ignore_errors=True)
    print("자체검사", "통과" if not 실패 else f"실패 {len(실패)}건"); return 0 if not 실패 else 1


if __name__ == "__main__":
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    if len(sys.argv) > 1 and sys.argv[1] == "자체검사": sys.exit(자체검사())
    if len(sys.argv) > 1 and sys.argv[1] == "한번": print(화면()); sys.exit(0)
    try:   # 창을 눌러도 멈추지 않게(빠른 편집 끔) + 깜빡임 없이 덮어쓰기(글자 제어 켬). 2026-12-01: 창을 누르면 「선택」 상태가 되어 지운 뒤 검은 화면에서 멈췄음
        import ctypes
        k = ctypes.windll.kernel32; hi = k.GetStdHandle(-10); ho = k.GetStdHandle(-11); m = ctypes.c_uint()
        k.GetConsoleMode(hi, ctypes.byref(m)); k.SetConsoleMode(hi, (m.value & ~0x0040) | 0x0080)
        k.GetConsoleMode(ho, ctypes.byref(m)); k.SetConsoleMode(ho, m.value | 0x0004)
    except Exception: pass
    threading.Thread(target=_뒤일꾼, daemon=True).start()
    os.system("cls")
    while True:
        try: t = 화면()
        except Exception as e: t = f"관제창 그리기 오류 {type(e).__name__}: {str(e)[:80]} — 5초 뒤 다시"
        sys.stdout.write("\x1b[H" + "\n".join(x + "\x1b[K" for x in t.split("\n")) + "\x1b[J"); sys.stdout.flush(); time.sleep(5)
