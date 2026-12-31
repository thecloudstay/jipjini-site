# -*- coding: utf-8 -*-
r"""통과 도면 누리집 자동 공개 — 대표 컴퓨터가 스스로 깃허브에 올리고 합친다(2026-11-14 대표 「컴퓨터에 깃허브 올리기 설정, 너가 다 셋팅해」).
   클로드 점검이 도면 파일을 옮기던 일을 없애 토큰을 아낀다. 매시간 예약(croll_publish)이 부른다.
   1 누리집 저장소(D:\croll\누리집\jipjini-site)를 최신으로 2 상태.json(+변환 중인 줄의 조각)에서 기준을 넘은 평형만
   저장소의 publish_pc.py 로 data/plans 에 더함(원본 그림은 싣지 않음 — 다시 그린 도면만) 3 apt_ready.py 로 합계 갱신
   4 바뀐 게 있으면 가지 → 올림 → 끌어오기 요청 → 합치기 5 공개목록.json 갱신 · 결과는 D:\croll\기록\공개_자동.txt"""
import json, os, subprocess, sys, time, glob

CROLL = r"D:\croll"
REPO = r"F:\llm\자동공개사본\jipjini-site"   # 2027-01-01 대표 「응 바꿔」: 느린 디스크(D)의 저장소로는 단지 쪽(apt)까지 맞추느라 시간 제한을 넘겨, 빠른 디스크의 apt 뺀 사본을 쓴다
if not os.path.isdir(os.path.join(REPO, ".git")): REPO = os.path.join(CROLL, "site", "jipjini-site")   # 사본이 없으면 예전 자리
OUT = os.path.join(CROLL, "자료", "변환")
LIST = os.path.join(CROLL, "자료", "원본_목록.csv")
LOCAL = os.path.join(CROLL, "자료", "지방", "보유수.json")
LOG = os.path.join(CROLL, "기록", "공개_자동.txt")
LOCK = os.path.join(CROLL, "기록", "공개_자동.잠금")
ENV = dict(os.environ, PATH=os.environ.get("PATH", "") + r";C:\Program Files\Git\cmd;C:\Program Files\GitHub CLI",
           GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never", GH_PROMPT_DISABLED="1")   # 2026-11-17 창 없이 돌 때 로그인 묻기로 영원히 멈추던 것 막음
NOWIN = 0x08000000 if os.name == "nt" else 0


def log(s):
    line = time.strftime("%Y-%m-%d %H:%M ") + s
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def sh(args, check=True, t=240):
    # 2026-11-17 11/17 00:30 뒤 공개 올리기가 소식 없이 멈춤 — git·gh 가 네트워크에서 끝없이 기다리면 이 작업이 영영 안 끝났다. 모든 명령에 시간 제한
    try:
        p = subprocess.run(args, cwd=REPO, env=ENV, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=t, creationflags=NOWIN)
    except subprocess.TimeoutExpired:
        raise RuntimeError(" ".join(args[:3]) + " → 시간 초과 %d초(디스크가 느리거나 네트워크·깃허브 응답 없음)" % t)
    if check and p.returncode:
        raise RuntimeError(" ".join(args[:3]) + " → " + (p.stderr or p.stdout)[-300:])
    return p.stdout


def sync_code():
    """변환 코드 맞추기 (2026-11-22): 저장소에서 고친 검사·고침 코드가 이 컴퓨터로 내려오는 길이 없어, 컴퓨터는 11-13 판으로 돌고 있었다
    (현관문 고침이 29,110장에 한 번도 적용되지 않음). 방금 내려받은 누리집 저장소(tools)와 다르면 문법을 확인한 뒤 바꾸고, 옛 것은 _보관 에 둔다."""
    HERE = os.path.dirname(os.path.abspath(__file__)); tools = os.path.dirname(HERE); src = os.path.join(REPO, "tools")
    pairs = [("plan_check.py", os.path.join(tools, "plan_check.py")), ("plan_trace.py", os.path.join(tools, "plan_trace.py")),
             ("harness/game_check_pc.py", os.path.join(os.path.dirname(os.path.dirname(tools)), "game_check.py"))]
    for n in ("pc_convert.py", "pc_gate.py", "pipeline.py", "discover.py", "answer_key.py", "rerender.py", "trend.py", "알려진모양.json", "publish_auto.py"):   # publish_auto 는 이 파일 자신 — 다음 회차부터 새 판으로 돈다
        pairs.append(("harness/" + n, os.path.join(HERE, n)))
    done = []
    for rel, dst in pairs:
        try:
            new = open(os.path.join(src, *rel.split("/")), "rb").read()
            old = open(dst, "rb").read() if os.path.exists(dst) else b""
            if not new or new.replace(b"\r\n", b"\n") == old.replace(b"\r\n", b"\n"): continue
            if dst.endswith(".py"): compile(new.decode("utf-8"), dst, "exec")
            keep = os.path.join(os.path.dirname(dst), "_보관"); os.makedirs(keep, exist_ok=True)
            if old: open(os.path.join(keep, os.path.basename(dst) + time.strftime(".%Y%m%d_%H%M")), "wb").write(old)
            open(dst, "wb").write(new); done.append(os.path.basename(dst))
        except Exception as e:
            log("코드 맞추기 건너뜀 %s: %s" % (rel, str(e)[:120]))
    if done: log("코드 맞춤(저장소 → 컴퓨터): " + ", ".join(done))


def capital_only():
    """견적·도면 자료에 서울·경기·인천 밖 단지가 있으면 그 까닭, 없으면 빈 글 (2026-12-30 대표 「견적 및 도면쪽은 서울경기인천만」). 검사를 못 돌려도 막는다"""
    try:
        p = subprocess.run([sys.executable, "-X", "utf8", os.path.join(REPO, "tools", "capital_only.py")], cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600, creationflags=NOWIN)
        return "" if p.returncode == 0 else (" / ".join((p.stdout or "").strip().splitlines()[:3]) + " " + (p.stderr or "")[-200:]).strip() or "까닭 모름"
    except Exception as e:
        return "검사를 못 돌림: " + str(e)[:150]


def local_count():
    """지방 보유 수(코드\\지방\\지방_보유수.py 가 하루 한 번 센 것)가 누리집과 다르면 data/catalog/local.json 을 바꾼다. 자료 판매 쪽 숫자로만 쓰인다.
       바꿨으면 기록에 붙일 말, 아니면 빈 글. 여기서 무슨 일이 나도 도면 올리기는 그대로 간다"""
    dst = os.path.join(REPO, "data", "catalog", "local.json"); old = None
    try:
        if not os.path.exists(LOCAL): return ""
        new = open(LOCAL, encoding="utf-8").read(); old = open(dst, encoding="utf-8").read(); a, b = json.loads(old), json.loads(new)
        if a["시도별"] == b["시도별"]: return ""
        with open(dst, "w", encoding="utf-8", newline="\n") as f: f.write(new)
        bad = capital_only()
        if bad: raise RuntimeError(bad)
        return " · 지방 보유 수 %s → %s" % tuple(", ".join("%s %d단지 %d주택형" % tuple(r) for r in x["시도별"]) for x in (a, b))
    except Exception as e:
        if old is not None: open(dst, "w", encoding="utf-8", newline="\n").write(old)
        log("지방 보유 수는 바꾸지 않음: " + str(e)[:200]); return ""


def main():
    try:   # 2026-11-26 대표 「게임 중 모드인데도 꺼진다」: 매시간 공개 올리기(git·변환 검사)가 게임 중에도 돌았다
        sys.path.insert(0, os.path.join(CROLL, "코드")); import game_check
        if game_check.gaming(): log("게임 중이라 이번 회차는 쉼"); return 0
    except Exception:
        pass
    if os.path.exists(LOCK) and time.time() - os.path.getmtime(LOCK) < 3 * 3600:   # 12-11: 큰 회차는 1시간 넘게 걸림(시간 제한을 늘린 만큼)
        log("건너뜀: 앞 회차가 아직 도는 중(잠금 %d분째)" % ((time.time() - os.path.getmtime(LOCK)) // 60)); return 0
    open(LOCK, "w").write(str(os.getpid()))
    try:
        if not os.path.isdir(os.path.join(REPO, ".git")):
            log("설정 필요: 누리집 저장소가 없습니다 — D:\\croll\\실행\\깃허브_설정.bat 을 한 번 실행"); return 1
        try:
            _auth = subprocess.run(["gh", "auth", "status"], env=ENV, capture_output=True, timeout=60, creationflags=NOWIN).returncode
        except subprocess.TimeoutExpired:
            log("오류: 깃허브 확인 시간 초과(인터넷 끊김?) — 다음 시간에 다시"); return 1
        if _auth:
            log("설정 필요: 깃허브 로그인이 안 됐습니다 — D:\\croll\\실행\\깃허브_설정.bat 을 한 번 실행"); return 1
        sh(["git", "checkout", "-q", "main"], t=1200); sh(["git", "reset", "-q", "--hard", "origin/main"], t=1800); sh(["git", "pull", "-q", "--ff-only"], t=1800)   # 2026-12-26 평면도 그림(apt)이 통째로 바뀐 날은 240초로 모자라 하루 두 번 멈췄다
        try: subprocess.run(["git", "fetch", "-q", "origin", "main"], cwd=os.path.join(CROLL, "site", "jipjini-site"), env=ENV, capture_output=True, timeout=300, creationflags=NOWIN)   # 지방 보유 수 집계가 예전 자리의 origin/main 을 읽는다 — 파일은 안 건드리고 기록만 받아 둠
        except Exception: pass
        try: sync_code()
        except Exception as e: log("코드 맞추기 실패: " + str(e)[:150])
        # 변환 중인 여러 줄의 조각 결과까지 합친 상태로 고른다(원본 상태.json 은 건드리지 않음)
        st = json.load(open(os.path.join(OUT, "상태.json"), encoding="utf-8"))
        for f in glob.glob(os.path.join(OUT, "상태_조각*.json")):
            try: st.update(json.load(open(f, encoding="utf-8")))
            except Exception: pass
        tmp = os.path.join(CROLL, "자료", "변환_공개준비"); os.makedirs(tmp, exist_ok=True)
        json.dump(st, open(os.path.join(tmp, "상태.json"), "w", encoding="utf-8"), ensure_ascii=False)
        link = os.path.join(tmp, "도면")
        if not os.path.exists(link):
            subprocess.run(["cmd", "/c", "mklink", "/J", link, os.path.join(OUT, "도면")], capture_output=True)
        py = sys.executable
        out = subprocess.run([py, os.path.join(REPO, "tools", "harness", "publish_pc.py"), tmp, LIST], cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800, creationflags=NOWIN)
        if out.returncode:
            log("공개 고르기 실패: " + (out.stderr or out.stdout)[-300:]); return 1
        # 2026-11-16 대표 「왜 아직 1205개밖에」: 지도 「평면 확보」가 대장을 안 따라가던 것 — 수집 대장으로 먼저 매기고(apt_have 가 apt_ready 까지 부름) 없으면 예전대로
        _led = os.path.join(CROLL, "자료", "plan_ledger.json"); _have = os.path.join(REPO, "tools", "apt_have.py")
        if os.path.exists(_led) and os.path.exists(_have):
            subprocess.run([py, _have, _led], cwd=REPO, capture_output=True, timeout=900, creationflags=NOWIN)
        else:
            subprocess.run([py, os.path.join(REPO, "tools", "apt_ready.py")], cwd=REPO, capture_output=True, timeout=900, creationflags=NOWIN)
        bad = capital_only()
        if bad: log("올리지 않음: 견적·도면 자료에 수도권 밖 단지 — " + bad[:300]); return 1
        extra = local_count()
        if not sh(["git", "status", "--porcelain", "data"]).strip():
            log("새로 열 도면 없음"); return 0
        sys.path.insert(0, os.path.join(REPO, "tools", "harness")); import publish_pc
        keys = sorted({k for k, v in st.items() if publish_pc.ok(v)} | {os.path.basename(f)[:-5] + '_' + t['이름'] for f in glob.glob(os.path.join(REPO, 'data', 'plans', 'A*.json')) for t in json.load(open(f, encoding='utf-8'))['평형'] if t.get('등급')})
        tot = json.load(open(os.path.join(REPO, "data", "apt", "index.json"), encoding="utf-8")).get("합계")
        summ = (out.stdout.strip().splitlines() or [""])[-1] + extra
        br = "plans-auto-" + time.strftime("%Y%m%d%H%M")
        sh(["git", "checkout", "-q", "-b", br]); sh(["git", "add", "data"], t=3600)   # 12-11: 밀린 날이 많으면 자료 수천 개 — 하드디스크에서 240초로는 안 끝나 매번 처음부터 다시 했음
        msg = "도면 자동 공개 · %s · 합계 %s\n\n대표 컴퓨터 일괄 변환에서 기준(85점 이상·통과/예외·주방 과대/욕실 놓침 없음, 창 없는 방은 원본에도 창이 없을 때만 「검수 전」으로)을 넘은 평형만. 원본 그림은 싣지 않음.\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" % (summ, tot)
        sh(["git", "-c", "user.name=jipjini-bot", "-c", "user.email=thecloudstay@gmail.com", "commit", "-q", "-m", msg], t=1800)
        sh(["git", "push", "-q", "origin", br], t=1800)
        sh(["gh", "pr", "create", "--title", "도면 자동 공개 " + time.strftime("%m-%d %H:%M"), "--body", summ + "\n\n🤖 대표 컴퓨터 자동 공개(publish_auto.py)", "--base", "main", "--head", br])
        sh(["gh", "pr", "merge", br, "--squash", "--delete-branch"])
        sh(["git", "checkout", "-q", "main"], t=1200); sh(["git", "pull", "-q", "--ff-only"], t=1800)
        json.dump(keys, open(os.path.join(OUT, "공개목록.json"), "w", encoding="utf-8"), ensure_ascii=False)
        log("공개 · %s · 합계 %s" % (summ, tot))
        return 0
    except Exception as e:
        log("오류: " + str(e)[:300]); return 1
    finally:
        try: os.remove(LOCK)
        except OSError: pass


def hide_once():
    """2026-11-14 대표 「게임하다가 자꾸 튕김」: 매시간 이 작업이 명령 창을 앞으로 띄운다. 예약 작업 셋을 창 없이 다시 거는 run_all.hide_tasks 를
    통합 실행이 오래 걸려 못 부르고 있었다 → 이 작업(매시간 확실히 도는 것)에서도 한 번 부른다. 한 번 성공하면 표시 파일이 남아 다시 안 한다."""
    try:
        sys.path.insert(0, os.path.join(CROLL, "코드"))
        import run_all
        run_all.hide_tasks()
    except Exception as e:
        try:
            with open(os.path.join(CROLL, "기록", "예약_숨김_시도.txt"), "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + "공개 작업에서 부름 실패: " + str(e)[:200] + "\n")
        except Exception:
            pass


def onbid_once():
    """2026-11-14 대표 「공매는 공식 연동창구로 바로 — 고고」: 온비드 공매 아파트 감시를 하루 한 번(onbid_watch.py 가 날짜 표시로 스스로 거름).
    창 없이 따로 띄우고 바로 돌아온다 — 공개 작업 시간을 잡아먹지 않게."""
    try:
        import subprocess
        code = os.path.join(CROLL, "코드", "onbid_watch.py")
        if os.path.exists(code):
            subprocess.Popen([sys.executable, code], cwd=os.path.join(CROLL, "자료"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=(0x08000000 | 0x00000008) if os.name == "nt" else 0)
    except Exception:
        pass


if __name__ == "__main__":
    hide_once()
    onbid_once()
    sys.exit(main())
