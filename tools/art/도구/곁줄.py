# -*- coding: utf-8 -*-
r"""곁줄 — 블렌더 계산(뼈대 시험·세트 찍기 같은 「실행」 일)이 도는 동안 노는 그래픽 카드로 상비 그리기를 하나 곁들여 돌린다.

왜: 요청 처리기(art_jobs.py)는 한 줄로 하나씩만 돌려서, 중앙처리장치만 쓰는 블렌더 일이 도는 동안 3060 이 10% 대로 논다(2026-12-01 실측).
원칙(안전): ① 본 줄이 「실행」(블렌더·계산) 일을 돌릴 때만 ② 3060 사용률 40% 미만·그래픽 메모리 8GB 미만·그림 프로그램이 떠 있을 때만
            ③ 곁줄은 한 번에 하나 ④ 상비요청\ 의 그리기 요청만(주문서가 있는 것), 본 줄 요청은 건드리지 않음 ⑤ art_jobs.py 는 고치지 않음.
본 줄에 그리기가 오면 그림 프로그램 안에서 순서대로 처리된다(곁줄이 끝나길 기다릴 수는 있어도 서로 깨지지 않음).
쓰는 법: 곁줄.py          (한 번 보고 끝남 — 순찰이 30초마다 부름)
        곁줄.py 상태
"""
import glob, json, os, re, shutil, subprocess, sys, time

ART = os.environ.get("JJ_ART", r"D:\art_train")
REQ = os.path.join(ART, "요청"); SB = os.path.join(ART, "상비요청")
CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EPY = r"C:\comfy\ComfyUI_windows_portable\python_embeded\python.exe"
RUN = os.path.join(REQ, "진행중.json"); ST = os.path.join(SB, "곁줄.json")
ING = os.path.join(SB, "곁줄중"); END = os.path.join(SB, "곁줄끝"); LOG = os.path.join(SB, "곁줄기록.txt")
SAFE = re.compile(r"^[0-9A-Za-z가-힣_\-]{1,40}$")
NOWIN = 0x08000000 if os.name == "nt" else 0
FLAGS = (0x00000008 | 0x00000200 | 0x08000000) if os.name == "nt" else 0
계산일 = ("실행",)          # 이 종류가 본 줄에서 돌 때만 곁줄을 연다(그래픽 카드를 안 쓰는 일)
GPU_MAX_USE = 40.0; GPU_MAX_MB = 8000.0


def _log(m):
    try:
        os.makedirs(SB, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + m + "\n")
    except Exception: pass


def _jl(p, d=None):
    try: return json.load(open(p, encoding="utf-8"))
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


def _gpu0():
    """3060(0번)의 (사용률%, 쓴MB). 못 읽으면 None."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=index,utilization.gpu,memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=15, creationflags=NOWIN).stdout
        for ln in r.splitlines():
            a = [x.strip() for x in ln.split(",")]
            if a[0] == "0": return float(a[1]), float(a[2])
    except Exception: pass
    return None


def _comfy_up():
    try:
        import urllib.request
        urllib.request.urlopen("http://127.0.0.1:8188/system_stats", timeout=3).read(); return True
    except Exception: return False


def 한번():
    s = _jl(ST)
    if s:
        if _alive(s.get("pid")): return "곁줄 도는 중: " + str(s.get("이름"))
        # 끝났다 — 요청 파일을 끝 폴더로 옮기고 기록
        os.makedirs(END, exist_ok=True)
        src = os.path.join(ING, str(s.get("이름")) + ".json")
        if os.path.exists(src): shutil.move(src, os.path.join(END, str(s.get("이름")) + ".json"))
        _log(f"끝 {s.get('이름')} ({s.get('시작')} → {time.strftime('%H:%M:%S')})")
        try: os.remove(ST)
        except OSError: pass
    r = _jl(RUN)
    if not r or (r.get("요청") or {}).get("작업") not in 계산일: return "곁줄 안 함: 본 줄이 계산 일이 아님"
    g = _gpu0()
    if g is None or g[0] >= GPU_MAX_USE or g[1] >= GPU_MAX_MB: return f"곁줄 안 함: 그래픽 카드 여유 없음 {g}"
    if not _comfy_up(): return "곁줄 안 함: 그림 프로그램이 안 떠 있음"
    for p in sorted(glob.glob(os.path.join(SB, "*.json"))):
        n = os.path.basename(p)[:-5]
        j = _jl(p, {}) or {}
        if j.get("작업") != "그리기": continue
        rn, st = str(j.get("회차", "")), str(j.get("단계", "완성"))
        if not (SAFE.match(rn) and SAFE.match(st)): continue
        if not os.path.exists(os.path.join(ART, "주문", rn + ".json")): continue
        os.makedirs(ING, exist_ok=True); shutil.move(p, os.path.join(ING, n + ".json"))
        lf = open(os.path.join(SB, "곁줄_" + n + ".log"), "a", encoding="utf-8")
        lf.write(f"=== {time.strftime('%Y-%m-%d %H:%M:%S')} 곁줄 시작 {j}\n"); lf.flush()
        pr = subprocess.Popen([EPY, "-u", os.path.join(CODE, "painter.py"), rn, st], cwd=CODE, stdout=lf, stderr=subprocess.STDOUT,
                              creationflags=FLAGS, close_fds=True, env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1"))
        json.dump({"이름": n, "pid": pr.pid, "시작": time.strftime("%H:%M:%S"), "본줄": (r.get("이름"))}, open(ST, "w", encoding="utf-8"), ensure_ascii=False)
        _log(f"시작 {n} (본 줄: {r.get('이름')}, 3060 {g[0]:.0f}% {g[1]:.0f}MB)")
        return "곁줄 시작: " + n
    return "곁줄 안 함: 상비 그리기 요청이 없음"


def 자체검사():
    import tempfile
    global ART, REQ, SB, RUN, ST, ING, END, LOG
    t = tempfile.mkdtemp()
    ART = t; REQ = os.path.join(t, "요청"); SB = os.path.join(t, "상비요청"); os.makedirs(REQ); os.makedirs(SB)
    RUN = os.path.join(REQ, "진행중.json"); ST = os.path.join(SB, "곁줄.json"); ING = os.path.join(SB, "곁줄중"); END = os.path.join(SB, "곁줄끝"); LOG = os.path.join(SB, "곁줄기록.txt")
    ok = 한번().startswith("곁줄 안 함: 본 줄이 계산")
    json.dump({"이름": "x", "요청": {"작업": "그리기"}}, open(RUN, "w"))
    ok = ok and 한번().startswith("곁줄 안 함: 본 줄이 계산")      # 본 줄이 그리기면 안 함
    json.dump({"이름": "x", "요청": {"작업": "실행"}}, open(RUN, "w"))
    r = 한번(); ok = ok and r.startswith("곁줄 안 함")         # 그래픽 카드·그림 프로그램이 없어도 안전하게 물러남
    json.dump({"이름": "a", "pid": 999999, "시작": "00:00"}, open(ST, "w")); os.makedirs(ING); open(os.path.join(ING, "a.json"), "w").write("{}")
    한번(); ok = ok and not os.path.exists(ST) and os.path.exists(os.path.join(END, "a.json"))    # 끝난 곁줄 정리
    shutil.rmtree(t, ignore_errors=True)
    print("자체검사", "통과" if ok else "실패"); return 0 if ok else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "자체검사": sys.exit(자체검사())
    if a and a[0] == "상태": print(json.dumps(_jl(ST, {"곁줄": "없음"}), ensure_ascii=False)); sys.exit(0)
    print(한번())
