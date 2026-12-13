r"""큐원4 서버지기 — 라마씨피피 서버(127.0.0.1:8391)를 창 없이 띄우고, 그림 줄(3060 본업)에 맞춰 자리를 바꾼다.

모드(설정.json 「모드」)
  양보 : 3060 한 장을 그림과 나눠 씀.
         · 그림 일이 보이면(3060 대기줄·도는일·요청·그림 서버 줄·애니우선 표시) 곧바로 카드에서 내려와 처리 장치(본체 메모리)로.
         · 그림 일이 「쉼판정분」 동안 하나도 없을 때만 카드로 올라감.
         · 본체 남은 메모리가 3기가 밑이고 그림 일이 돌면 아예 쉼(서버 끔) — 그림 쪽 메모리를 뺏지 않는다.
  전용 : D:\art_train\설정\카드배치.json 「큐원」 카드(새 3060)만 늘 씀. 그림 줄과 무관. 카드가 안 보이면 양보로 돎.
띄우는 방식: 처리 장치 모드는 CPU판 실행 파일(bin\cpu)로 — 카드 메모리를 1MB 도 안 씀.
            카드 모드는 CUDA판 + CUDA_VISIBLE_DEVICES=<카드 UUID> — 다른 카드는 아예 안 보임.
환경: 열쇠·토큰 환경변수(*_API_KEY, *_TOKEN, *SECRET*)는 빼고 띄운다. 우선순위는 「보통 아래」.
기록: F:\llm\logs\서버지기.log · 서버지기_상태.json(박동) · 서버_<모드>.err
실행: pythonw 서버지기.py  (예약 작업 「큐원\서버지기」, 로그온 때 창 없이)   점검: python 서버지기.py 점검
"""
import json, os, re, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(HERE, "설정.json")
ART = r"D:\art_train"
카드배치파일 = os.path.join(ART, "설정", "카드배치.json")
NOWIN = 0x08000000
BELOW = 0x00004000
CPU_EXE = r"F:\llm\bin\cpu\llama-server.exe"


def jread(p, d=None):
    try:
        with open(p, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return d


def jwrite(p, j):
    t = p + ".tmp"
    with open(t, "w", encoding="utf-8") as f:
        json.dump(j, f, ensure_ascii=False, indent=1)
    os.replace(t, p)


def cfg():
    c = jread(CFG, {}) or {}
    c.setdefault("기록", r"F:\llm\logs")
    return c


def log(c, s):
    os.makedirs(c["기록"], exist_ok=True)
    with open(os.path.join(c["기록"], "서버지기.log"), "a", encoding="utf-8") as f:
        f.write(time.strftime("%m-%d %H:%M:%S ") + s + "\n")


# ───────── 자원 보기 ─────────
def cards():
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=index,uuid,name,memory.total,memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=20, creationflags=NOWIN).stdout
    except Exception:
        return []
    out = []
    for ln in o.strip().splitlines():
        a = [x.strip() for x in ln.split(",")]
        if len(a) >= 5:
            try:
                out.append({"번호": int(a[0]), "uuid": a[1], "이름": a[2], "전체MB": int(float(a[3])), "쓰는MB": int(float(a[4]))})
            except ValueError:
                pass
    return out


def 그림카드(cs, 배치):
    u = (배치 or {}).get("그림") or ""
    if any(c["uuid"] == u for c in cs):
        return u
    big = [c for c in cs if c["전체MB"] >= 8000 and c["uuid"] != (배치 or {}).get("큐원")]
    return big[0]["uuid"] if big else ""


def free_ram_mb():
    try:
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tot", ctypes.c_ulonglong), ("avail", ctypes.c_ulonglong),
                        ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong),
                        ("ae", ctypes.c_ulonglong)]
        m = MS(); m.l = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.avail // (1 << 20)
    except Exception:
        return 99999


def 그림바쁨():
    """3060 본업(그림)이 돌거나 기다리면 까닭 글, 아니면 None. 하나라도 읽기 실패는 바쁨으로 치지 않는다(그림 쪽 파일이 없을 뿐)."""
    rec = os.path.join(ART, "기록")
    q = jread(os.path.join(rec, "새공정_대기줄.json"), [])
    if isinstance(q, list) and q:
        return f"3060 대기줄 {len(q)}건"
    st = jread(os.path.join(rec, "새공정_상태.json"), {}) or {}
    if st.get("도는일"):
        return "3060 도는일 있음"
    req = os.path.join(ART, "요청")
    try:
        if os.path.exists(os.path.join(req, "진행중.json")):
            return "그림 요청 진행 중"
        if any(f.endswith(".json") and f not in ("감시중.json", "진행중.json") for f in os.listdir(req)):
            return "그림 요청 대기"
    except Exception:
        pass
    if os.path.exists(os.path.join(rec, "애니우선.txt")):
        return "애니우선 표시"
    if os.path.exists(os.path.join(cfg()["기록"], "큐원_비켜.txt")):
        return "손 비켜 표시(큐원_비켜.txt)"
    try:
        with urllib.request.urlopen("http://127.0.0.1:8188/queue", timeout=3) as r:
            j = json.load(r)
        n = len(j.get("queue_running") or []) + len(j.get("queue_pending") or [])
        if n:
            return f"그림 서버 줄 {n}건"
    except Exception:
        pass
    return None


# ───────── 서버 ─────────
def clean_env(extra=None):
    e = {k: v for k, v in os.environ.items()
         if not re.search(r"(API_KEY|_TOKEN$|^HF_TOKEN|SECRET|^LLAMA_ARG_API_KEY|^LLAMA_API_KEY)", k, re.I)}
    e.update(extra or {})
    return e


def 명령(c, 모드, uuid):
    model = c["모델"][c.get("쓸모델", "시험")]
    a = ["-m", model, "--mmproj", c["그림읽개"], "--port", str(c["입구"]), "-c", str(c.get("글길이", 16384))] + list(c.get("공통인자", []))
    if 모드 == "처리장치":
        exe = CPU_EXE
        a += list(c.get("처리장치인자", [])) + ["-t", str(c.get("처리장치_계산줄", 8)), "--no-mmproj-offload"]
        env = clean_env({"CUDA_VISIBLE_DEVICES": ""})
    else:
        exe = c.get("서버", r"F:\llm\bin\cuda\llama-server.exe")
        mib = (c.get("카드메모리_전문가캐시MiB") or {}).get("전용" if 모드 == "전용" else "양보", 4096)
        a += list(c.get("카드인자", [])) + ["--moe-cache-mib", str(mib)]
        env = clean_env({"CUDA_DEVICE_ORDER": "PCI_BUS_ID", "CUDA_VISIBLE_DEVICES": uuid})
    return exe, a, env


def 입구주인(port):
    try:
        o = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, errors="ignore", timeout=20, creationflags=NOWIN).stdout
        for l in o.splitlines():
            a = l.split()
            if len(a) >= 5 and a[1].endswith(f":{port}") and a[3].upper() == "LISTENING" and a[4].isdigit():
                return int(a[4])
    except Exception:
        pass
    return None


def 끄기(pid):
    if pid:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=30, creationflags=NOWIN)


def 살아있나(pid):
    if not pid:
        return False
    o = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, errors="ignore", creationflags=NOWIN).stdout
    return str(pid) in o


def 건강(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


class 지기:
    def __init__(s):
        s.c = cfg(); s.pid = None; s.모드 = None; s.uuid = ""; s.모델 = None
        s.조용시작 = None; s.바뀜 = 0; s.실패 = 0; s.뜬때 = 0; s.까닭 = "시작"; s.인자 = None

    def 띄우기(s, 모드, uuid, 까닭):
        c = s.c
        s.내리기(f"{모드} 로 바꿈")
        if 모드 == "쉼":
            s.모드, s.uuid, s.까닭 = "쉼", "", 까닭; log(c, f"쉼 — {까닭}"); return
        exe, a, env = 명령(c, 모드, uuid)
        err = open(os.path.join(c["기록"], f"서버_{모드}.err"), "a", encoding="utf-8")
        err.write(f"\n===== {time.strftime('%m-%d %H:%M:%S')} {모드} {까닭}\n{exe} {' '.join(a)}\n"); err.flush()
        p = subprocess.Popen([exe] + a, stdout=subprocess.DEVNULL, stderr=err, stdin=subprocess.DEVNULL,
                             creationflags=NOWIN | BELOW, env=env, cwd=os.path.dirname(exe))
        s.pid, s.모드, s.uuid, s.모델, s.까닭, s.뜬때 = p.pid, 모드, uuid, c.get("쓸모델"), 까닭, time.time()
        s.바뀜 += 1
        log(c, f"띄움 {모드} pid {p.pid} 모델 {c.get('쓸모델')} 카드 {uuid or '-'} — {까닭}")

    def 내리기(s, 까닭):
        if s.pid:
            끄기(s.pid); log(s.c, f"내림 {s.모드} pid {s.pid} — {까닭}"); s.pid = None
        o = 입구주인(s.c["입구"])     # 옛 서버지기가 남긴 고아
        if o:
            끄기(o); log(s.c, f"입구 {s.c['입구']} 고아 서버 pid {o} 끔")

    def 원함(s):
        c = s.c; 배치 = jread(카드배치파일, {}) or {}; cs = cards()
        if c.get("모드") == "전용":
            u = 배치.get("큐원") or ""
            if u and any(x["uuid"] == u for x in cs):
                return "전용", u, "큐원 전용 카드"
            log(c, "전용 모드인데 큐원 카드가 안 보임 — 양보로 돎")
        바쁨 = 그림바쁨()
        if 바쁨:
            s.조용시작 = None
            if free_ram_mb() < 3000:
                return "쉼", "", f"{바쁨} + 본체 메모리 3기가 밑"
            return "처리장치", "", 바쁨
        now = time.time()
        if s.조용시작 is None:
            s.조용시작 = now
        g = 그림카드(cs, 배치)
        if g and now - s.조용시작 >= 60 * float(c.get("쉼판정분", 3)):
            return "카드", g, f"그림 줄 {c.get('쉼판정분', 3)}분 조용"
        if s.모드 in ("카드", "처리장치"):
            return s.모드, s.uuid, s.까닭          # 지금 그대로
        return "처리장치", "", "조용해지기 기다리는 중"

    def 한바퀴(s):
        s.c = cfg()
        모드, uuid, 까닭 = s.원함()
        바꿀 = (모드 != s.모드) or (uuid != s.uuid) or (s.c.get("쓸모델") != s.모델 and 모드 != "쉼")
        인자 = json.dumps([s.c.get(k) for k in ("공통인자", "카드인자", "처리장치인자", "글길이", "카드메모리_전문가캐시MiB")])
        if 모드 != "쉼" and s.인자 is not None and 인자 != s.인자 and not 바꿀:
            바꿀, 까닭 = True, "설정 인자 바뀜"
        if 바꿀:
            s.인자 = 인자
        if not 바꿀 and 모드 != "쉼" and not 살아있나(s.pid):
            s.실패 += 1
            log(s.c, f"서버가 죽어 있음({s.모드}) — 다시 띄움 {s.실패}번째")
            if s.실패 >= 3 and s.모드 != "처리장치":      # 카드에서 세 번 죽으면 처리 장치로 물러남
                모드, uuid, 까닭 = "처리장치", "", "카드 모드 세 번 실패"
            time.sleep(min(60, 5 * s.실패)); 바꿀 = True
        if 바꿀:
            s.띄우기(모드, uuid, 까닭)
        elif 건강(s.c["입구"]):
            s.실패 = 0
        jwrite(os.path.join(s.c["기록"], "서버지기_상태.json"), {
            "박동": time.strftime("%Y-%m-%d %H:%M:%S"), "모드": s.모드, "pid": s.pid, "카드": s.uuid, "모델": s.모델,
            "까닭": s.까닭, "건강": 건강(s.c["입구"]) if s.pid else False, "바뀜횟수": s.바뀜, "본체남은MB": free_ram_mb(),
            "서버지기pid": os.getpid()})


def 하나만():
    p = os.path.join(cfg()["기록"], "서버지기.pid")
    old = jread(p, {}) or {}
    if old.get("pid") and old["pid"] != os.getpid() and 살아있나(old["pid"]):
        o = subprocess.run(["wmic", "process", "where", f"ProcessId={old['pid']}", "get", "CommandLine"], capture_output=True,
                           text=True, errors="ignore", creationflags=NOWIN).stdout
        if "서버지기" in o:
            return False
    jwrite(p, {"pid": os.getpid(), "때": time.strftime("%m-%d %H:%M:%S")})
    return True


def main():
    if not 하나만():
        return
    j = 지기(); log(j.c, f"서버지기 시작 pid {os.getpid()}")
    while True:
        try:
            j.한바퀴()
        except Exception as e:
            log(j.c, f"오류 {type(e).__name__}: {e}")
        time.sleep(5)


def 점검():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    c = cfg(); 배치 = jread(카드배치파일, {}) or {}; cs = cards()
    print("카드:", [(x["번호"], x["이름"], x["uuid"][:12], x["쓰는MB"]) for x in cs])
    print("그림 카드:", 그림카드(cs, 배치), "| 큐원 카드:", 배치.get("큐원") or "(없음)")
    print("그림 바쁨:", 그림바쁨() or "조용", "| 본체 남은 MB:", free_ram_mb())
    for m in ("처리장치", "카드"):
        exe, a, env = 명령(c, m, 그림카드(cs, 배치))
        print(f"[{m}]", os.path.basename(os.path.dirname(exe)), " ".join(a))
        print("   CUDA_VISIBLE_DEVICES =", repr(env.get("CUDA_VISIBLE_DEVICES")), "| 열쇠 변수 남음:",
              [k for k in env if re.search(r"API_KEY|_TOKEN$|SECRET", k, re.I)])
    print("상태:", jread(os.path.join(c["기록"], "서버지기_상태.json")))


if __name__ == "__main__":
    점검() if sys.argv[1:2] == ["점검"] else main()
