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
  {"작업": "영상모델받기"}                  → art_setup.py 영상모델
  {"작업": "영상", "회차": "<이름>"}         → wan_flf.py <이름> (첫 그림 + 끝 그림 → 사이를 채운 영상)
처리한 요청은 요청\끝\ 으로 옮기고, 기록은 D:\art_train\요청\기록\<이름>.txt. 한 번에 하나만 돈다(앞 작업이 살아 있으면 기다림).
"""
import glob, json, os, re, shutil, subprocess, time

ART = r"D:\art_train"
REQ = os.path.join(ART, "요청")
CODE = os.path.dirname(os.path.abspath(__file__))
EPY = r"C:\comfy\ComfyUI_windows_portable\python_embeded\python.exe"
RUNNING = os.path.join(REQ, "진행중.json")
FLAGS = (0x00000008 | 0x00000200 | 0x08000000) if os.name == "nt" else 0
SAFE = re.compile(r"^[0-9A-Za-z가-힣_\-]{1,40}$")

def _alive(pid):
    try:
        out = subprocess.run(["tasklist", "/FI", f"PID eq {int(pid)}", "/NH"], capture_output=True, text=True, errors="ignore",
                             timeout=20, creationflags=0x08000000).stdout
        return str(pid) in out
    except Exception:
        return False

def _cmd(j):
    w = j.get("작업"); rn = j.get("회차", "고정시험"); st = j.get("단계", "초안"); pid = j.get("인물", "")
    for v in (rn, st, pid):
        if v and not SAFE.match(str(v)): return None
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
    if w == "큐원": return py("qwen_edit.py", rn if rn != "고정시험" else "판17_큐원")   # 2026-11-30: 큐원 그림 2.1 평가(설치 포함)
    if w == "연구자료받기": return py("art_setup.py", "연구자료")   # 2026-11-30: 허가 미확인 모델 연구용으로만
    if w == "눈모델조사": return py("art_setup.py", "눈모델조사")   # 2026-11-30: 그림 읽는 공개 모델(자동 검수 담당 후보) 사전 조사
    if w == "본즈시드받기": return py("art_setup.py", "본즈시드")   # 2026-11-30: 대표 계정 허가 동의 — 물건 다루기·일상 동작
    if w == "스타일걷기받기": return py("art_setup.py", "스타일걷기")   # 2026-11-30: 100스타일(CC BY 4.0, 상업 가능) 감정·성격 걷기
    if w == "연구동작받기": return py("art_setup.py", "연구동작")   # 2026-11-30: 사람-물건 동작 자료(오모모, 비상업) 연구용 연결
    if w == "동작도구설치": return py("art_setup.py", "동작도구")   # 2026-11-30: 블렌더·완 2.2 애니메이트·애니독 코드
    if w == "실행" and j.get("파일") and SAFE.match(str(j["파일"])) and os.path.exists(os.path.join(CODE, "도구", str(j["파일"]) + ".py")):
        # 2026-11-30 대표 「명령 돌리는 방법으로 전환」: 코드 폴더의 도구\<이름>.py 만 돌린다(작업 목록을 고치지 않아도 되어 30초 안에 돎). 인자는 글자·숫자만
        return py(os.path.join("도구", str(j["파일"]) + ".py"), *[str(a) for a in (j.get("인자") or []) if SAFE.match(str(a))][:8])
    if w == "그림프로그램점검": return py("comfy_check.py")   # 2026-11-30: 켜지는지·영상 노드·켜질 때 기록 끝부분
    if w == "영상모델받기": return py("art_setup.py", "영상모델")   # 2026-11-30: 완 2.2 그림→영상 A14B 줄인 판 + 4걸음 파일 + GGUF 확장(전부 아파치 2.0)
    if w == "영상" and j.get("회차"): return py("wan_flf.py", rn)   # 2026-11-30: 열쇠 그림들 → 사이를 채워 한 번에 찍은 듯 이은 영상(주문\<회차>.json)
    if w == "자세모음": return py("pose_import.py", str(int(j.get("장수", 300))))   # 2026-11-30: 공개 자세 그림 모음 → 4.5등신 뼈대   # 2026-11-30: 인물 전용 학습 파일(그리기→고르기→학습)
    if w == "학습": return [EPY, "-u", os.path.join(ART, "train_style.py")]   # 2026-11-30: 배치 파일을 거치면 Ctrl+C 에 「일괄 작업을 끝내시겠습니까」로 끊겨 바로 실행
    return None

WATCH = os.path.join(REQ, "감시중.json")

def _hung(r, stale=600):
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
        try: json.dump(r, open(RUNNING, "w", encoding="utf-8"), ensure_ascii=False)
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

def _ensure_watch():
    """요청을 30초마다 보는 감시를 하나만 창 없이 띄워 둔다(대기 처리가 10분마다 살아 있는지 확인) — 2026-11-30 대표 「빨리」."""
    try:
        w = json.load(open(WATCH, encoding="utf-8"))
        if _alive(w.get("pid", 0)) and time.time() - os.path.getmtime(WATCH) < 180: return
    except Exception: pass
    import sys
    pr = subprocess.Popen([sys.executable, os.path.abspath(__file__), "감시"], cwd=CODE, creationflags=FLAGS, close_fds=True,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    json.dump({"pid": pr.pid, "시작": time.strftime("%Y-%m-%d %H:%M:%S")}, open(WATCH, "w", encoding="utf-8"), ensure_ascii=False)

def watch():
    me = os.getpid(); born = os.path.getmtime(os.path.abspath(__file__))
    while True:
        try:
            if os.path.getmtime(os.path.abspath(__file__)) != born: return   # 2026-11-30: 프로그램을 새로 넣어도 옛 감시가 옛 작업 목록으로 요청을 「허용되지 않음」 처리한 일 → 파일이 바뀌면 물러나 새 감시가 서게
        except Exception: pass
        try:
            w = json.load(open(WATCH, encoding="utf-8"))
            if w.get("pid") != me: return            # 다른 감시가 대신 섰으면 물러남
            os.utime(WATCH, None)
        except Exception: return
        try: run(spawn=False)
        except Exception: pass
        try:   # 2026-11-30 대표 「평면도는 애니 작업 시 모두 종료」: 작업이 돌거나 기다리는 동안 30초마다 표시를 새로 써서 평면도 쪽이 물러나게 한다(game_check.anime_on)
            busy = os.path.exists(RUNNING) or any(f.endswith(".json") and f not in ("진행중.json", "감시중.json") for f in os.listdir(REQ))
            fp = os.path.join(os.path.dirname(CODE), "anime_on.txt")
            if busy: open(fp, "w", encoding="utf-8").write("on " + time.strftime("%Y-%m-%d %H:%M:%S"))
            elif os.path.exists(fp) and not open(fp, encoding="utf-8", errors="ignore").read().startswith(("off", "until:")): open(fp, "w", encoding="utf-8").write("off")
        except Exception: pass
        time.sleep(30)

def run(spawn=True):
    if spawn:
        try: _ensure_watch()
        except Exception: pass
    try:
        import sys; sys.path.insert(0, CODE); import game_check
        # 2026-11-30: 게임을 끈 지 오래인데도 대표가 자리에 앉자마자 줄이 멈춤. 게임 감지가 뒤에서 늘 도는 라이엇 실행기(riotclientservices)까지
        # 「대기실」로 쳐서, 키보드만 만져도 게임 중으로 봤기 때문 → 그림 줄은 대전 화면·리그 대기실(leagueclient)·게임모드 표시만 게임으로 본다
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="ignore", creationflags=0x08000000).stdout.lower()
        # 2026-11-30 23:13 대표 「내 목적: 게임도 즐기고 업무도 하고(그림 돌리기)」 → D:\\art_train\\게임중에도_그림.txt 가 있으면 게임 중에도 그림 줄을 돌린다(지우면 예전처럼 쉼)
        if os.path.exists(os.path.join(os.path.dirname(REQ), "게임중에도_그림.txt")): pass
        elif game_check.flag_on() or any(('"' + g + '"') in out for g in ("league of legends.exe", "leagueclient.exe", "leagueclientux.exe")): return "게임 중이라 쉼"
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

def _run_locked():
    # 「끼어들기」 요청이 있으면 도는 작업을 끝내고 바로 시작한다(2026-11-30: 너무 느린 학습을 고친 판으로 바꿔 걸 때)
    cut = False
    for p in glob.glob(os.path.join(REQ, "*.json")):
        if os.path.basename(p) in ("진행중.json", "감시중.json"): continue
        try: cut = cut or bool(json.load(open(p, encoding="utf-8")).get("끼어들기"))
        except Exception: pass
    if cut and os.path.exists(RUNNING):
        try:
            r = json.load(open(RUNNING, encoding="utf-8"))
            if _alive(r.get("pid", 0)):
                subprocess.run(["taskkill", "/PID", str(int(r["pid"])), "/T", "/F"], capture_output=True, timeout=30, creationflags=0x08000000)
                r["정리"] = "끼어들기 요청으로 끝냄"; r["끝난때"] = time.strftime("%Y-%m-%d %H:%M:%S")
                open(os.path.join(REQ, "기록", "끝난작업.jsonl"), "a", encoding="utf-8").write(json.dumps(r, ensure_ascii=False) + "\n")
            os.remove(RUNNING)
        except Exception: pass
    if os.path.exists(RUNNING):
        try:
            r = json.load(open(RUNNING, encoding="utf-8"))
            if _alive(r.get("pid", 0)):
                if not _hung(r): return "진행 중"
                subprocess.run(["taskkill", "/PID", str(int(r["pid"])), "/T", "/F"], capture_output=True, timeout=30, creationflags=0x08000000)
                r["정리"] = "학습 오류 뒤 매달린 프로세스를 끝냄"
            r["끝난때"] = time.strftime("%Y-%m-%d %H:%M:%S")
            open(os.path.join(REQ, "기록", "끝난작업.jsonl"), "a", encoding="utf-8").write(json.dumps(r, ensure_ascii=False) + "\n")
        except Exception: pass
        try: os.remove(RUNNING)
        except Exception: pass
    def _order(p):   # 2026-11-30: 요청에 "먼저": true 가 있으면 줄 맨 앞으로(급한 시험을 몇 시간짜리 받기 뒤에 세우지 않게)
        try: first = bool(json.load(open(p, encoding="utf-8")).get("먼저"))
        except Exception: first = False
        return (0 if first else 1, os.path.getmtime(p))
    for p in sorted(glob.glob(os.path.join(REQ, "*.json")), key=_order):
        if os.path.basename(p) in ("진행중.json", "감시중.json"): continue   # 2026-11-30: 감시 표시 파일을 요청으로 읽어 「끝」으로 옮기는 바람에 감시가 매번 꺼졌음
        name = os.path.basename(p)[:-5]
        try: j = json.load(open(p, encoding="utf-8"))
        except Exception: j = {}
        cmd = _cmd(j)
        shutil.move(p, os.path.join(REQ, "끝", os.path.basename(p)))
        if not cmd:
            open(os.path.join(REQ, "기록", name + ".txt"), "a", encoding="utf-8").write("허용되지 않은 요청이라 무시함\n"); continue
        lf = open(os.path.join(REQ, "기록", name + ".txt"), "a", encoding="utf-8")
        lf.write(f"=== {time.strftime('%Y-%m-%d %H:%M:%S')} 시작 {j}\n"); lf.flush()
        pr = subprocess.Popen(cmd, cwd=CODE, stdout=lf, stderr=subprocess.STDOUT, creationflags=FLAGS, close_fds=True,
                              env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1"))
        json.dump({"이름": name, "요청": j, "pid": pr.pid, "시작": time.strftime("%Y-%m-%d %H:%M:%S")},
                  open(RUNNING, "w", encoding="utf-8"), ensure_ascii=False)
        return "시작 " + name
    return "없음"

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "감시": watch()
    else: print(run())
