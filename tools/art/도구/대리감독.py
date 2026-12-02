# -*- coding: utf-8 -*-
r"""대리 감독 — 대화창의 감독(클로드)이 구독 한도로 멈추면, 이 컴퓨터의 클로드가 200달러 크레딧 키로 공정을 이어받는다(대표 12-02 19:23 「한도로 끊길 경우 200달러 쪽으로 바로 전환」).

깨어나는 조건: D:\art_train\기록\감독_살아있음.txt 의 시각이 STALE_MIN(30분) 넘게 묵음 — 감독은 10분 보고 때마다 이 파일을 새로 씀.
한 번 부른 뒤 GAP_MIN(30분) 쉼 · 하루 비용 DAY_USD 넘으면 그날은 안 부름 · 키 파일(규격서\비밀\api키.txt)이 없으면 안 부름(구독을 쓰지 않음).
할 수 있는 일: 공정표에 이미 정해진 다음 일만(요청 넣기·결과 눈검수·이슈 대장 적기). 새 규칙·방식 바꾸기·지우기·깃 조작은 하지 않음 — 감독이 돌아오면 이어받음.
긴급대응.py 지킴 이 30초마다 tick() 을 부름(따로 띄울 것 없음).
기록: 기록\대리감독\<때>.txt · 상태 기록\대리감독\상태.json
"""
import glob, json, os, shutil, subprocess, time

ART = r"D:\art_train"
CODE = r"D:\croll\코드"
BEAT = os.path.join(ART, "기록", "감독_살아있음.txt")
KEY = os.path.join(ART, "규격서", "비밀", "api키.txt")
DIR = os.path.join(ART, "기록", "대리감독")
STALE_MIN, GAP_MIN, DAY_USD, LIMIT_S = 30, 30, 15.0, 1800
MODEL = "opus"

PROMPT = r"""너는 집지니 애니 「신혼집 인테리어 분투기」 1화의 대리 감독이다. 대화창의 감독이 사용 한도로 잠시 멈췄다. 감독이 돌아올 때까지 공정이 멈추지 않게 이어 간다. 사람에게 묻지 않는다. 모든 글은 한국어로만.

먼저 읽을 것(순서대로):
1. D:\art_train\기록\이슈대장.md — 오늘 생긴 문제·원인·조치(같은 실수 반복 금지)
2. D:\croll\코드\길잡이.md 끝의 규칙 표(1~18) — 절대 규칙
3. D:\art_train\_진행.txt · D:\art_train\_보고.txt (없으면 D:\art_train\_진행.py · _보고.py 를 파이썬으로 돌려 만듦) — 3060·1050·줄 상태
4. D:\art_train\요청\기록\ 최근 10개 · D:\art_train\기록\대리감독\ 최근 기록 — 지난 대리 감독이 한 일

절대 규칙(어기면 안 됨): 화면에 나가는 그림은 큐원 4걸음으로 만든 것만 · 고정 순서 블렌더→뼈대→큐원 4걸음→덧칠(배경은 덧칠 안 함, 규칙 18) · 배경 둘째 그림은 그 컷 자기 3D 지도(규칙 17) · 소품은 판(벌크) · 같은 모델 주문은 한 묶음(규칙 16) · 시사판(전체 재조립) 금지, 조각 단위 · 최종 조립 뒤 오퍼스 최종 검수.

할 일(이 순서로, 한 번 부름에 할 수 있는 만큼):
가. 3060 그림 줄이 비어 있고 D:\art_train\요청\ 에 기다리는 주공정 요청이 없으면: 공정표·이슈 대장의 「다음」에 적힌 1화 일 중 준비된 것 하나를 요청으로 넣는다(주문서는 주문서점검을 통과해야 들어감 — 막히면 까닭을 읽고 주문을 고친다).
나. 끝난 그림 묶음이 있으면 판(접촉 인화)을 만들어 눈으로 보고 합격·탈락을 가린다. 탈락은 결과\큐원_전면\결함_목록.txt 에 「경로<탭>까닭」으로 적는다.
다. 한 일·잃은 시간·새 문제는 이슈 대장 끝에 표 한 줄로 적는다(무슨 일 · 원인 · 조치 · 잃은 시간 · 재발 막는 장치).
라. 마지막에 D:\art_train\기록\대리감독\요약.txt 를 새로 쓴다: 지금 상태 3줄, 한 일, 감독이 돌아오면 판단할 것.

하지 말 것: 파일·폴더 지우기, 깃(git) 조작, 프로그램 설치, 코드\ 아래 파일 고치기(고칠 일이 보이면 요약.txt 에 적기만), 규칙 바꾸기, 2~4화 일(1화 주공정이 먼저), 텔레그램 보내기.
"""


def _load(p, d=None):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return d


def _dump(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def key():
    try:
        k = open(KEY, encoding="utf-8-sig").read().strip()
        return k if k.startswith("sk-ant-") else None
    except OSError: return None


def beat_age_min(now=None):
    now = now or time.time()
    try: return (now - os.path.getmtime(BEAT)) / 60
    except OSError: return None   # 파일이 아직 없으면 깨어나지 않음(감독이 한 번이라도 써야 시작)


def claude_exe():
    c = shutil.which("claude")
    if c: return c
    g = glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Anthropic.ClaudeCode_*\claude.exe"))
    return g[0] if g else None


def should_run(st, now, age, k):
    if not k or age is None or age < STALE_MIN: return False, "감독 살아 있음" if age is not None and age < STALE_MIN else "키·표시 없음"
    day = time.strftime("%Y-%m-%d", time.localtime(now))
    if st.get("날") == day and float(st.get("오늘비용") or 0) >= DAY_USD: return False, f"오늘 비용 {st.get('오늘비용')}달러 — 한도 {DAY_USD}"
    if now - float(st.get("마지막") or 0) < GAP_MIN * 60: return False, "쉼"
    return True, f"감독 {age:.0f}분 조용함"


def tick(now=None, runner=None):
    now = now or time.time(); stp = os.path.join(DIR, "상태.json"); st = _load(stp, {}) or {}
    k = key(); ok, why = should_run(st, now, beat_age_min(now), k)
    if not ok: return why
    day = time.strftime("%Y-%m-%d", time.localtime(now))
    if st.get("날") != day: st = {"날": day, "오늘비용": 0.0, "횟수": 0}
    st["마지막"] = now; _dump(stp, st)
    stamp = time.strftime("%m%d_%H%M%S", time.localtime(now)); out = os.path.join(DIR, stamp + ".txt")
    if runner: txt, cost, rc = runner(PROMPT)
    else:
        exe = claude_exe()
        if not exe: txt, cost, rc = "클로드 명령줄 없음", 0.0, 127
        else:
            cmd = [exe, "-p", PROMPT, "--model", MODEL, "--output-format", "json", "--permission-mode", "acceptEdits", "--add-dir", ART,
                   "--allowedTools", "Read", "Write", "Edit", "Glob", "Grep", "Bash",
                   "--disallowedTools", "Bash(rm *)", "Bash(del *)", "Bash(rmdir *)", "Bash(Remove-Item *)", "Bash(git *)", "Bash(winget *)", "Bash(npm *)", "Bash(pip *)", "WebFetch", "WebSearch"]
            env = dict(os.environ, PYTHONUTF8="1", ANTHROPIC_API_KEY=k)
            try:
                r = subprocess.run(cmd, cwd=ART, stdin=subprocess.DEVNULL, capture_output=True, timeout=LIMIT_S, env=env,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                raw = r.stdout.decode("utf-8", "replace"); rc = r.returncode
                try: j = json.loads(raw); txt, cost = str(j.get("result")), float(j.get("total_cost_usd") or 0)
                except Exception: txt, cost = raw[-4000:] + r.stderr.decode("utf-8", "replace")[-1500:], 0.0
            except subprocess.TimeoutExpired: txt, cost, rc = f"시간 넘음({LIMIT_S}초)", 0.0, 124
            except Exception as e: txt, cost, rc = f"{type(e).__name__} {e}", 0.0, 1
    st["오늘비용"] = round(float(st.get("오늘비용") or 0) + cost, 4); st["횟수"] = int(st.get("횟수") or 0) + 1; st["끝"] = time.time(); _dump(stp, st)
    os.makedirs(DIR, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f: f.write(f"까닭: {why}\n종료 값 {rc} · 비용 {cost}달러 · 오늘 {st['오늘비용']}달러\n\n{txt}")
    return f"부름 끝({why}) 비용 {cost}"


def selftest():
    bad = []
    def must(c, m): print(("통과 " if c else "실패 ") + m, flush=True); c or bad.append(m)
    t = 1_800_000_000.0
    must(should_run({}, t, 10, "sk-ant-x")[0] is False, "감독이 10분 전에 살아 있으면 안 부름")
    must(should_run({}, t, 45, None)[0] is False, "키가 없으면 안 부름(구독 쓰지 않음)")
    must(should_run({}, t, None, "sk-ant-x")[0] is False, "살아있음 표시가 없으면 안 부름")
    must(should_run({}, t, 45, "sk-ant-x")[0] is True, "45분 조용하면 부름")
    must(should_run({"마지막": t - 600}, t, 45, "sk-ant-x")[0] is False, "부른 지 10분이면 쉼")
    d = time.strftime("%Y-%m-%d", time.localtime(t))
    must(should_run({"날": d, "오늘비용": 15.2}, t, 45, "sk-ant-x")[0] is False, "하루 비용 한도 넘으면 안 부름")
    print("자체검사 " + ("통과" if not bad else "실패 " + "; ".join(bad))); return 1 if bad else 0


if __name__ == "__main__":
    import sys
    a = sys.argv[1:]
    if a and a[0] == "자체검사": sys.exit(selftest())
    if a and a[0] == "지킴":   # 긴급대응 지킴을 다시 켜지 않아도 혼자 돎(한 개만) — 60초마다 tick
        lk = os.path.join(DIR, "잠금.json"); old = _load(lk, {}) or {}
        try:
            import psutil; alive = bool(old.get("pid")) and old["pid"] != os.getpid() and psutil.pid_exists(int(old["pid"]))
        except Exception: alive = False
        if alive: sys.exit(0)
        _dump(lk, {"pid": os.getpid(), "시작": time.strftime("%Y-%m-%d %H:%M:%S")})
        while True:
            try: tick()
            except Exception as e:
                os.makedirs(DIR, exist_ok=True); open(os.path.join(DIR, "오류.txt"), "a", encoding="utf-8").write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {type(e).__name__} {e}\n")
            time.sleep(60)
    print(tick())
