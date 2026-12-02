# -*- coding: utf-8 -*-
r"""미술팀 작업 요청 처리 — 10분마다 도는 대기 처리(plan_queue_worker)가 부른다. 창 없이 띄운다.

총감독(클로드)이 D:\art_train\요청\<이름>.json 을 넣으면 정해진 작업만 실행한다(허용 목록 밖은 무시).
  {"작업": "첫시험"}                       → painter.py 첫시험 완성
  {"작업": "그리기", "회차": "고정시험", "단계": "초안"}
  {"작업": "채점", "회차": "...", "단계": "..."}
  {"작업": "회차", "회차": "고정시험"}       → loop.py
  {"작업": "묶음", "인물": "sae"}           → library.py 만들기
  {"작업": "묶음다시", "인물": "sae", "칸": [3, 7]}
  {"작업": "학습자료"}                      → make_dataset.py
  {"작업": "학습"}                          → train_style.py
  {"작업": "인물학습", "인물": "sae"}       → char_lora.py (인물 전용 학습 파일)
  {"작업": "인물학습밤", "인물": "sae"}     → char_night.py (가장 낮은 순위: 그리기 등 다른 요청이 없고 줄이 3분 비었을 때만 돎, 그리기가 오면 저장 지점에서 물러남)
  {"작업": "인물비교밤", "인물": "sae"}     → char_night.py 비교 (학습 전후·세기 0.6/0.7/0.8 점검표, 같은 낮은 순위)
  {"작업": "영상모델받기"}                  → art_setup.py 영상모델
  {"작업": "영상", "회차": "<이름>"}         → wan_flf.py <이름> (첫 그림 + 끝 그림 → 사이를 채운 영상)
처리한 요청은 요청\끝\ 으로 옮기고, 기록은 D:\art_train\요청\기록\<이름>.txt.
2026-12-01 줄 나눔: 줄(그림·계산·가벼운)마다 한 번에 하나, 줄끼리는 동시에(lanes.py). 그림 줄 진행 표시는 예전 그대로 진행중.json,
  계산·가벼운 줄은 요청\줄\계산.json·가벼운.json. 공통 칸 "뒤에": ["요청이름"] — 그 요청이 줄에 있거나 도는 동안 기다림.
2026-12-01 곁줄 인지: 곁줄(도구\곁줄.py)이 3060 으로 상비 그리기를 돌리는 동안(상비요청\곁줄.json, lanes.side_lane)은 그림 줄이 3060 을 쓰는 중으로 본다.
  그림 줄에 새 일을 띄우지 않고(겹쳐 그리면 둘 다 장당 114초 — 22:05 사고), 계산 줄 예산에는 그림 줄 그리기 하나로 넣는다.
  곁줄 표시가 120초 넘게 갱신이 없거나 painter 가 끝났으면 무시(곁줄이 죽어도 그림 줄이 갇히지 않음).
  2026-12-02 고침: 갱신이 없어도 painter 가 살아 있으면 시작 뒤 3시간까지는 쓰는 중으로 봄(lanes.SIDE_MAX — 순찰 한 바퀴가 길 때 겹쳐 그리던 길).
2026-12-02 종료 값(정5): 자식은 「감싸기」(이 파일 감싸기 <종료파일> -- 명령)로 띄워 종료 값을 요청\줄\종료_<이름>.json 에 남긴다.
  끝난작업.jsonl 에 「종료값」·「결과」(성공·실패·끊음·거부)를 적고, 실패면 한도를 기다리지 않고 바로 한 번 다시(<이름>_실패재시도, 맨 앞,
  그 요청 「뒤에」 선 요청도 재시도를 기다림) → 또 실패면 기록\공정_판단필요.json(감독요약 판단필요).
2026-12-02 거부(정11·정12): 「실행」 인자에 못 쓰는 글자가 있거나 8개를 넘으면 말없이 버리지 않고 실행하지 않음. 허용 안 된 요청은 끝난작업(거부)·판단필요에 올림.
2026-12-02 순찰(효2): 10분 대기 처리가 순찰(도구\자원순찰.py 감시) 살아있음 표시를 보고 15분 넘게 안 바뀌면 창 없이 다시 세움.
"""
import glob, json, os, re, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lanes as LN   # 2026-12-01 줄 나눔(그림 3060 · 계산 블렌더 · 가벼운 받기) — 규칙·예산표는 lanes.py

ART = r"D:\art_train"
REQ = os.path.join(ART, "요청")
CODE = os.path.dirname(os.path.abspath(__file__))
EPY = r"C:\comfy\ComfyUI_windows_portable\python_embeded\python.exe"
RUNNING = os.path.join(REQ, "진행중.json")
ROOT = ART           # 「준비됨」 경로·판단필요 파일의 기준 폴더(자체검사에서 임시 폴더로 바꿈)
SIDE = os.path.join(ART, "상비요청", LN.SIDE_NAME)   # 곁줄 표시(도구\곁줄.py 가 씀) — 판정은 lanes.side_lane
FLAGS = (0x00000008 | 0x00000200 | 0x08000000) if os.name == "nt" else 0
SAFE = re.compile(r"^[0-9A-Za-z가-힣_\-]{1,40}$")
NUM = re.compile(r"^-?\d{1,6}(\.\d{1,6})?$")   # 2026-12-02 정11: 「실행」 인자에 소수(예 0.35)도 허용 — 경로 글자(「..」·「/」·빈칸)는 여전히 안 됨
ARG_MAX = 8
PATROL_STALE = 900   # 2026-12-02 효2: 순찰 살아있음 표시가 이 초 넘게 안 바뀌면(또는 번호가 죽었으면) 10분 대기 처리가 순찰을 다시 세움

# 2026-12-01 일 1(23:22~23:49 줄이 27분 멈춤) 원인: run() 안의 「tasklist」 호출에 기다림 한도가 없었다. 재부팅 직후·게임(보안 프로그램)이 돌 때
# tasklist 가 대답 없이 매달리면 감시 고리가 그 줄에서 멈춰 감시중.json 을 못 고치고, 10분마다 도는 대기 처리도 같은 run() 의 tasklist 에서 함께 매달려
# (예약 작업은 앞 회차가 살아 있으면 새로 안 띄움) 감시를 다시 세울 쪽이 없어졌다. 대표가 프로세스를 죽이고 다시 부르자 바로 돈 것과 맞음.
# 고침: ① 살아 있음은 tasklist 대신 윈도 API(OpenProcess)로 ② 남은 tasklist 는 15초 한도·실패하면 빈 결과 ③ 「게임중에도_그림.txt」가 있으면 tasklist 자체를 안 부름
# ④ 감시 고리 안에 지킴이 줄(스레드): 한 바퀴가 2분을 넘기면 새 감시를 세우고 스스로 끝냄 ⑤ 대기 처리의 _ensure_watch 도 2분 넘게 갱신이 없으면 옛 감시를 끝내고 새로 세움
# ⑥ 감시중.json 을 잠깐 못 읽어도(다른 쪽이 쓰는 중) 바로 물러나지 않음 ⑦ 「그림생성 프로그램이 켜지지 않았습니다」로 끝난 요청은 그림 프로그램이 뜬 뒤 한 번 다시 세움.
STALE = 120          # 감시중.json 이 이 초 넘게 안 바뀌면 감시가 멈춘 것으로 봄
LOOP_MAX = 120       # 감시 한 바퀴 한도(초)
COMFY_FAIL = "그림생성 프로그램이 켜지지 않았습니다"
WLOG = os.path.join(REQ, "기록", "감시_기록.txt")

def _wlog(msg):
    try:
        os.makedirs(os.path.dirname(WLOG), exist_ok=True)
        with open(WLOG, "a", encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception: pass

def _alive(pid):
    """프로세스가 살아 있나. 윈도는 OpenProcess·GetExitCodeProcess(바깥 프로그램을 안 불러 매달릴 일이 없음), 그 밖은 os.kill(pid, 0)."""
    try: pid = int(pid)
    except Exception: return False
    if pid <= 0: return False
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
            if not h: return False
            code = ctypes.c_ulong(); ok = k.GetExitCodeProcess(h, ctypes.byref(code)); k.CloseHandle(h)
            return bool(ok) and code.value == 259   # STILL_ACTIVE
        except Exception:
            out = _tasklist(["/FI", f"PID eq {pid}", "/NH"])
            return str(pid) in out
    try: os.kill(pid, 0); return True
    except Exception: return False

def _tasklist(args=("/FO", "CSV", "/NH"), timeout=15):
    """tasklist 결과(소문자). 한도 안에 대답이 없거나 실패하면 "" — 감시 고리를 매달지 않게."""
    try:
        return subprocess.run(["tasklist", *args], capture_output=True, text=True, errors="ignore", timeout=timeout, creationflags=0x08000000).stdout.lower()
    except Exception as e:
        _wlog(f"tasklist 실패·한도 넘김({type(e).__name__}) — 빈 결과로 진행"); return ""

def _kill(pid):
    """창 없이 끝냄(윈도 TerminateProcess). 실패해도 그냥 넘어감."""
    try:
        if os.name == "nt":
            import ctypes
            k = ctypes.windll.kernel32; h = k.OpenProcess(0x0001, False, int(pid))
            if h: k.TerminateProcess(h, 1); k.CloseHandle(h); return True
            return False
        import signal; os.kill(int(pid), signal.SIGTERM); return True
    except Exception: return False

def _comfy_up():
    try:
        import urllib.request
        urllib.request.urlopen("http://127.0.0.1:8188/system_stats", timeout=3).read(); return True
    except Exception: return False

# 2026-12-02 뿌리 고침(대표 09:47·09:49, 기록\큐원_전면_지시.md): 요청을 받아들이는 이 한 자리에서 자체 모델 단독 그리기를 거절한다.
#   자체 모델(painter)은 큐원 4걸음 뒤의 덧칠 걸음(qwen_edit 안)으로만 돈다. 「큐원」 요청은 주문서점검(공정 순서 + 큐원제작 허용목록 대조)을 통과해야 띄운다.
#   단독 그리기 작업·도구 이름은 규격서\큐원제작_허용목록.json 한 곳에서 읽는다(도구\큐원허용목록.py). 못 읽으면 기본값(막음).
SOLO_DEFAULT = (["그리기", "첫시험", "회차", "묶음", "묶음다시", "묶음주문"], ["집그리기", "자산시험", "빠른그리기시험"])

def _solo_lists():
    try:
        d = json.load(open(os.path.join(ART, "규격서", "큐원제작_허용목록.json"), encoding="utf-8"))
        return list(d.get("단독그리기_작업") or SOLO_DEFAULT[0]), list(d.get("단독그리기_도구") or SOLO_DEFAULT[1])
    except Exception: return SOLO_DEFAULT

def _gate(j):
    """큐원 전면 문 막기 → 거절 까닭(통과면 "")."""
    w = (j or {}).get("작업"); jobs, tools = _solo_lists()
    if w in jobs: return f"자체 모델 단독 그리기({w}) 거절 — 큐원 4걸음 + 덧칠로만 그림(대표 12-02 09:49 뿌리 고침)"
    if w == "실행" and str(j.get("파일") or "") in tools:
        # 2026-12-02 감독: 빠른그리기시험 의 「덧칠」 걸음은 큐원이 그린 그림을 입력으로 덧칠 걸음만 시험함(새로 그리지 않음) → 통과. 1차·2차(단독 그리기)는 계속 거절.
        if str(j.get("파일")) == "빠른그리기시험" and (j.get("인자") or [""])[0] == "덧칠": return ""
        return f"단독 그리기 도구({j.get('파일')}) 거절 — 큐원 4걸음 + 덧칠로만 그림"
    if w == "큐원":
        rn = str(j.get("회차") or "")
        if not SAFE.match(rn): return ""
        try:
            sys.path.insert(0, os.path.join(CODE, "도구")); import importlib, 주문서점검 as JC, 큐원허용목록 as QA
            importlib.reload(QA); JC = importlib.reload(JC)   # 감시는 오래 도는 한 프로세스 — 배달된 새 점검 규칙을 매번 다시 읽음(12-02 배경판 잘못 거절)
            why = JC.입구점검(rn, ART)
        except Exception as e: why = f"주문서점검을 못 부름({str(e)[:80]}) — 대조 못 해 올리지 않음"
        return f"주문서점검 막힘: {why}" if why else ""
    return ""

def _cmd(j):
    w = j.get("작업"); rn = j.get("회차", "고정시험"); st = j.get("단계", "초안"); pid = j.get("인물", "")
    for v in (rn, st, pid):
        if v and not SAFE.match(str(v)): return None
    if _gate(j): return None
    py = lambda *a: [EPY, "-u", os.path.join(CODE, a[0])] + list(a[1:])
    if w == "첫시험": return py("painter.py", "첫시험", "완성")
    if w == "그리기": return py("painter.py", rn, st)
    if w == "채점": return py("scorer.py", rn, st)
    if w == "회차": return py("loop.py", rn)
    if w == "묶음주문" and pid: return py("library.py", "주문", pid)
    if w == "묶음" and pid: return py("library.py", "만들기", pid)
    if w == "묶음다시" and pid: return py("library.py", "다시", pid, *[str(int(k)) for k in j.get("칸", [])])
    if w == "학습자료": return py("make_dataset.py")
    if w == "인물학습" and pid: return py("char_lora.py", pid)   
    if w == "인물학습밤" and pid: return py("char_night.py", "학습", pid)   # 2026-12-01: 가장 낮은 순위 후보 작업(LOW_TASKS)
    if w == "인물비교밤" and pid: return py("char_night.py", "비교", pid)
    if w == "큐원": return py("qwen_edit.py", rn if rn != "고정시험" else "판17_큐원")   # 2026-11-30: 큐원 그림 2.1 평가(설치 포함)
    if w == "연구자료받기": return py("art_setup.py", "연구자료")   # 2026-11-30: 허가 미확인 모델 연구용으로만
    if w == "눈모델조사": return py("art_setup.py", "눈모델조사")   # 2026-11-30: 그림 읽는 공개 모델(자동 검수 담당 후보) 사전 조사
    if w == "본즈시드받기": return py("art_setup.py", "본즈시드")   # 2026-11-30: 대표 계정 허가 동의 — 물건 다루기·일상 동작
    if w == "스타일걷기받기": return py("art_setup.py", "스타일걷기")   # 2026-11-30: 100스타일(CC BY 4.0, 상업 가능) 감정·성격 걷기
    if w == "연구동작받기": return py("art_setup.py", "연구동작")   # 2026-11-30: 사람-물건 동작 자료(오모모, 비상업) 연구용 연결
    if w == "동작도구설치": return py("art_setup.py", "동작도구")   # 2026-11-30: 블렌더·완 2.2 애니메이트·애니독 코드
    if w == "실행" and j.get("파일") and SAFE.match(str(j["파일"])) and os.path.exists(os.path.join(CODE, "도구", str(j["파일"]) + ".py")):
        # 2026-11-30 대표 「명령 돌리는 방법으로 전환」: 코드 폴더의 도구\<이름>.py 만 돌린다(작업 목록을 고치지 않아도 되어 30초 안에 돎). 인자는 글자·숫자만
        # 2026-12-02 정11: 예전엔 안 맞는 인자를 말없이 버리고 8개 넘으면 잘라 도구가 다른 인자로 돌았다 → 하나라도 안 맞으면 실행하지 않음(_reject 가 까닭)
        if _bad_args(j): return None
        return py(os.path.join("도구", str(j["파일"]) + ".py"), *[str(a) for a in (j.get("인자") or [])])
    if w == "그림프로그램점검": return py("comfy_check.py")   # 2026-11-30: 켜지는지·영상 노드·켜질 때 기록 끝부분
    if w == "영상모델받기": return py("art_setup.py", "영상모델")   # 2026-11-30: 완 2.2 그림→영상 A14B 줄인 판 + 4걸음 파일 + GGUF 확장(전부 아파치 2.0)
    if w == "영상" and j.get("회차"): return py("wan_flf.py", rn)   # 2026-11-30: 열쇠 그림들 → 사이를 채워 한 번에 찍은 듯 이은 영상(주문\<회차>.json)
    if w == "자세모음": return py("pose_import.py", str(int(j.get("장수", 300))))   # 2026-11-30: 공개 자세 그림 모음 → 4.5등신 뼈대   # 2026-11-30: 인물 전용 학습 파일(그리기→고르기→학습)
    if w == "학습": return [EPY, "-u", os.path.join(ART, "train_style.py")]   # 2026-11-30: 배치 파일을 거치면 Ctrl+C 에 「일괄 작업을 끝내시겠습니까」로 끊겨 바로 실행
    return None

WATCH = os.path.join(REQ, "감시중.json")


def _bad_args(j):
    """「실행」 인자 중 못 쓰는 것 → 까닭 글(없으면 "")."""
    a = j.get("인자") or []
    if not isinstance(a, list): return "인자가 목록이 아님"
    bad = [str(x) for x in a if not (SAFE.match(str(x)) or NUM.match(str(x)))]
    if bad: return "인자에 못 쓰는 글자: " + ", ".join(repr(x) for x in bad[:3])
    if len(a) > ARG_MAX: return f"인자 {len(a)}개(한도 {ARG_MAX}개)"
    return ""


def _reject(j):
    """허용 안 된 요청의 까닭(판단필요·기록에 씀)."""
    w = (j or {}).get("작업")
    g = _gate(j or {})
    if g: return g
    if w == "실행":
        f = str(j.get("파일") or "")
        if not SAFE.match(f): return f"실행 파일 이름이 안 맞음({f!r})"
        if not os.path.exists(os.path.join(CODE, "도구", f + ".py")): return f"도구\\{f}.py 없음(배달 전이거나 이름 틀림)"
        return _bad_args(j) or "실행 요청이 안 맞음"
    for k in ("회차", "단계", "인물"):
        v = (j or {}).get(k)
        if v and not SAFE.match(str(v)): return f"{k} 값에 못 쓰는 글자({str(v)[:30]!r})"
    return f"허용 목록에 없는 작업({w!r}) 또는 필요한 칸 없음"

# 2026-12-01 학습 감독: 「그리기 대기열이 빈 시간에 같이 돌리는 후보 작업」. 낮은 순위 작업은 (1) 다른 요청이 하나도 없고 (2) 앞 작업이 끝난 지 IDLE_WAIT 초가 지난 뒤에만 시작하고,
# (3) 도는 중에 다른 요청이 들어오면 멈춤 표시를 남겨 저장 지점에서 물러나게 한다(물러나면서 같은 요청을 다시 넣음). 12GB 카드 한 장이라 그리기와 학습은 절대 같이 돌지 않는다(줄은 한 번에 하나).
LOW_TASKS = ("인물학습밤", "인물비교밤")
IDLE_WAIT = 180
PAUSE_FLAG = os.path.join(ART, "학습", "멈춤요청.txt")
PAUSE_KILL = 600     # 멈춤 표시 뒤 이 초가 지나도 안 물러나면 작업반이 직접 끝냄(마지막 저장부터 이어 돌 수 있음)

def _is_low(j): return (j or {}).get("작업") in LOW_TASKS

def _others_waiting(lane="그림"):
    """그 줄에 낮은 순위가 아닌 요청이 있나(그림 프로그램 기다리는 다시 세운 요청도 포함). 2026-12-01: 다른 줄(블렌더·받기) 요청은 밤 학습을 멈추지 않음."""
    for p in glob.glob(os.path.join(REQ, "*.json")):
        if os.path.basename(p) in ("진행중.json", "감시중.json"): continue
        try: j = json.load(open(p, encoding="utf-8"))
        except Exception: j = {}
        if not _is_low(j) and LN.lane_of(j)[0] == lane and LN.prereq(j, ROOT)[0]: return True   # 2026-12-01: 「준비됨」을 기다리는 공정표 요청은 기다리는 일로 안 셈
    return False

def _idle_since(lane="그림"):
    """그 줄에서 마지막으로 작업이 끝난 뒤 지난 초(기록이 없으면 아주 큰 값). 2026-12-01: 끝난작업.jsonl 은 세 줄이 같이 쓰므로 줄별 표시(기록\끝난때_<줄>.txt)로 잼."""
    for f in ("끝난때_" + lane + ".txt",) + (("끝난작업.jsonl",) if lane == "그림" else ()):
        try: return time.time() - os.path.getmtime(os.path.join(REQ, "기록", f))
        except Exception: pass
    return 1e9

def _real_game():
    """진짜 게임 중인가(학습 자신이 켜는 「on 학습」 표시는 게임이 아님). 「게임중에도_그림.txt」가 있으면 기존 규칙대로 게임을 보지 않음."""
    if os.path.exists(os.path.join(ART, "게임중에도_그림.txt")): return False
    try:
        fp = os.path.join(os.path.dirname(CODE), "game_on.txt")
        t = open(fp, encoding="utf-8", errors="ignore").read().strip()
        if t.startswith("on") and not t.startswith("on 학습") and time.time() - os.path.getmtime(fp) < 6 * 3600: return True
    except Exception: pass
    out = _tasklist()
    return any(('"' + g + '"') in out for g in ("league of legends.exe", "leagueclient.exe", "leagueclientux.exe"))

def _low_guard():
    """낮은 순위 작업이 도는 중: 다른 요청이 오거나 게임이 시작되면 멈춤 표시를 남기고, 안 물러나면 끝냄. 아니면 표시를 지움. 게임 검사보다 먼저 불림(학습이 「게임 모드」를 켜므로)."""
    try:
        r = json.load(open(RUNNING, encoding="utf-8"))
    except Exception:
        return None
    if not _is_low(r.get("요청")) or not _alive(r.get("pid", 0)):
        try: os.remove(PAUSE_FLAG)
        except Exception: pass
        return None
    why = "다른 요청이 들어옴" if _others_waiting() else ("게임 중" if _real_game() else "")
    if not why:
        try: os.remove(PAUSE_FLAG)
        except Exception: pass
        return None
    if not os.path.exists(PAUSE_FLAG):
        os.makedirs(os.path.dirname(PAUSE_FLAG), exist_ok=True)
        open(PAUSE_FLAG, "w", encoding="utf-8").write(time.strftime("%Y-%m-%d %H:%M:%S ") + why)
        _wlog(f"낮은 순위 작업({r.get('이름')}) 멈춤 표시 — {why}")
    elif time.time() - os.path.getmtime(PAUSE_FLAG) > PAUSE_KILL:
        subprocess.run(["taskkill", "/PID", str(int(r["pid"])), "/T", "/F"], capture_output=True, timeout=30, creationflags=0x08000000)
        _wlog(f"낮은 순위 작업({r.get('이름')}) 멈춤 표시 {PAUSE_KILL}초 넘게 안 물러나 끝냄")
        try: os.remove(PAUSE_FLAG)
        except Exception: pass
    return "낮은 순위 작업에 멈춤 요청"

def _hung(r, stale=600, path=None):
    """2026-11-30: 학습이 오류(Traceback)로 끝났는데 자식 프로세스가 매달려 대기열 전체가 멈춘 일이 있었음.
    학습 기록이 10분 넘게 한 글자도 늘지 않고 끝부분에 Traceback 이 찍혀 있으면 매달린 것으로 본다(학습 작업만).
    고침(같은 날): 윈도는 쓰는 중인 파일의 수정 시각을 바로 바꾸지 않아, 수정 시각으로 재면 멀쩡히 도는 학습을 죽였음.
    그래서 파일 크기가 늘었는지를 진행중.json 에 적어 두고 잰다. 경고 문구의 「Error」는 보지 않는다."""
    if (r.get("요청") or {}).get("작업") != "학습": return False
    logs = glob.glob(os.path.join(ART, "학습", "*_기록.txt"))
    if not logs: return False
    lg = max(logs, key=os.path.getmtime)
    n = os.path.getsize(lg)
    if r.get("기록크기") != n:
        r["기록크기"], r["크기때"] = n, time.time()
        try: json.dump(r, open(path or RUNNING, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception: pass
        return False
    if time.time() - r.get("크기때", time.time()) < stale: return False
    try:
        with open(lg, "rb") as f:
            f.seek(max(0, n - 4000)); tail = f.read().decode("utf-8", "replace")
    except Exception: return False
    # 같은 날 6차: 오류 없이 「첫 걸음 0/전체」에서 16분 넘게 멈춘 일 → 끝부분이 0걸음 표시로 끝나 있어도 매달림으로 본다
    last = tail.replace("\r", "\n").strip().splitlines()[-3:]
    return "Traceback" in tail or any("steps:" in l and " 0/" in l for l in last) or (last and last[-1].startswith("epoch 1/"))

def _spawn_watch(why=""):
    import sys
    pr = subprocess.Popen([sys.executable, os.path.abspath(__file__), "감시"], cwd=CODE, creationflags=FLAGS, close_fds=True,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    json.dump({"pid": pr.pid, "시작": time.strftime("%Y-%m-%d %H:%M:%S"), "까닭": why}, open(WATCH, "w", encoding="utf-8"), ensure_ascii=False)
    _wlog(f"감시 새로 세움 pid {pr.pid} — {why}")
    return pr.pid

def _ensure_watch(stale=STALE):
    """요청을 30초마다 보는 감시를 하나만 창 없이 띄워 둔다(대기 처리가 10분마다 살아 있는지 확인) — 2026-11-30 대표 「빨리」.
    2026-12-01: 감시중.json 이 2분 넘게 안 바뀌면 살아 있어도 멈춘 것 → 옛 감시를 끝내고 새로 세움."""
    w = {}
    try: w = json.load(open(WATCH, encoding="utf-8"))
    except Exception: pass
    pid = w.get("pid", 0)
    try: age = time.time() - os.path.getmtime(WATCH)
    except Exception: age = 1e9
    up = _alive(pid) if pid else False
    if up and age < stale: return "살아 있음"
    if up: _kill(pid); _wlog(f"감시 pid {pid} 가 {age:.0f}초 동안 갱신 없음 — 끝냄")
    _spawn_watch(f"감시 없음·멈춤(갱신 {age:.0f}초 전, 살아 있음 {up})"); return "새로 세움"

def _guard(state, me):
    """감시 고리 지킴이(스레드): 한 바퀴가 LOOP_MAX 를 넘기면(바깥 프로그램 대기 등에 매달림) 새 감시를 세우고 이 프로세스를 끝낸다."""
    while True:
        time.sleep(15)
        if time.time() - state["바퀴"] > LOOP_MAX:
            try:
                w = json.load(open(WATCH, encoding="utf-8"))
                if w.get("pid") == me: _spawn_watch(f"감시 한 바퀴가 {time.time() - state['바퀴']:.0f}초 넘게 안 끝남(어디서: {state.get('자리')})")
            except Exception: _spawn_watch("감시 표시를 못 읽음 + 한 바퀴 멈춤")
            os._exit(3)

def watch():
    import threading
    me = os.getpid(); born = os.path.getmtime(os.path.abspath(__file__))
    state = {"바퀴": time.time(), "자리": "시작"}
    threading.Thread(target=_guard, args=(state, me), daemon=True).start()
    miss = 0
    while True:
        state["바퀴"] = time.time(); state["자리"] = "표시"
        try:
            if os.path.getmtime(os.path.abspath(__file__)) != born: _wlog("코드가 바뀌어 물러남"); return   # 2026-11-30: 프로그램을 새로 넣어도 옛 감시가 옛 작업 목록으로 요청을 「허용되지 않음」 처리한 일 → 파일이 바뀌면 물러나 새 감시가 서게
        except Exception: pass
        try:
            w = json.load(open(WATCH, encoding="utf-8")); miss = 0
            if w.get("pid") != me: return            # 다른 감시가 대신 섰으면 물러남
            os.utime(WATCH, None)
        except Exception:   # 2026-12-01: 다른 쪽이 쓰는 중이라 잠깐 못 읽은 것으로 고리를 끝내지 않음(3번 이어 못 읽으면 물러남)
            miss += 1
            if miss >= 3: _wlog("감시 표시를 3번 이어 못 읽어 물러남"); return
            time.sleep(5); continue
        state["자리"] = "요청 보기"
        try: run(spawn=False)
        except Exception as e: _wlog(f"요청 보기 오류 {type(e).__name__}: {str(e)[:150]}")
        state["자리"] = "애니 표시"
        try:   # 2026-11-30 대표 「평면도는 애니 작업 시 모두 종료」: 작업이 돌거나 기다리는 동안 30초마다 표시를 새로 써서 평면도 쪽이 물러나게 한다(game_check.anime_on)
            busy = any(os.path.exists(LN.running_file(REQ, l)) for l in LN.LANES) or any(f.endswith(".json") and f not in ("진행중.json", "감시중.json") for f in os.listdir(REQ))
            fp = os.path.join(os.path.dirname(CODE), "anime_on.txt")
            if busy: open(fp, "w", encoding="utf-8").write("on " + time.strftime("%Y-%m-%d %H:%M:%S"))
            elif os.path.exists(fp) and not open(fp, encoding="utf-8", errors="ignore").read().startswith(("off", "until:")): open(fp, "w", encoding="utf-8").write("off")
        except Exception: pass
        time.sleep(30)

def _ensure_patrol(stale=PATROL_STALE, now=None):
    """효2(2026-12-02): 순찰(도구\\자원순찰.py 감시 — 상비 공급·배달부·곁줄·감독요약을 다 맡음)이 죽으면 다시 세울 쪽이 없었다.
    10분 대기 처리가 살아있음 표시(기록\\자원순찰_살아있음.txt: 번호, 순찰이 30초마다 고침)를 보고, 오래됐거나 번호가 죽었으면 창 없이 다시 세움."""
    now = time.time() if now is None else now
    script = os.path.join(CODE, "도구", "자원순찰.py")
    if not os.path.exists(script): return "순찰 도구 없음"
    pf = os.path.join(ROOT, "기록", "자원순찰_살아있음.txt")
    try: age = now - os.path.getmtime(pf); pid = int((open(pf, encoding="utf-8").read().strip() or "0"))
    except Exception: age, pid = 1e9, 0
    up = _alive(pid) if pid else False
    if up and age < stale: return "살아 있음"
    py = sys.executable.replace("pythonw.exe", "python.exe")
    subprocess.Popen([py, "-u", script, "감시", "새로"], cwd=CODE, creationflags=FLAGS, close_fds=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    _wlog(f"순찰 다시 세움 — 살아있음 표시 {age:.0f}초 전·번호 {pid} 살아 있음 {up}")
    return "다시 세움"


def run(spawn=True):
    if spawn:
        try: _ensure_watch()
        except Exception: pass
        try: _ensure_patrol()
        except Exception as e: _wlog(f"순찰 확인 오류 {type(e).__name__}: {str(e)[:100]}")
    try: _low_guard()   # 2026-12-01: 낮은 순위 작업 멈춤 표시(게임 검사보다 먼저 — 학습이 「게임 모드」를 켜 두므로)
    except Exception as e: _wlog(f"낮은 순위 지킴이 오류 {type(e).__name__}: {str(e)[:100]}")
    try:
        import sys; sys.path.insert(0, CODE); import game_check
        # 2026-11-30: 게임을 끈 지 오래인데도 대표가 자리에 앉자마자 줄이 멈춤. 게임 감지가 뒤에서 늘 도는 라이엇 실행기(riotclientservices)까지
        # 「대기실」로 쳐서, 키보드만 만져도 게임 중으로 봤기 때문 → 그림 줄은 대전 화면·리그 대기실(leagueclient)·게임모드 표시만 게임으로 본다
        # 2026-11-30 23:13 대표 「내 목적: 게임도 즐기고 업무도 하고(그림 돌리기)」 → D:\\art_train\\게임중에도_그림.txt 가 있으면 게임 중에도 그림 줄을 돌린다(지우면 예전처럼 쉼)
        # 2026-12-01: 이 표시가 있으면 tasklist 를 아예 부르지 않음(게임 중 tasklist 매달림이 27분 멈춤의 자리)
        if os.path.exists(os.path.join(os.path.dirname(REQ), "게임중에도_그림.txt")): pass
        elif game_check.flag_on(): return "게임 중이라 쉼"
        else:
            out = _tasklist()
            if any(('"' + g + '"') in out for g in ("league of legends.exe", "leagueclient.exe", "leagueclientux.exe")): return "게임 중이라 쉼"
    except Exception: pass
    os.makedirs(os.path.join(REQ, "끝"), exist_ok=True); os.makedirs(os.path.join(REQ, "기록"), exist_ok=True)
    # 2026-11-30: 감시와 10분 대기 처리가 같은 초에 들어와 요청 두 개(판24·판25)를 동시에 시작한 일 → 한 번에 하나만 들어오게 잠금
    lock = os.path.join(REQ, "기록", "잠금.lock")
    try:
        if os.path.exists(lock) and time.time() - os.path.getmtime(lock) > 120: os.remove(lock)   # 죽은 잠금은 2분 뒤 치움
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.close(fd)
    except FileExistsError: return "다른 처리가 보는 중"
    except Exception: pass
    try: return _run_locked()
    finally:
        try: os.remove(lock)
        except Exception: pass

def _requests():
    """줄에 선 요청들 [(경로, 이름, 요청)] — 줄 우선순위(lanes.rank: 새치기 주공정 > 공정표 주공정 > 보통 > 보조 > 곁가지) → 「먼저」 → 수정 시각 순.
    2026-12-01: 우선순위 단계를 맨 앞에 둠(예전 「먼저」·수정 시각 규칙은 같은 단계 안에서 그대로)."""
    out = []
    for p in glob.glob(os.path.join(REQ, "*.json")):
        if os.path.basename(p) in ("진행중.json", "감시중.json"): continue   # 2026-11-30: 감시 표시 파일을 요청으로 읽어 「끝」으로 옮기는 바람에 감시가 매번 꺼졌음
        try: j = json.load(open(p, encoding="utf-8"))
        except Exception: j = {}
        try: mt = os.path.getmtime(p)
        except OSError: continue
        n = os.path.basename(p)[:-5]
        out.append(((LN.rank(n, j), 0 if j.get("먼저") else 1, mt), p, n, j))
    out.sort(key=lambda x: x[0])
    return [(p, n, j) for _, p, n, j in out]

def _record(r):
    open(os.path.join(REQ, "기록", "끝난작업.jsonl"), "a", encoding="utf-8").write(json.dumps(r, ensure_ascii=False) + "\n")


def _exit_file(name): return os.path.join(REQ, "줄", "종료_" + name + ".json")


def _wrapped(cmd, xf):
    """자식 명령을 감싸기(이 파일 「감싸기」)로 띄움 — 감싸기가 자식을 창 없이 돌리고 종료 값을 xf 에 씀."""
    return [sys.executable, "-u", os.path.abspath(__file__), "감싸기", xf, "--"] + list(cmd)


def wrap_main(a):
    """감싸기: art_jobs.py 감싸기 <종료파일> -- <명령…> → 자식 종료 값을 그대로 돌려주고 파일로 남김."""
    xf, cmd = a[0], a[2:]
    t0 = time.time()
    # 2026-12-02 긴급(5_레트로입히기_1_03-5): 창 없이(CREATE_NO_WINDOW) 띄우며 출력 통로를 넘기지 않으면 자식이 숨은 새 콘솔에 써서
    # 기록\<일감>.txt 에 자식 출력이 한 줄도 안 남았다(원인 추적 불가). 감싸기의 출력(=일감 기록 파일)을 자식에게 그대로 넘긴다.
    try: out = sys.stdout.fileno() if sys.stdout else None
    except Exception: out = None
    try: rc = subprocess.call(cmd, cwd=CODE, stdout=out, stderr=subprocess.STDOUT if out is not None else None,
                              creationflags=0x08000000 if os.name == "nt" else 0)
    except Exception as e: rc = -1; print(f"감싸기: 시작 못 함 {type(e).__name__} {e}", flush=True)
    try:
        os.makedirs(os.path.dirname(xf), exist_ok=True)
        with open(xf + ".쓰는중", "w", encoding="utf-8") as f: json.dump({"종료값": rc, "초": round(time.time() - t0, 1), "때": time.strftime("%Y-%m-%d %H:%M:%S")}, f)
        os.replace(xf + ".쓰는중", xf)
    except Exception: pass
    print(f"=== 종료 값 {rc}", flush=True)
    return rc


def _exit_code(r):
    """끝난 일의 종료 값(감싸기 파일) — 파일을 읽고 지움. 감싸지 않은 옛 표시는 None, 감쌌는데 파일이 없으면 「없음」(감싸기째 죽음)."""
    xf = r.get("종료파일")
    if not xf: return None
    d = _jl(xf)
    try: os.remove(xf)
    except OSError: pass
    return (d or {}).get("종료값", "없음") if d is not None else "없음"


_RETRIED = []


def _retry_failed(r):
    """정5(2026-12-02): 0 이 아닌 종료 값 → 한도를 기다리지 않고 바로 한 번 다시 넣음(맨 앞), 또 실패면 판단필요. → 새 요청 이름 또는 None."""
    j = dict(r.get("요청") or {}); name = r.get("이름") or ""
    if not name or not j.get("작업"): return None
    if j.get("_실패재시도") or j.get("_재시도"):
        _flag(f"{name}: 다시 돌려도 실패(종료 값 {r.get('종료값')}) — 기록\\{name}.txt 끝부분을 볼 것", name); return None
    j.update({"_실패재시도": 1, "먼저": True}); j.pop("끼어들기", None)
    nn = (name[:60] + "_실패재시도")
    json.dump(j, open(os.path.join(REQ, nn + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
    for p in glob.glob(os.path.join(REQ, "*.json")):   # 이 요청 「뒤에」 서 있던 요청은 재시도도 기다리게(공정 연쇄가 재시도 도중 앞서지 않게)
        if os.path.basename(p) in ("진행중.json", "감시중.json") or p.endswith(nn + ".json"): continue
        jj = _jl(p) or {}
        deps = jj.get("뒤에") or []
        if isinstance(deps, str): deps = [deps]
        if name in deps:
            mt = os.path.getmtime(p); jj["뒤에"] = list(deps) + [nn]
            if isinstance(jj.get("공정"), dict): jj["_재시도함"] = 1   # 앞 단계 재시도는 이미 했음 → 한도 뒤엔 바로 판단필요
            json.dump(jj, open(p, "w", encoding="utf-8"), ensure_ascii=False); os.utime(p, (mt, mt))
    _wlog(f"{name}: 종료 값 {r.get('종료값')} — 바로 한 번 다시 넣음({nn})"); _RETRIED.append(nn)
    return nn


def _finish(lane, r, why=None):
    """그 줄의 끝난 일 정리: 끝난작업.jsonl 한 줄(줄 이름·종료 값 포함)·줄별 끝난 때 표시·그림 프로그램 실패면 다시 세움·그 밖의 실패는 바로 한 번 재시도."""
    if why: r["정리"] = why
    r["줄"] = lane; r["끝난때"] = time.strftime("%Y-%m-%d %H:%M:%S")
    rc = _exit_code(r)
    if rc is not None: r["종료값"] = rc
    r["결과"] = "끊음" if why else ("성공" if rc == 0 else "모름(옛 처리기 표시)" if rc is None else "실패")
    again = _requeue_if_comfy_failed(r)
    if again: r["다시세움"] = again
    elif r["결과"] == "실패":
        nn = _retry_failed(r)
        if nn: r["다시세움"] = nn
        else: r["판단필요"] = True
    _record(r)
    open(os.path.join(REQ, "기록", "끝난때_" + lane + ".txt"), "w", encoding="utf-8").write(r["끝난때"])

def _kill_tree(pid):
    subprocess.run(["taskkill", "/PID", str(int(pid)), "/T", "/F"], capture_output=True, timeout=30, creationflags=0x08000000)

def _settle(lane, cut, why="끼어들기 요청으로 끝냄"):
    """그 줄의 진행 표시를 본다 → 살아 있으면 표시 내용(dict), 끝났으면 정리하고 None. cut: 이 줄에 끼어들기 요청이 있음(또는 주공정 선점)."""
    rf = LN.running_file(REQ, lane)
    if not os.path.exists(rf): return None
    try: r = json.load(open(rf, encoding="utf-8"))
    except Exception: r = {}
    try:
        if _alive(r.get("pid", 0)):
            if cut:   # 「끼어들기」 요청이 있으면 같은 줄의 도는 작업만 끝내고 바로 시작(2026-11-30 규칙 — 다른 줄은 건드리지 않음)
                _kill_tree(r["pid"]); _finish(lane, r, why)
            elif not _hung(r, path=rf): return r
            else:
                _kill_tree(r["pid"]); _finish(lane, r, "학습 오류 뒤 매달린 프로세스를 끝냄")
        else: _finish(lane, r)
    except Exception: pass
    try: os.remove(rf)
    except Exception: pass
    return None

def _run_locked(now=None):
    """줄마다 한 번에 하나, 줄끼리는 동시에(2026-12-01). 그림 → 계산 → 가벼운 차례로 보고 빈 줄마다 하나씩 시작."""
    now = time.time() if now is None else now
    os.makedirs(os.path.join(REQ, "줄"), exist_ok=True)
    reqs = _requests()
    lane_req = [(p, n, j, LN.lane_of(j)) for p, n, j in reqs]
    cut = {l: any(bool(j.get("끼어들기")) for _, _, j, ln in lane_req if ln[0] == l) for l in LN.LANES}
    # 2026-12-01 선점: 지금 돌 수 있는 주공정 요청이 있는 줄에서 보조(상비_)가 돌면 끝냄 → 상비 공급이 「끼어들기」 기록을 보고 0_ 로 되돌림(painter 는 그린 장을 건너뜀)
    pending = {n for _, n, _, _ in lane_req}
    run0 = {l: _jl(LN.running_file(REQ, l)) for l in LN.LANES}
    run_names = {r.get("이름") for r in run0.values() if r}
    main_ready = {l: [n for _, n, j, ln in lane_req if ln[0] == l and LN.is_main(n, j) and _ready(j) and LN.prereq(j, ROOT)[0]
                      and not LN.deps_waiting(j, pending - {n}, run_names)] for l in LN.LANES}
    why_cut = {}; _interrupt_after = []
    for l in LN.LANES:
        r = run0[l]
        if not cut[l] and r and main_ready[l] and LN.is_aux(r.get("이름"), r.get("요청")) and _alive(r.get("pid", 0)):
            cut[l] = True; why_cut[l] = f"주공정 선점(끼어들기)으로 끝냄 — {main_ready[l][0]}"
            if l == "그림" and LN.lane_of(r.get("요청"))[2]: _interrupt_after.append(l)
            _wlog(f"{l} 줄 보조 일감 {r.get('이름')} 을 주공정 {main_ready[l][0]} 에 양보(끝내고 상비 줄로 되돌림)")
    _RETRIED.clear()
    live = {l: _settle(l, cut[l], why_cut.get(l, "끼어들기 요청으로 끝냄")) for l in LN.LANES}
    if _RETRIED:   # 방금 끝난 일의 실패 재시도를 넣었으면(그 요청 「뒤에」 칸도 고침) 줄을 다시 읽어 이번 바퀴에 바로 반영
        reqs = _requests(); lane_req = [(p, n, j, LN.lane_of(j)) for p, n, j in reqs]; pending = {n for _, n, _, _ in lane_req}
    if _interrupt_after: _comfy_interrupt()   # 끝낸 보조 painter 가 그림 프로그램에 넘긴 한 장도 멈춤
    blocked_3060 = False; said = []
    side, side_why = LN.side_lane(SIDE, now, _alive)   # 곁줄이 3060 으로 그리는 중이면 그림 줄이 3060 을 쓰는 중으로 봄
    if side and any(LN.lane_of(j)[2] for _, n, j, ln in lane_req if n in main_ready["그림"]):
        said.append("곁줄:" + _preempt_side(side, main_ready["그림"][0])); side, side_why = None, "곁줄 선점으로 끝냄"
    if not side and "갱신 없음" in side_why: said.append("곁줄:" + side_why)   # 죽은 곁줄 표시를 무시한 사실은 기록에 남김
    for lane in LN.LANES:
        if live[lane]: said.append(f"{lane}:진행 중"); continue
        waiting = _others_waiting(lane)
        result = "없음"
        for p, name, j, need in lane_req:
            if need[0] != lane: continue
            if _is_low(j) and (waiting or _idle_since(lane) < IDLE_WAIT): continue   # 2026-12-01: 낮은 순위는 그 줄이 비고 3분 지난 뒤에만
            okp, whyp = LN.prereq(j, ROOT)
            if not okp:   # 2026-12-01 공정표: 앞 단계 결과가 생길 때까지 기다림(이른 실행 「그릴 컷 0」 막기) — 줄 안 다음 요청(보조 포함)은 그대로 돎
                _stall(p, name, j, pending, {r.get("이름") for r in live.values() if r}, now); continue
            if not _ready(j): continue   # 다시 세운 요청: 그림 프로그램이 뜰 때까지(최대 10분) 기다림
            running_names = {r.get("이름") for r in live.values() if r}
            if LN.deps_waiting(j, pending - {name}, running_names): continue
            if side and lane == "그림" and need[2]:
                result = f"기다림({name}: {side_why})"; break   # 줄 안 순서를 지킴 — 곁줄이 끝나면(또는 120초 갱신 없음) 바로 시작
            others = [_budget(l, r) for l, r in live.items() if r] + ([LN.side_budget(side, now)] if side else [])
            ok, why = LN.fits(lane, need, others, now, blocked_3060=blocked_3060)
            if not ok:
                if lane == "그림" and need[2]: blocked_3060 = blocked_3060 or "3060" in why
                result = f"기다림({name}: {why})"; break   # 줄 안 순서를 지킴 — 뒤 요청이 앞질러 가지 않음
            cmd = _cmd(j)
            shutil.move(p, os.path.join(REQ, "끝", os.path.basename(p)))
            pending.discard(name)
            if not cmd:   # 2026-12-02 정12: 예전엔 기록 한 줄뿐이라 지시가 조용히 사라짐 → 끝난작업(거부)·판단필요에 올림
                why_r = _reject(j)
                open(os.path.join(REQ, "기록", name + ".txt"), "a", encoding="utf-8").write(f"허용되지 않은 요청이라 실행 안 함(거부): {why_r}\n")
                _record({"이름": name, "요청": j, "줄": lane, "끝난때": time.strftime("%Y-%m-%d %H:%M:%S"), "결과": "거부", "정리": why_r})
                _flag(f"요청 거부 {name}: {why_r}", name); continue
            lf = open(os.path.join(REQ, "기록", name + ".txt"), "a", encoding="utf-8")
            lf.write(f"=== {time.strftime('%Y-%m-%d %H:%M:%S')} 시작({lane} 줄, {why}) {j}\n"); lf.flush()
            xf = _exit_file(name)
            try: os.remove(xf)
            except OSError: pass
            pr = _popen(_wrapped(cmd, xf), lf, lane)   # 2026-12-02 정5: 감싸기가 자식의 종료 값을 파일로 남김(처리기는 매번 다른 프로세스라 직접 못 받음)
            rec = {"이름": name, "요청": j, "pid": pr.pid, "시작": time.strftime("%Y-%m-%d %H:%M:%S"), "줄": lane,
                   "메모리": need[1], "3060": need[2], "시작초": now, "종료파일": xf}
            json.dump(rec, open(LN.running_file(REQ, lane), "w", encoding="utf-8"), ensure_ascii=False)
            live[lane] = rec; result = "시작 " + name
            break
        said.append(f"{lane}:{result}")
    return " · ".join(said)

def _jl(p):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return None


def _comfy_interrupt():
    """선점으로 painter 를 끝내도 그림 프로그램(따로 도는 서버)은 받은 한 장을 마저 그림 → 멈춤 신호로 바로 비움(3초 한도, 실패해도 넘어감)."""
    try:
        import urllib.request
        urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8188/interrupt", data=b"{}", headers={"Content-Type": "application/json"}), timeout=3).read()
        return True
    except Exception: return False

def _preempt_side(side, main_name):
    r"""곁줄(상비 painter)을 주공정에 양보: 곁줄 잠금을 잡고 자식까지 창 없이 끝내고, 그 요청을 상비요청\0_<이름>.json 으로 되돌리고 표시를 지움.
    painter 는 이미 그린 장(결과\<회차>\완성\<id>.png)을 건너뛰고, 그리던 한 장은 임시 폴더(_그리는중)에만 있어 완성 파일이 깨지지 않음."""
    try:
        SIDE_LOCK = os.path.join(os.path.dirname(SIDE), "곁줄.lock")   # 곁줄.py 와 같은 잠금 — 곁줄 판정과 겹치지 않게
        if os.path.exists(SIDE_LOCK) and time.time() - os.path.getmtime(SIDE_LOCK) > 120: os.remove(SIDE_LOCK)
        fd = os.open(SIDE_LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, str(os.getpid()).encode()); os.close(fd)
    except Exception: return "곁줄 판정이 도는 중 — 다음 바퀴에 양보"
    try:
        n = str(side.get("이름") or "")
        if side.get("pid"): _kill_tree(side["pid"]); _comfy_interrupt()
        sb = os.path.dirname(SIDE); src = os.path.join(sb, "곁줄중", n + ".json")
        base = n[3:] if n.startswith("상비_") else n
        if os.path.exists(src):
            j = _jl(src) or {}; j["_되돌림"] = int(j.get("_되돌림", 0)) + 1
            json.dump(j, open(os.path.join(sb, "0_" + base + ".json"), "w", encoding="utf-8"), ensure_ascii=False); os.remove(src)
        try: os.remove(SIDE)
        except OSError: pass
        _wlog(f"곁줄 {n} 을 주공정 {main_name} 에 양보 — 끝내고 상비요청\\0_{base}.json 으로 되돌림")
        return f"곁줄 {n} 선점(되돌림 0_{base})"
    finally:
        try: os.remove(os.path.join(os.path.dirname(SIDE), "곁줄.lock"))
        except OSError: pass


def _flag(msg, name):
    """감독요약 「판단필요」에 올릴 것(자원순찰이 감독요약.json 을 쓸 때 이 파일을 합침). 같은 요청은 한 번만."""
    JUDGE = os.path.join(ROOT, "기록", "공정_판단필요.json")
    try: d = json.load(open(JUDGE, encoding="utf-8"))
    except Exception: d = {"항목": []}
    if any(x.get("요청") == name for x in d["항목"]): return
    d["항목"].append({"때": time.strftime("%Y-%m-%d %H:%M:%S"), "요청": name, "글": msg[:160]}); d["항목"] = d["항목"][-30:]
    os.makedirs(os.path.dirname(JUDGE), exist_ok=True); json.dump(d, open(JUDGE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    _wlog("판단필요: " + msg)

def _stall(p, name, j, pending, running_names, now):
    """공정표 요청이 「준비됨」을 못 채운 채 앞 단계 요청이 끝났으면: 한도(공정.한도초) 지나 앞 요청을 한 번 다시 넣고, 그래도 안 되면 판단필요.
    (연쇄가 다음 점검까지 조용히 서지 않게 — 2026-12-01)"""
    g = j.get("공정")
    if not isinstance(g, dict) or LN.deps_waiting(j, pending - {name}, running_names): return
    mt = os.path.getmtime(p)
    def save():
        json.dump(j, open(p, "w", encoding="utf-8"), ensure_ascii=False); os.utime(p, (mt, mt))   # 줄 순서(수정 시각)를 지킴
    if not j.get("_앞끝때"): j["_앞끝때"] = now; save(); return
    if now - float(j["_앞끝때"]) < float(g.get("한도초") or 3600): return
    prev = g.get("앞요청") or {}
    if prev.get("본문") and not j.get("_재시도함"):
        nn = str(prev.get("이름") or name + "_앞") + "_재시도"
        json.dump(dict(prev["본문"], 공정=dict(prev["본문"].get("공정") or {}, 재시도=1)), open(os.path.join(REQ, nn + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
        j["_재시도함"] = 1; j["_앞끝때"] = None; j["뒤에"] = [nn]; save()
        _wlog(f"{name}: 앞 단계 결과가 {int(now - mt)}초째 없음 — 앞 요청을 한 번 다시 넣음({nn})"); return
    if not j.get("_판단올림"):
        j["_판단올림"] = 1; save()
        _flag(f"공정 {g.get('조각')} {g.get('단계')}: 앞 단계 결과가 안 생김(재시도 {'함' if j.get('_재시도함') else '없음'}) — {LN.prereq(j, ROOT)[1]}", name)

def _budget(lane, r):
    """도는 일의 예산. 옛 처리기가 쓴 표시(예산 칸 없음)는 요청 종류로 표를 찾아 메우고, 시작 시각을 모르면 막 시작한 것으로 봄(안전 쪽)."""
    _, ram, v = LN.lane_of(r.get("요청"))
    return {"줄": lane, "메모리": r.get("메모리", ram), "3060": r.get("3060", v), "시작초": r.get("시작초", time.time())}

def _popen(cmd, lf, lane):
    return subprocess.Popen(cmd, cwd=CODE, stdout=lf, stderr=subprocess.STDOUT, creationflags=LN.lane_flags(lane, FLAGS), close_fds=True,
                            env=LN.lane_env(lane, dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")))

RETRY_WAIT = 600     # 다시 세운 요청이 그림 프로그램을 기다리는 최대 초(넘으면 그냥 시작 — 자식이 스스로 켬)

def _log_tail(name, n=4000):
    p = os.path.join(REQ, "기록", name + ".txt")
    try:
        with open(p, "rb") as f:
            f.seek(0, 2); z = f.tell(); f.seek(max(0, z - n)); return f.read().decode("utf-8", "replace")
    except Exception: return ""

def _requeue_if_comfy_failed(r):
    """끝난 요청 기록 끝에 「그림생성 프로그램이 켜지지 않았습니다」가 있고 아직 다시 세운 적이 없으면, 요청을 한 번 다시 넣는다(맨 앞, 그림 프로그램이 뜬 뒤 시작).
    → 새 요청 파일 이름(없으면 None)."""
    j = dict(r.get("요청") or {}); name = r.get("이름") or ""
    if not name or j.get("_재시도") or COMFY_FAIL not in _log_tail(name): return None
    j.update({"_재시도": 1, "_다시때": time.time() + 30, "먼저": True})
    nn = name + "_재시도"
    json.dump(j, open(os.path.join(REQ, nn + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
    _wlog(f"{name}: 그림 프로그램이 안 켜져 끝남 — {nn} 로 한 번 다시 세움(그림 프로그램이 뜬 뒤 시작)")
    return nn

def _ready(j, now=None, up=None):
    """요청을 지금 시작해도 되나. 다시 세운 요청은 「_다시때」가 지나고, 그림 프로그램이 대답하거나 RETRY_WAIT 가 지나야 시작."""
    t = j.get("_다시때")
    if not t: return True
    now = time.time() if now is None else now
    if now < t: return False
    if now - t > RETRY_WAIT: return True
    return _comfy_up() if up is None else up

def self_test():
    """그림 프로그램·윈도 없이: 다시 세우기·기다림 판단·멈춘 감시 다시 세우기 판단·tasklist 한도."""
    import tempfile
    global REQ, RUNNING, WATCH, WLOG, SIDE, ROOT
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    d = tempfile.mkdtemp(prefix="aj_"); old = (REQ, RUNNING, WATCH, WLOG, SIDE); old_root = ROOT; ROOT = d
    REQ = d; RUNNING = os.path.join(d, "진행중.json"); WATCH = os.path.join(d, "감시중.json"); WLOG = os.path.join(d, "기록", "감시_기록.txt")
    SIDE = os.path.join(d, "_상비요청", LN.SIDE_NAME)
    try:
        os.makedirs(os.path.join(d, "기록"))
        open(os.path.join(d, "기록", "s01L확인.txt"), "w", encoding="utf-8").write("=== 시작\n  그림생성 프로그램이 켜지지 않았습니다. 기록: x\n")
        nn = _requeue_if_comfy_failed({"이름": "s01L확인", "요청": {"작업": "큐원", "회차": "s01L확인_화그림"}})
        j = json.load(open(os.path.join(d, nn + ".json"), encoding="utf-8")) if nn else {}
        must(nn == "s01L확인_재시도" and j.get("_재시도") == 1 and j.get("먼저") and j.get("작업") == "큐원", "그림 프로그램이 안 켜져 끝난 요청은 한 번 다시 세움(맨 앞)")
        open(os.path.join(d, "기록", "s01L확인_재시도.txt"), "w", encoding="utf-8").write("그림생성 프로그램이 켜지지 않았습니다.\n")
        must(_requeue_if_comfy_failed({"이름": "s01L확인_재시도", "요청": j}) is None, "다시 세운 요청이 또 실패하면 더 세우지 않음(무한 반복 막기)")
        open(os.path.join(d, "기록", "보통.txt"), "w", encoding="utf-8").write("끝\n")
        must(_requeue_if_comfy_failed({"이름": "보통", "요청": {"작업": "그리기"}}) is None, "다른 까닭으로 끝난 요청은 다시 안 세움")
        t = j["_다시때"]
        must(not _ready(j, t - 1, True) and not _ready(j, t + 5, False) and _ready(j, t + 5, True) and _ready(j, t + RETRY_WAIT + 1, False) and _ready({"작업": "그리기"}),
             "다시 세운 요청: 그림 프로그램이 뜰 때 시작, 10분 넘으면 그냥 시작, 보통 요청은 바로")
        must(not _alive(0) and not _alive(99999999) and _alive(os.getpid()), "살아 있음 판단(바깥 프로그램 없이)")
        spawned = []
        g = globals(); sp0 = g["_spawn_watch"]; g["_spawn_watch"] = lambda why="": spawned.append(why) or 1
        try:
            json.dump({"pid": os.getpid()}, open(WATCH, "w", encoding="utf-8"))
            must(_ensure_watch() == "살아 있음" and not spawned, "감시가 살아 있고 갱신이 2분 안이면 그대로")
            os.utime(WATCH, (time.time() - 300, time.time() - 300))
            k0 = g["_kill"]; g["_kill"] = lambda pid: True
            try: must(_ensure_watch() == "새로 세움" and spawned, "감시가 살아 있어도 2분 넘게 갱신이 없으면 끝내고 새로 세움(27분 멈춤 재발 막기)")
            finally: g["_kill"] = k0
        finally: g["_spawn_watch"] = sp0
        import inspect
        src = inspect.getsource(run) + inspect.getsource(_run_locked)
        must('subprocess.run(["tasklist"' not in src, "감시 고리 안 tasklist 는 모두 한도 있는 _tasklist 로")
        must(src.index("게임중에도_그림.txt") < src.index("_tasklist()"), "「게임중에도_그림」 표시가 있으면 tasklist 를 부르기 전에 넘어감")
        must("_guard" in inspect.getsource(watch) and LOOP_MAX <= 120, "감시 한 바퀴 지킴이(2분)")
        # 낮은 순위 작업(2026-12-01)
        os.makedirs(os.path.join(d, "기록"), exist_ok=True)
        jp = lambda n, j: json.dump(j, open(os.path.join(d, n + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
        for f_ in glob.glob(os.path.join(d, "*.json")): os.remove(f_)   # 앞 시험이 남긴 요청 파일 치움
        jp("a_밤", {"작업": "인물학습밤", "인물": "sae"})
        must(not _others_waiting(), "낮은 순위만 있으면 기다리는 다른 요청 없음")
        jp("b_그림", {"작업": "그리기", "회차": "고정시험"})
        must(_others_waiting() and _is_low({"작업": "인물비교밤"}) and not _is_low({"작업": "그리기"}), "그리기 요청이 있으면 다른 요청이 기다리는 것")
        open(os.path.join(d, "기록", "끝난작업.jsonl"), "w").write("x\n")
        must(_idle_since() < IDLE_WAIT, "방금 끝났으면 줄이 비었다고 보지 않음(3분)")
        must(_cmd({"작업": "인물학습밤", "인물": "sae"})[-3:] == ["char_night.py", "학습", "sae"] or _cmd({"작업": "인물학습밤", "인물": "sae"})[-2:] == ["학습", "sae"], "인물학습밤은 허용 목록에 있음")
        must(_cmd({"작업": "인물학습밤", "인물": "../x"}) is None, "인물 이름 검사(경로 글자 거부)")
        src_ = inspect.getsource(run)
        must(src_.index("_low_guard()") < src_.index("game_check"), "멈춤 요청은 게임 검사보다 먼저 봄(학습 중에도 그리기 요청을 놓치지 않음)")
        # 2026-12-02 뿌리 고침: 단독 그리기 거절 · 큐원 요청은 주문서점검(공정·허용목록) 통과해야
        gk = g["_gate"]; ART_ = globals()["ART"]
        try:
            must(_cmd({"작업": "그리기", "회차": "고정시험"}) is None and "단독 그리기" in _reject({"작업": "그리기", "회차": "고정시험"}), "「그리기」 단독 요청은 거절(까닭 남김)")
            must(_cmd({"작업": "회차", "회차": "x"}) is None and _cmd({"작업": "첫시험"}) is None, "자체 모델 단독 회차·첫시험도 거절")
            must(_cmd({"작업": "실행", "파일": "집그리기"}) is None and "단독 그리기 도구" in _reject({"작업": "실행", "파일": "집그리기"}), "단독 그리기 도구(집그리기) 거절")
            os.makedirs(os.path.join(d, "주문"), exist_ok=True); globals()["ART"] = d
            must("주문서 없음" in _reject({"작업": "큐원", "회차": "없는회차"}), "주문서가 없는 큐원 요청은 거절")
            json.dump([{"id": "p1", "종류": "소품설정"}], open(os.path.join(d, "주문", "옛판.json"), "w", encoding="utf-8"))
            must("큐원 4걸음 아님" in _reject({"작업": "큐원", "회차": "옛판"}), "큐원 모양이 아닌 주문은 주문서점검에서 막힘")
        finally: globals()["ART"] = ART_
        ok = lane_test(must, d) and ok
    finally: REQ, RUNNING, WATCH, WLOG, SIDE = old; ROOT = old_root
    print("자체 검사", "통과" if ok else "실패")
    return ok

def lane_test(must, d):
    """2026-12-01 줄 나눔 흉내(임시 폴더·가짜 프로세스·가짜 측정 — 대표 컴퓨터의 도는 처리기·그래픽 카드를 건드리지 않음)."""
    import shutil as _sh
    g = globals(); keep = {k: g[k] for k in ("_alive", "_kill_tree", "_popen", "_hung", "_idle_since", "_cmd", "_comfy_interrupt", "_gate")}
    g["_gate"] = lambda j: ""   # 줄 나눔 흉내는 옛 요청 모양(그리기)을 그대로 씀 — 문 막기는 self_test 의 gate 시험에서 따로 잼
    # 2026-12-02 긴급(5_영상째11_8_03-4a1): 선점 흉내가 진짜 _comfy_interrupt 를 불러 실제 그림 프로그램(127.0.0.1:8188)에 /interrupt 를 보냈음
    # → 자체검사를 돌릴 때마다 그리던 작업(영상째 03-4, 09:16:13·09:44:50)이 멈춤. 흉내 안에서는 가짜 멈춤으로 바꾸고 부른 횟수만 셈.
    g["_comfy_interrupt"] = lambda: (st["멈춤"].append(1), True)[1]
    g["_cmd"] = lambda j, _c=keep["_cmd"]: (["가짜", j.get("파일")] if j.get("작업") == "실행" else _c(j))   # 도구 폴더가 없는 시험 상자에서도
    lk = (LN.free_ram_mb, LN.free_3060_mb)
    st = {"산": set(), "죽임": [], "띄움": [], "pid": 5000, "램": 30000, "3060": 11000, "쉼": 1e9, "rc": 0, "멈춤": []}
    class P_:
        def __init__(s_, cmd, lane):
            st["pid"] += 1; s_.pid = st["pid"]; st["산"].add(s_.pid); st["띄움"].append((lane, cmd, LN.lane_env(lane, {})))
            if len(cmd) > 5 and cmd[3] == "감싸기":   # 가짜 감싸기: 끝날 때 남길 종료 값을 미리 씀(st["rc"])
                json.dump({"종료값": st["rc"]}, open(cmd[4], "w", encoding="utf-8"))
    g["_alive"] = lambda pid: int(pid or 0) in st["산"]
    g["_kill_tree"] = lambda pid: (st["죽임"].append(int(pid)), st["산"].discard(int(pid)))
    g["_popen"] = lambda cmd, lf, lane: P_(cmd, lane)
    g["_hung"] = lambda r, stale=600, path=None: False
    g["_idle_since"] = lambda lane="그림": st["쉼"]
    LN.free_ram_mb = lambda: st["램"]; LN.free_3060_mb = lambda: st["3060"]
    ok = True
    def chk(c, m):
        nonlocal ok; must(c, "[줄] " + m); ok = ok and bool(c)
    t0 = [time.time() - 10000]
    def put(name, j, dt=1):
        fp = os.path.join(REQ, name + ".json"); json.dump(j, open(fp, "w", encoding="utf-8"), ensure_ascii=False)
        t0[0] += dt; os.utime(fp, (t0[0], t0[0]))
    def reset():
        for f in glob.glob(os.path.join(REQ, "*.json")): os.remove(f)
        _sh.rmtree(os.path.join(REQ, "줄"), ignore_errors=True); _sh.rmtree(os.path.join(REQ, "끝"), ignore_errors=True)
        os.makedirs(os.path.join(REQ, "끝"), exist_ok=True)
        st["산"].clear(); st["죽임"].clear(); st["띄움"].clear(); st.update(램=30000, **{"3060": 11000}, 쉼=1e9, rc=0)
    def running(lane):
        try: return json.load(open(LN.running_file(REQ, lane), encoding="utf-8")).get("이름")
        except Exception: return None
    SET = {"작업": "실행", "파일": "세트찍기"}; BONE = {"작업": "실행", "파일": "뼈대시험"}
    try:
        reset(); put("a그리기", {"작업": "그리기", "회차": "고정시험"}); put("b세트", SET); put("c뼈대", BONE); put("d받기", {"작업": "본즈시드받기"})
        out = _run_locked()
        chk(running("그림") == "a그리기" and running("계산") == "b세트" and running("가벼운") == "d받기", f"그리기·세트찍기·받기가 한 번에 세 줄로 시작({out})")
        chk(os.path.exists(os.path.join(REQ, "c뼈대.json")), "같은 계산 줄의 둘째(뼈대시험)는 기다림 — 같은 자원은 하나씩")
        env = {l: e for l, _, e in st["띄움"]}
        chk(env["계산"].get("CUDA_VISIBLE_DEVICES") == "" and env["가벼운"].get("CUDA_VISIBLE_DEVICES") == "" and "CUDA_VISIBLE_DEVICES" not in env["그림"],
            "계산·가벼운 줄 자식에게는 계산 장치(3060·1050)를 숨김, 그림 줄은 그대로")
        chk(os.path.exists(os.path.join(REQ, "진행중.json")), "그림 줄 진행 표시는 예전 이름(진행중.json) — 관제창·배달부·상비 공급 그대로")
        b = json.load(open(LN.running_file(REQ, "계산"), encoding="utf-8"))["pid"]; st["산"].discard(b)
        out = _run_locked()
        chk(running("계산") == "c뼈대" and running("그림") == "a그리기", f"세트찍기가 끝나면 다음 계산 일이 그림 줄과 상관없이 시작({out})")
        chk(any('"줄": "계산"' in x for x in open(os.path.join(REQ, "기록", "끝난작업.jsonl"), encoding="utf-8")), "끝난작업.jsonl 에 줄 이름이 남음")

        reset(); put("a학습", {"작업": "학습"}); _run_locked(); put("b세트", SET)
        out = _run_locked()
        chk(running("그림") == "a학습" and running("계산") is None and "3060 예산" in out, f"학습(3060 11.7GB) 중에는 블렌더(EEVEE 1.5GB)를 안 띄움({out})")

        reset(); put("a그리기", {"작업": "그리기"}); _run_locked(); st["램"] = 9000; put("b세트", SET)
        out = _run_locked()
        chk(running("계산") is None and "메모리" in out, f"본체 메모리가 모자라면(남음 9GB − 여유 4GB < 8GB+막 시작한 6GB) 기다림({out})")
        st["램"] = 30000; st["3060"] = 1200
        out = _run_locked()
        chk(running("계산") is None and "실제 남음" in out, f"그림 줄이 돌 때 3060 실제 남은 양이 모자라면 기다림({out})")
        st["3060"] = 4000; out = _run_locked()
        chk(running("계산") == "b세트", f"남은 양이 넉넉해지면 시작({out})")

        reset(); st["램"] = 100   # 혼자 도는 일은 예전처럼 재지 않음
        put("a학습", {"작업": "학습"}); out = _run_locked()
        chk(running("그림") == "a학습", f"다른 줄이 비어 있으면 측정 없이 시작(기존 동작 유지)({out})")

        reset(); put("a세트", SET); _run_locked(); put("b학습", {"작업": "학습"}); put("c그리기", {"작업": "그리기"})
        out = _run_locked()
        chk(running("그림") is None and os.path.exists(os.path.join(REQ, "c그리기.json")), f"그림 줄 맨 앞(학습)이 막히면 뒤 요청(그리기)이 앞지르지 않음 — 수정 시각 순 유지({out})")
        put("d뼈대", BONE)
        a_ = json.load(open(LN.running_file(REQ, "계산"), encoding="utf-8"))["pid"]; st["산"].discard(a_)
        out = _run_locked()
        chk(running("그림") == "b학습" and running("계산") is None, f"세트가 끝나면 그림 줄이 먼저 3060 을 잡고, 다음 블렌더는 양보({out})")

        reset(); st["쉼"] = 1e9; put("a밤", {"작업": "인물학습밤", "인물": "sae"}); put("b세트", SET)
        chk(not _others_waiting("그림") and _others_waiting("계산"), "블렌더 요청은 그림 줄의 「다른 요청」으로 세지 않음")
        out = _run_locked()
        chk(running("그림") == "a밤", f"블렌더 요청이 있어도 밤 학습(낮은 순위)은 그림 줄이 비었으면 돎({out})")
        reset(); put("a밤", {"작업": "인물학습밤", "인물": "sae"}); put("b그리기", {"작업": "그리기"})
        out = _run_locked()
        chk(running("그림") == "b그리기", f"그리기가 있으면 밤 학습은 그대로 뒤로({out})")
        reset(); st["쉼"] = 10; put("a밤", {"작업": "인물학습밤", "인물": "sae"}); out = _run_locked()
        chk(running("그림") is None, f"그림 줄이 끝난 지 3분 안이면 밤 학습 안 시작({out})")

        reset(); st["쉼"] = 1e9; put("a그리기", {"작업": "그리기"}); put("b세트", SET); _run_locked()
        gp = json.load(open(RUNNING, encoding="utf-8"))["pid"]
        put("c뼈대", dict(BONE, 끼어들기=True)); out = _run_locked()
        chk(gp in st["산"] and running("계산") == "c뼈대" and len(st["죽임"]) == 1, f"끼어들기는 같은 줄(계산) 일만 끝냄 — 그리기는 그대로({out})")
        put("z먼저", dict(BONE, 먼저=True)); put("y보통", SET)
        chk([n for _, n, _ in _requests()][:1] == ["z먼저"], "「먼저」 요청이 줄 맨 앞(기존 규칙)")

        reset(); put("a그리기", {"작업": "그리기"}); put("b세트", dict(SET, 뒤에=["a그리기"]))
        out = _run_locked()
        chk(running("그림") == "a그리기" and running("계산") is None, f"「뒤에」: 앞 요청이 도는 동안 기다림({out})")
        st["산"].clear(); out = _run_locked()
        chk(running("계산") == "b세트", f"앞 요청이 끝나면 시작({out})")

        reset()
        json.dump({"이름": "옛학습", "요청": {"작업": "학습"}, "pid": 4242}, open(RUNNING, "w", encoding="utf-8"), ensure_ascii=False); st["산"].add(4242)
        put("b세트", SET); out = _run_locked()
        chk(running("계산") is None and running("그림") == "옛학습", f"옛 처리기가 쓴 진행 표시(예산 칸 없음)도 표로 예산을 메워 지킴({out})")

        # 2026-12-01 곁줄 인지: 곁줄이 3060 으로 그리는 동안 그림 줄에 새 일을 안 띄움 · 죽은 표시(120초 갱신 없음·pid 끝)는 무시
        reset(); os.makedirs(os.path.dirname(SIDE), exist_ok=True)
        json.dump({"이름": "상비_표정", "pid": 7777, "시작초": time.time()}, open(SIDE, "w", encoding="utf-8"), ensure_ascii=False); st["산"].add(7777)
        put("a그리기", {"작업": "그리기"}); out = _run_locked()
        chk(running("그림") is None and os.path.exists(os.path.join(REQ, "a그리기.json")) and "곁줄" in out, f"곁줄이 그리는 중이면 그림 줄에 새 그리기를 안 띄움({out})")
        put("b세트", SET); st["3060"] = 1200; out = _run_locked()
        chk(running("계산") is None and "실제 남음" in out, f"곁줄은 계산 줄 예산에 그림 줄 그리기로 들어감(3060 실제 남은 양 검사)({out})")
        st["3060"] = 11000
        os.utime(SIDE, (time.time() - LN.SIDE_STALE - 5,) * 2); out = _run_locked()
        chk(running("그림") is None and "painter 살아 있음" in out, f"효5: 표시 갱신이 120초 넘게 없어도 painter 가 살아 있으면 겹쳐 그리지 않음({out})")
        json.dump({"이름": "상비_표정", "pid": 7777, "시작초": time.time() - LN.SIDE_MAX - 5}, open(SIDE, "w", encoding="utf-8"), ensure_ascii=False)
        os.utime(SIDE, (time.time() - LN.SIDE_STALE - 5,) * 2); out = _run_locked()
        chk(running("그림") == "a그리기" and "갱신 없음" in out, f"갱신 없음 + 시작 뒤 3시간 넘음(매달림)이면 무시하고 그림 줄 시작 — 갇히지 않음({out})")
        reset(); json.dump({"이름": "상비_표정", "pid": 7777}, open(SIDE, "w", encoding="utf-8"), ensure_ascii=False)
        put("a그리기", {"작업": "그리기"}); out = _run_locked()
        chk(running("그림") == "a그리기", f"곁줄 표시가 새것이어도 painter 가 끝났으면(pid 없음) 무시({out})")
        reset(); json.dump({"이름": "상비_표정", "pid": 7777}, open(SIDE, "w", encoding="utf-8"), ensure_ascii=False); st["산"].add(7777)
        put("a받기", {"작업": "본즈시드받기"}); out = _run_locked()
        chk(running("가벼운") == "a받기", f"곁줄이 돌아도 3060 을 안 쓰는 받기 줄은 그대로 시작({out})")
        os.remove(SIDE)

        # 2026-12-01 공정표·선점: 빈틈에 보조 투입 → 주공정이 준비되면 보조를 선점 · 새치기 주공정이 공정표보다 먼저 · 곁줄 선점 · 실패 재시도→판단필요
        def endrec():
            try: return [json.loads(x) for x in open(os.path.join(REQ, "기록", "끝난작업.jsonl"), encoding="utf-8").read().splitlines() if x.startswith("{")]
            except Exception: return []
        GATE = {"작업": "실행", "파일": "컷그리기요청", "인자": ["시작"], "준비됨": [{"파일": "뼈대/시험기록.json", "칸": "전체"}], "공정": {"조각": "03", "단계": "그리기"}}
        reset(); _sh.rmtree(os.path.join(d, "뼈대"), ignore_errors=True)
        put("5_공정03_3그리기", GATE); put("상비_표정", {"작업": "그리기", "회차": "상비1201_표정"}); out = _run_locked()
        chk(running("그림") == "상비_표정" and os.path.exists(os.path.join(REQ, "5_공정03_3그리기.json")), f"빈틈에 보조 투입: 공정표 그리기가 준비 안 됨 → 상비 일감이 그 사이 돎({out})")
        sp = json.load(open(RUNNING, encoding="utf-8"))["pid"]
        os.makedirs(os.path.join(d, "뼈대"), exist_ok=True); json.dump({"전체": {"컷": []}}, open(os.path.join(d, "뼈대", "시험기록.json"), "w", encoding="utf-8"))
        out = _run_locked(); er = endrec()
        chk(sp in st["죽임"] and running("그림") == "5_공정03_3그리기" and er and er[-1]["이름"] == "상비_표정" and "끼어들기" in er[-1].get("정리", ""),
            f"주공정 새치기: 준비되면 도는 보조를 끝내고(자식까지) 주공정 시작 · 「끼어들기」 기록 → 상비 공급이 0_ 로 되돌림({out})")
        import standby_feed as SF
        PS = SF.paths(os.path.dirname(REQ)); PS = dict(PS, req=REQ, done=os.path.join(REQ, "기록", "끝난작업.jsonl"), sb=os.path.join(d, "_상비요청"),
                                                     state=os.path.join(d, "_상비요청", "상태.json"), log=os.path.join(d, "_상비요청", "기록.txt"))
        os.makedirs(PS["sb"], exist_ok=True)
        chk(SF.requeue_cut(PS) >= 1 and os.path.exists(os.path.join(PS["sb"], "0_표정.json")), "선점된 보조 일감은 상비 줄 맨 앞(0_표정)으로 되돌아가 나중에 이어 돎")
        reset(); put("5_공정04_3그리기", {"작업": "실행", "파일": "컷그리기요청", "인자": ["시작", "--컷", "04-1"], "공정": {"조각": "04", "단계": "그리기"}})
        put("9_컷그리기판정_x_1", {"작업": "실행", "파일": "컷그리기요청", "인자": ["판정", "x", "1"]}); out = _run_locked()
        chk(running("그림") == "9_컷그리기판정_x_1", f"새치기 주공정(공정 도중 생긴 판정·다시 그리기)이 공정표 순서 요청보다 먼저({out})")
        reset(); os.makedirs(os.path.join(os.path.dirname(SIDE), "곁줄중"), exist_ok=True)
        json.dump({"이름": "상비_눈입", "pid": 7777, "시작초": time.time()}, open(SIDE, "w", encoding="utf-8"), ensure_ascii=False); st["산"].add(7777)
        json.dump({"작업": "그리기", "회차": "상비_눈입판"}, open(os.path.join(os.path.dirname(SIDE), "곁줄중", "상비_눈입.json"), "w", encoding="utf-8"))
        put("9_컷그리기판정_y_1", {"작업": "실행", "파일": "컷그리기요청", "인자": ["판정", "y", "1"]}); out = _run_locked()
        chk(7777 in st["죽임"] and not os.path.exists(SIDE) and os.path.exists(os.path.join(os.path.dirname(SIDE), "0_눈입.json")) and running("그림") == "9_컷그리기판정_y_1",
            f"곁줄(상비 painter) 도는 중 주공정 도착 → 곁줄을 끝내고 요청을 상비 줄(0_눈입)로 되돌린 뒤 주공정 시작({out})")
        chk(len(st["멈춤"]) >= 1 and _comfy_interrupt is not keep["_comfy_interrupt"],
            f"선점 때 그림 프로그램 멈춤 신호를 보냄 — 흉내에서는 가짜로만 보내 실제 그림 프로그램을 건드리지 않음(가짜 멈춤 {len(st['멈춤'])}번)")
        reset(); tn = time.time()
        prev = {"작업": "실행", "파일": "컷그리기요청", "인자": ["시작", "--컷", "03-1"], "공정": {"조각": "03", "단계": "그리기"}}
        put("5_공정03_4조립", {"작업": "실행", "파일": "시사조립", "인자": ["조각", "03"], "줄": "계산", "준비됨": [{"파일": "기록/컷그리기/조각끝_03.json"}],
                               "뒤에": ["5_공정03_3그리기"], "공정": {"조각": "03", "단계": "조립", "한도초": 10, "앞요청": {"이름": "5_공정03_3그리기", "본문": prev}}})
        _run_locked(now=tn); _run_locked(now=tn + 20)
        jj = json.load(open(os.path.join(REQ, "5_공정03_4조립.json"), encoding="utf-8"))
        chk(os.path.exists(os.path.join(REQ, "5_공정03_3그리기_재시도.json")) and jj.get("_재시도함") and jj.get("뒤에") == ["5_공정03_3그리기_재시도"],
            "앞 단계가 끝났는데 결과가 한도 넘게 안 생김 → 앞 요청을 한 번 다시 넣음")
        os.remove(os.path.join(REQ, "5_공정03_3그리기_재시도.json")); _run_locked(now=tn + 40); _run_locked(now=tn + 60)
        jd = json.load(open(os.path.join(d, "기록", "공정_판단필요.json"), encoding="utf-8"))
        chk(any(x["요청"] == "5_공정03_4조립" for x in jd["항목"]) and running("계산") is None, "재시도 뒤에도 안 생기면 판단필요에 올리고 이른 실행은 안 함")

        # 2026-12-02 정5: 종료 값을 끝난 기록에 남기고, 실패면 한도를 기다리지 않고 바로 한 번 다시 → 또 실패면 판단필요
        reset(); jd_p = os.path.join(d, "기록", "공정_판단필요.json")
        if os.path.exists(jd_p): os.remove(jd_p)
        st["rc"] = 0; put("a세트", SET); _run_locked(); st["산"].clear(); _run_locked()
        chk(endrec()[-1].get("종료값") == 0 and endrec()[-1].get("결과") == "성공" and not glob.glob(os.path.join(REQ, "*재시도*.json")), "성공한 일은 종료 값 0·결과 성공을 남기고 재시도 없음")
        reset(); st["rc"] = 1
        put("a뼈대", BONE); put("b조립", {"작업": "실행", "파일": "시사조립", "인자": ["조각", "03"], "뒤에": ["a뼈대"], "공정": {"조각": "03", "단계": "조립"}})
        _run_locked(); st["산"].clear(); out = _run_locked(); er = endrec()
        rj = _jl(os.path.join(REQ, "a뼈대_실패재시도.json")) or _jl(os.path.join(REQ, "끝", "a뼈대_실패재시도.json")) or {}; bj = _jl(os.path.join(REQ, "b조립.json")) or {}
        chk(er and er[-1]["이름"] == "a뼈대" and er[-1].get("종료값") == 1 and er[-1].get("결과") == "실패" and er[-1].get("다시세움") == "a뼈대_실패재시도",
            f"실패(종료 값 1) → 끝난 기록에 종료 값·실패, 바로 재시도 요청({out})")
        chk(rj.get("_실패재시도") == 1 and rj.get("먼저") and "a뼈대_실패재시도" in (bj.get("뒤에") or []) and bj.get("_재시도함"),
            "재시도는 맨 앞, 뒤에 선 요청은 재시도도 기다림(공정 한도 재시도는 이미 한 것으로)")
        chk(running("계산") == "a뼈대_실패재시도", f"재시도는 한도(30~60분)를 기다리지 않고 바로 시작({out})")
        st["산"].clear(); _run_locked()
        jd = _jl(jd_p) or {}
        chk(any(x["요청"] == "a뼈대_실패재시도" and "다시 돌려도 실패" in x["글"] for x in jd.get("항목", [])) and not os.path.exists(os.path.join(REQ, "a뼈대_실패재시도_실패재시도.json")),
            "재시도도 실패하면 더 안 넣고 판단필요")
        reset(); st["rc"] = 0
        put("a끊김", SET); _run_locked(); os.remove(_jl(LN.running_file(REQ, "계산"))["종료파일"]); st["산"].clear(); _run_locked()
        chk(endrec()[-1].get("종료값") == "없음" and endrec()[-1].get("결과") == "실패", "감싸기째 죽어 종료 값이 없으면 실패로 봄")
        # 정11·정12: 못 쓰는 인자는 말없이 버리지 않고 실행 안 함 → 거부·판단필요 / 소수는 허용
        reset(); g["_cmd"] = keep["_cmd"]
        try:
            ok_dec = _cmd({"작업": "실행", "파일": "공정표", "인자": ["세우기", "0.35"]}) if os.path.exists(os.path.join(CODE, "도구", "공정표.py")) else ["x", "0.35"]
            chk(ok_dec and ok_dec[-1] == "0.35", "소수 인자(0.35)는 그대로 넘김")
            chk(_bad_args({"인자": ["a b"]}) and _bad_args({"인자": ["../x"]}) and _bad_args({"인자": [str(i) for i in range(9)]}) and not _bad_args({"인자": ["시작", "--컷", "03-1"]}),
                "빈칸·경로 글자·9개 이상 인자는 거부 사유")
            put("z거부", {"작업": "실행", "파일": "공정표", "인자": ["세우기", "a b"]}); put("y모름", {"작업": "없는작업"})
            out = _run_locked(); er = endrec(); jd = _jl(jd_p) or {}
            chk(any(x["이름"] == "z거부" and x.get("결과") == "거부" for x in er) and any(x["요청"] == "z거부" for x in jd.get("항목", []))
                and any(x["요청"] == "y모름" for x in jd.get("항목", [])) and not st["띄움"], f"허용 안 된 요청은 실행 없이 끝난작업(거부)·판단필요에 올림({out})")
        finally: g["_cmd"] = lambda j, _c=keep["_cmd"]: (["가짜", j.get("파일")] if j.get("작업") == "실행" else _c(j))
        # 감싸기 진짜 실행: 자식 종료 값이 파일에 남음
        xf = os.path.join(d, "종료시험.json")
        rc_ = wrap_main([xf, "--", sys.executable, "-c", "import sys; sys.exit(3)"])
        chk(rc_ == 3 and (_jl(xf) or {}).get("종료값") == 3, "감싸기가 자식 종료 값(3)을 그대로 돌려주고 파일로 남김")
        # 2026-12-02 긴급: 자식 출력이 일감 기록 파일에 남음(예전엔 숨은 콘솔로 사라져 기록이 비었음)
        lf_ = os.path.join(d, "감싸기출력.txt")
        with open(lf_, "w", encoding="utf-8") as f_:
            subprocess.call([sys.executable, "-u", os.path.abspath(__file__), "감싸기", xf, "--", sys.executable, "-u", "-c", "print('자식출력' + '확인')"],
                            stdout=f_, stderr=subprocess.STDOUT, creationflags=FLAGS, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        txt_ = open(lf_, encoding="utf-8", errors="replace").read()
        chk("자식출력확인" in txt_ and "=== 종료 값 0" in txt_, f"감싸기로 띄운 자식의 출력이 기록 파일에 남음({txt_.strip()[-80:]!r})")
        # 효2: 순찰이 죽었으면 10분 대기 처리가 창 없이 다시 세움
        sp_ = []; P0 = subprocess.Popen
        class _FP:
            def __init__(s_, a, **k): sp_.append((a, k.get("creationflags")))
        subprocess.Popen = _FP
        try:
            pf = os.path.join(ROOT, "기록", "자원순찰_살아있음.txt"); open(pf, "w").write(str(os.getpid())); st["산"].add(os.getpid())
            r1 = _ensure_patrol(); os.utime(pf, (time.time() - 2000,) * 2); r2 = _ensure_patrol()
            open(pf, "w").write("99999999"); r3 = _ensure_patrol()
            have = os.path.exists(os.path.join(CODE, "도구", "자원순찰.py"))
            chk(not have or (r1 == "살아 있음" and r2 == "다시 세움" and r3 == "다시 세움" and len(sp_) == 2 and "새로" in sp_[0][0] and sp_[0][1] == FLAGS),
                f"순찰 살아있음이 15분 넘게 안 바뀌거나 번호가 죽으면 창 없이 다시 세움({r1}·{r2}·{r3})")
        finally: subprocess.Popen = P0

        chk(LN.lane_of({"작업": "실행", "파일": "모르는도구"})[0] == "그림" and LN.lane_of({"작업": "큐원"})[0] == "그림"
            and LN.lane_of({"작업": "실행", "파일": "x", "줄": "계산", "3060MB": 99999})[2] == 4000,
            "표에 없는 도구는 그림 줄(예전처럼 하나씩), 「줄」 선언 3060 예산은 4GB 로 묶음")
    finally:
        g.update(keep); LN.free_ram_mb, LN.free_3060_mb = lk; reset()
    return ok

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 2 and sys.argv[1] == "감싸기": sys.exit(wrap_main(sys.argv[2:]))
    elif len(sys.argv) > 1 and sys.argv[1] == "감시": watch()
    elif len(sys.argv) > 1 and sys.argv[1] == "자체검사": sys.exit(0 if self_test() else 1)
    else: print(run())
